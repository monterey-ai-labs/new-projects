"""The browser and Python versions are written separately, so they check each other."""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "build"), str(HERE)]
import export
import fake
from hindsight import QueryError, parse, run
from hindsight.backtest import Market
from hindsight.stats import luckiest, t_stat

QUERIES = [
    "ceo.founder and cash / market_cap > 10%",
    "get(growth) for(ceo.gender = 'male' and tech and employees > 8) with(from = 2011, to = 2015-06, rebalance = yearly)",
    "not ceo.founder or revenue between 5 and 40",
    "rank(revenue / assets, sector) > 0.8 with(weight = market_cap, rebalance = quarterly)",
    "change(revenue, 12) > 20% and lag(cash, 3) < cash with(cost = 50bp)",
    "rank(change(assets, 6)) < 0.2 and sector in ('Energy', 'Utilities')",
    "market_cap > 1 with(top = 7, by = net_income / market_cap)",
    "price > 5 with(universe = known(cash), rebalance = never)",
    "0.2 < cash / assets < 3 and or_zero(debt) = 0 or -capex > -4 * 2",
    "name_has('ny 1') and max(cash, debt) > 10 and abs(equity - assets) > log(assets)",
    "revenue > 1e9".replace("1e9", "900M"),
]


@pytest.fixture(scope="session")
def markets(tmp_path_factory):
    d = tmp_path_factory.mktemp("market")
    fake.make(d / "panel.parquet")
    export.BITS = dict.fromkeys([*export.FIELDS, *export.HIDDEN], 23)  # no rounding, so only the engines are compared
    export.build(d / "panel.parquet", d / "data")
    script = """
      import fs from 'fs'; import zlib from 'zlib'; import { Panel, backtest } from '%s/engine.js'; import { unpack } from '%s/data.js';
      const dir = process.argv[2], read = f => zlib.gunzipSync(fs.readFileSync(`${dir}/${f}`)), man = JSON.parse(fs.readFileSync(`${dir}/manifest.json`)), co = JSON.parse(read('companies.bin'));
      const starts = Int32Array.from([0, ...co.length]); for (let i = 1; i < starts.length; i++) starts[i] += starts[i - 1];
      const panel = new Panel({ months: man.months, starts, firstMonth: Int16Array.from(co.first), companies: co.name.map((name, i) => ({ name, ticker: co.ticker[i] })) });
      for (const [name, f] of Object.entries(man.fields)) { const b = read(f.file); panel.fields[name] = { name, data: unpack(b.buffer.slice(b.byteOffset, b.byteOffset + b.length), f.kind), values: f.values }; }
      console.log(JSON.stringify(JSON.parse(fs.readFileSync(process.argv[3])).map(q => { const o = backtest(q, panel); return { returns: o.returns, peers: o.peers, market: o.market, counts: o.counts, turnover: o.turnover, unknown: o.unknown, t: o.stats.t, cagr: o.stats.cagr }; })));
    """ % (HERE.parent.parent / 'ask', HERE.parent.parent / 'ask')
    (d / "go.mjs").write_text(script)
    (d / "q.json").write_text(json.dumps(QUERIES))
    done = subprocess.run(["node", d / "go.mjs", d / "data", d / "q.json"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return Market(d / "panel.parquet"), json.loads(done.stdout)


@pytest.mark.parametrize("i", range(len(QUERIES)))
def test_browser_and_python_agree(markets, i):
    market, browser = markets
    a, b = run(QUERIES[i], market), browser[i]
    for key in ("returns", "peers", "market", "counts", "turnover"):
        np.testing.assert_allclose(a[key], b[key], atol=2e-5, err_msg=key)
    assert a["unknown"] == pytest.approx(b["unknown"], abs=1e-9)
    if b["t"] is not None:
        assert a["stats"]["t"] == pytest.approx(b["t"], abs=1e-3)


def test_unpacking_gives_back_the_same_table(markets, tmp_path_factory):
    from hindsight.unpack import unpack
    d = Path(markets[0].path).parent
    again = Market(unpack(d / "data", d / "again.parquet"))
    for q in QUERIES[:6]:
        a, b = run(q, markets[0]), run(q, again)
        np.testing.assert_allclose(a["returns"], b["returns"], atol=1e-7)
        assert a.now() == b.now()


def test_holding_one_company_earns_its_returns(markets):
    m = markets[0]
    k = 1
    rows = np.flatnonzero(m.company == k)
    got = run("name_has('Company 1') with(rebalance = never, cost = 0, universe = true)", m, skip=[c for c in range(300) if c != k])
    first = m.month[rows[0]]
    want = np.nan_to_num(m.ret[rows])[: len(got["returns"]) - first]
    if first == 0:
        np.testing.assert_allclose(got["returns"][: len(want)], want, atol=1e-6)


def test_costs_are_charged_on_what_changes_hands(markets):
    free, paid = (run(f"cash > 20 with(cost = {c})", markets[0]) for c in ("0", "1%"))
    np.testing.assert_allclose(np.array(free["returns"]) - paid["returns"], np.array(free["turnover"]) * 0.01, atol=1e-9)
    assert free["turnover"][0] == pytest.approx(1)


@pytest.mark.parametrize("bad", ["cash >", "cash > 'x'", "sector > 'Energy'", "nope > 1", "cash > 1 with(speed = 2)", "cash ? 2", "sector = 5 and", "cash > 1 cash > 2"])
def test_mistakes_get_a_clear_error(markets, bad):
    with pytest.raises(QueryError):
        run(bad, markets[0])


def test_luck():
    rng = np.random.default_rng(1)
    best = np.mean([max(t_stat(rng.normal(size=150)) for _ in range(20)) for _ in range(150)])
    assert best == pytest.approx(luckiest(20), abs=0.15)
    assert math.isnan(t_stat([0.1] * 5))
    assert parse("a and b or c")["where"][0] == "or"
