"""Run a query over every company and month, then hold what matched.

    from hindsight import test
    test("ceo.founder and cash / market_cap > 10%")

Signals use only what was public at a month's end. Returns come from the month after.
"""
import json
import math
import tempfile
import time
from functools import cached_property
from pathlib import Path

import duckdb
import numpy as np

from .query import QueryError, matching_rows, parse
from .stats import luckiest, t_stat, yearly

EVERY = {"monthly": 1, "quarterly": 3, "yearly": 12, "never": 10**9}
DEFAULTS = {"from": "2010", "to": "", "rebalance": "monthly", "weight": "equal", "cost": 0.002}


class Market:
    """The whole table, plus the few columns every backtest needs already in memory."""

    def __init__(self, path):
        self.path = path
        self.db = duckdb.connect()
        self.db.execute(f"create view panel as select * from read_parquet('{path}')")
        self.fields = {}
        for name, kind in self.db.execute("select column_name, column_type from (describe panel)").fetchall():
            if name not in ("row", "company", "name", "ticker", "month"):
                self.fields[name] = {"BOOLEAN": "bool", "VARCHAR": "cat"}.get(kind, "num")
        got = self.db.execute("select company, ticker, month, next_return, market_cap, size_group, tradable, fresh from panel order by row").fetchnumpy()
        plain = lambda k: np.ma.filled(got[k].astype(float), np.nan)
        self.company, self.ticker = np.asarray(got["company"]), np.asarray(got["ticker"])
        self.labels, self.month = np.unique(np.asarray(got["month"], dtype=str), return_inverse=True)
        self.ret, self.cap, self.group = plain("next_return"), plain("market_cap"), plain("size_group")
        self.ok, self.fresh = (np.ma.filled(got[k], False).astype(bool) for k in ("tradable", "fresh"))

    @cached_property
    def benchmarks(self):
        """The market weighted by company size, and a plain average inside each of ten size groups."""
        n, x = len(self.labels), self.ret
        known = ~np.isnan(x)
        big = known & (self.cap > 0) & self.ok
        total = np.bincount(self.month[big], self.cap[big], n)
        market = np.divide(np.bincount(self.month[big], self.cap[big] * x[big], n), total, out=np.zeros(n), where=total > 0)
        sized = known & ~np.isnan(self.group)
        slot = self.month[sized] * 10 + self.group[sized].astype(int)
        count = np.bincount(slot, minlength=n * 10)
        size = np.divide(np.bincount(slot, x[sized], n * 10), count, out=np.repeat(market, 10), where=count > 0)
        return market, size.reshape(n, 10)

    def index(self, value, end=False):
        if value in ("", None):
            return len(self.labels) - 1 if end else 0
        s = str(int(value)) if isinstance(value, float) else str(value)
        if len(s) == 4:
            s += "-12" if end else "-01"
        year, _, month = s.partition("-")
        s = f"{year}-{int(month[:2]):02d}"
        return int(np.searchsorted(self.labels, s, "right" if end else "left")) - (1 if end else 0)


class Result(dict):
    def now(self):
        """Tickers matching at the newest month's end, largest first."""
        return self["matching"]

    def __repr__(self):
        s, pct = self["stats"], lambda v: f"{v * 100:+.1f}%"
        return "\n".join([
            self["query"],
            f"  {self['months'][0]} to {self['months'][-1]}, about {s['names']:.0f} companies at a time" + (f", {s['empty']} empty months" if s["empty"] else ""),
            f"  a year: {pct(s['cagr'])}   same-size companies: {pct(s['peers'])}   whole market: {pct(s['market'])}",
            f"  edge over same-size companies: {pct(s['edge'])} a year, t = {s['t']:.2f} (luck alone, best of {self['tries']}: {luckiest(self['tries']):.2f})",
            f"  worst fall: {pct(s['drawdown'])}   turnover: {s['turnover'] * 100:.0f}% a year   unknown for {self['unknown'] * 100:.0f}% of companies",
        ])


def run(text, market, skip=(), tries=1):
    q = parse(text)
    opt = {**DEFAULTS, **q["with"]}
    if opt["rebalance"] not in EVERY:
        raise QueryError("rebalance can be monthly, quarterly, yearly or never")
    if opt["weight"] not in ("equal", "market_cap"):
        raise QueryError("weight can be equal or market_cap")
    if opt.get("top") and "by" not in opt:
        raise QueryError("top needs by, like with(top = 50, by = cash / market_cap)")
    every = EVERY[opt["rebalance"]]
    got = market.db.execute(matching_rows(q, market.fields)).fetchnumpy()
    hit = np.ma.filled(got["hit"], False).astype(bool)
    unknown = np.ma.getmaskarray(got["hit"])
    allowed = np.ma.filled(got["allowed"], False).astype(bool)
    chosen = hit & allowed & ~np.isin(market.company, list(skip))
    if opt["weight"] == "market_cap":
        chosen &= market.cap > 0
    order = np.ma.filled(got["sort"].astype(float), np.nan) if "sort" in got else None
    if order is not None:
        chosen &= ~np.isnan(order)

    latest = np.flatnonzero(chosen & market.fresh & (market.month == len(market.labels) - 1))
    latest = latest[np.argsort(-(order if opt.get("top") else market.cap)[latest])][: int(opt["top"]) if opt.get("top") else None]

    first, last = market.index(opt["from"]), min(market.index(opt["to"], end=True), len(market.labels) - 2)
    if last <= first:
        raise QueryError("That period is too short to test")
    by_month = np.argsort(market.month, kind="stable")
    edges = np.searchsorted(market.month[by_month], np.arange(len(market.labels) + 1))
    whole, size = market.benchmarks
    rows, weights, cash = np.array([], int), np.array([]), 1.0
    out = {k: [] for k in ("months", "returns", "peers", "counts", "turnover")}
    gains, seen, blank = {}, 0, 0
    n = len(market.company)
    for m in range(first, last + 1):
        traded = 0.0
        if (m - first) % every == 0:
            here = by_month[edges[m]:edges[m + 1]]
            seen += allowed[here].sum()
            blank += (allowed[here] & unknown[here]).sum()
            # buying needs a price from the last week of the month, but keeping something already held doesn't
            new = here[chosen[here] & (market.fresh[here] | np.isin(market.company[here], market.company[rows]))]
            if opt.get("top"):
                new = new[np.lexsort((new, -order[new]))][: int(opt["top"])]
            w = np.full(len(new), 1 / max(1, len(new))) if opt["weight"] == "equal" else market.cap[new] / market.cap[new].sum()
            old = dict(zip(market.company[rows], weights))
            now = dict(zip(market.company[new], w))
            traded = sum(abs(now.get(c, 0) - old.get(c, 0)) for c in old.keys() | now.keys())
            rows, weights, cash = new, w, 0.0 if len(new) else 1.0
        x = np.nan_to_num(market.ret[rows])
        g = market.group[rows]
        gross = float(weights @ x)
        out["peers"].append(float(weights @ np.where(np.isnan(g), whole[m], size[m][np.nan_to_num(g).astype(int)])))
        for c, v in zip(market.company[rows], weights * x):
            gains[c] = gains.get(c, 0) + v
        out["months"].append(market.labels[m + 1])
        out["returns"].append(gross - traded * opt["cost"])
        out["counts"].append(len(rows))
        out["turnover"].append(traded)
        after = weights * (1 + x)
        stays = (rows + 1 < n) & (after > 0)
        stays[stays] = market.company[rows[stays] + 1] == market.company[rows[stays]]
        cash += after[~stays].sum()
        rows, weights = rows[stays] + 1, after[stays]
        if 1 + gross > 0:
            weights, cash = weights / (1 + gross), cash / (1 + gross)
    r, peers, counts = np.array(out["returns"]), np.array(out["peers"]), np.array(out["counts"])
    on = counts > 0
    edge = (r - peers)[on]
    path = np.concatenate([[1], np.cumprod(1 + r)])
    vol = r.std(ddof=1)
    out.update(query=text, unknown=blank / seen if seen else 0, gains=gains, market=whole[first:last + 1].tolist(), tries=tries, matching=[market.ticker[r] for r in latest], stats={
        "cagr": yearly(r), "market": yearly(whole[first:last + 1]), "peers": yearly(peers), "vol": vol * math.sqrt(12), "sharpe": r.mean() / vol * math.sqrt(12) if vol else math.nan,
        "drawdown": float((path / np.maximum.accumulate(path) - 1).min()), "edge": edge.mean() * 12 if len(edge) else math.nan, "t": t_stat(edge),
        "names": counts[on].mean() if on.any() else 0, "empty": int((~on).sum()), "turnover": np.mean(out["turnover"][1:]) * 6, "months": len(r)})
    return Result(out)


_market = None


def market(path=None):
    global _market
    if _market is None or path:
        packed = Path(__file__).parent.parent.parent / "ask" / "data"
        # kept with other temporary files, named after the data so an update gets a fresh copy
        path = path or Path(tempfile.gettempdir()) / f"hindsight-{sum(f.stat().st_size for f in packed.glob('*'))}.parquet"
        if not Path(path).exists():
            print("Unpacking the data. This only happens once.")
            from .unpack import unpack
            unpack(packed, path)
        _market = Market(path)
    return _market


def test(text, log="tries.jsonl", **kw):
    """Backtest an idea and write it down. The log counts every try, because the tenth idea has to clear a higher bar than the first."""
    past = [json.loads(line) for line in open(log)] if log and Path(log).exists() else []
    tried = {p["query"] for p in past} | {text}
    out = run(text, market(), tries=len(tried), **kw)
    if log:
        with open(log, "a") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%d %H:%M"), "query": text, **{k: round(float(v), 4) for k, v in out["stats"].items()}}) + "\n")
    return out
