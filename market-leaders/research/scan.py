import datetime as dt, json, statistics, csv
from pathlib import Path
from collections import defaultdict
from functools import cache


# Adjusted daily closes from v8 chart JSON. Use UTC session dates for US assets.
def series(t):
    data = json.loads(Path("quotes/" + t + ".json").read_bytes())["chart"]["result"][0]
    prices = data["indicators"]["adjclose"][0]["adjclose"]
    return {
        dt.datetime.fromtimestamp(d, dt.timezone.utc).date().isoformat(): p
        for d, p in zip(data["timestamp"], prices)
        if p and p > 0
    }


idx = "^SP500TR"
bench = series(idx)
dates = [d for d in sorted(bench) if "2005-10" <= d <= "2026-12-24"]
months = defaultdict(list)
for i, d in enumerate(dates):
    months[d[:7]].append(i)
start = [v[0] for k, v in months.items() if k >= "2006-12"]
assert len(start) == 241
N = len(start) - 1


@cache
def px(t):
    data = series(t)
    p = 0
    prices = []
    for d in dates:
        p = data.get(d, p)
        prices.append(p)
    return prices


@cache
def prev(t, i):
    return px(t)[start[i] - 1]


@cache
def hist(t, i, k):
    j = list(months).index(dates[start[i]][:7])
    return px(t)[list(months.values())[j - k][0] - 1]


@cache
def rate(t, i, k):
    return prev(t, i) / hist(t, i, k) - 1 if hist(t, i, k) else -1


@cache
def signal(t, i, k, mode):
    if mode == "trend":
        return prev(t, i) * k > sum(hist(t, i, j) for j in range(k))
    if mode == "gain":
        return rate(t, i, k) > 0
    if mode == "beat":
        return rate(t, i, k) > rate("GLD", i, k)
    if mode == "relative":
        return rate(t, i, k) > rate("SPY", i, k)
    if mode == "high":
        return prev(t, i) > 0.9 * max(hist(t, i, j) for j in range(k))
    raise ValueError(mode)


def even(stocks):
    return {s: 1 / len(stocks) for s in stocks}


def follow(t, k, mode, safe):
    return [{(t if signal(t, i, k, mode) else safe): 1} for i in range(N + 1)]


def change(t, i, j):
    return px(t)[j] / px(t)[i]


# At the first session close, charge costs on the absolute change in weights.
# A None position carries the previous portfolio, including any weight drift.
def invest(book, fee=0.001, detail=False, delay=0):
    hold = {}
    wealth = [1.0]
    actual = []
    timeline = []
    for m, w in enumerate(book):
        a = start[m] + delay
        if w is not None:
            turnover = sum(
                abs(w.get(t, 0) - hold.get(t, 0)) for t in w.keys() | hold.keys()
            )
            hold = w
        else:
            turnover = 0
        actual.append(hold)
        if m == N:
            break
        value = wealth[-1] * (1 - turnover * fee)
        b = start[m + 1] + delay
        if detail:
            for j in range(a, b):
                timeline.append(
                    value * sum(x * change(t, a, j) for t, x in hold.items())
                )
        end = {t: x * change(t, a, b) for t, x in hold.items()}
        total = sum(end.values())
        wealth.append(value * total)
        hold = {t: x / total for t, x in end.items()}
    return wealth, timeline + [wealth[-1]], actual


sp = [bench[dates[i]] / bench[dates[start[0]]] for i in start]


def dd(a):
    peak = 1
    low = 0
    for v in a:
        peak = max(v, peak)
        low = min(low, v / peak - 1)
    return low


def wins(v, j):
    return sum(v[i + j] / v[i] > sp[i + j] / sp[i] for i in range(len(v) - j))


def cagr(v):
    return v**0.05 - 1


results = []
choices = {}


def check(name, book, group):
    a = invest(book)[0]
    choices[name] = book
    results.append(
        dict(
            rule=name,
            group=group,
            wealth=round(a[-1], 3),
            annual=round(cagr(a[-1]) * 100, 2),
            monthly_dd=round(dd(a) * 100, 1),
            early=round(a[120], 3),
            late=round(a[-1] / a[120], 3),
            **{"wins" + str(k): wins(a, 12 * k) for k in [1, 3, 5, 10]},
        )
    )


# Static holdings, mixtures, trend switches and momentum across groups of funds.
def funds():
    equities = "SPY QQQ XLK SMH SOXX VGT IWM XLY XLP XLU XLB XLE XLF XLV XLI ITA IBB RSP VTI VUG VTV MDY EFA EEM VNQ XBI XSD IWF IWD IGV IYW IHI XRT VCR IWC PRF XME IAI XOP XHB XPH IHF IYT IHE IAT IAK".split()
    sectors = "XLK XLY XLP XLU XLB XLE XLF XLV XLI"
    groups = [
        sectors,
        sectors + " GLD TLT",
        sectors + " SMH ITA IBB IWM",
        "QQQ IWM EFA EEM TLT GLD VNQ",
        "QQQ SPY GLD TLT",
        "SMH XLK QQQ IGV XSD",
        "SPY QQQ IWM MDY",
        "IWM SPY EEM GLD",
        "GLD TLT IEF",
    ]
    for t in equities + ["SSO", "QLD", "GLD", "SHY", "TLT", "IEF"]:
        lev = t in ("SSO", "QLD")
        check(t, [{t: 1}] + [None] * N, "hold")
        if t in ["GLD", "SHY", "TLT", "IEF"]:
            continue
        for s in ["GLD", "SHY", "TLT"]:
            for pct in [25, 50, 75]:
                check(
                    f"{pct}% {t} + {s}",
                    [{t: pct / 100, s: 1 - pct / 100}] * (N + 1),
                    "leveraged" if lev else "mix",
                )
            for k in (3, 6, 9, 10, 12):
                for mode in (
                    ("trend", "gain", "high", "beat")
                    if s == "GLD"
                    else ("trend", "gain", "high")
                ):
                    if not hist(t, 0, k - 1 if mode in ["high", "trend"] else k):
                        continue
                    check(
                        f"{t} {mode} {k} else {s}",
                        follow(t, k, mode, s),
                        "leveraged" if lev else "switch",
                    )
    for g in groups:
        for k in [3, 6, 9, 12]:
            a = [
                sorted(g.split(), key=lambda s: rate(s, i, k), reverse=True)
                for i in range(N + 1)
            ]
            for count in [1, 2, 3]:
                check(
                    f"{g} top {count} over {k}",
                    [even(l[:count]) for l in a],
                    "rotation",
                )


held = json.load(open("held.json"))
filed = {r[0]: r[1] for r in list(csv.reader(open("filings.csv")))[1:]}


def qkey(m):
    return max(d for d, v in filed.items() if v < dates[start[m]])


def universe(m):
    return held[qkey(m)]


# Each stock universe is limited to the latest available published portfolio.
def stocks():
    for size in (5, 10, 15, 20):
        for k in (3, 6, 12):
            for mode in [
                "leaders",
                "winners",
                "losers",
                "smooth",
                "steady",
                "surge",
                "high",
                "quiet",
                "rising",
            ]:
                if k != 3 and mode in ["leaders", "rising"]:
                    continue
                for n in (1, 2, 3, 5):
                    if n >= size and mode != "leaders":
                        continue
                    book = []
                    for i in range(0, N + 1, 3):
                        names = [t for t in universe(i)[:size] if hist(t, i, k)]
                        if "GOOG" in names and "GOOGL" in names:
                            names.remove("GOOG")
                        old = held[sorted(held)[sorted(held).index(qkey(i)) - 1]]

                        def score(t):
                            r = rate(t, i, k)
                            if mode == "leaders":
                                return 0
                            if mode == "winners":
                                return r
                            if mode == "losers":
                                return -r
                            if mode == "rising":
                                return (old.index(t) if t in old else 20) - names.index(
                                    t
                                )
                            if mode == "high":
                                return prev(t, i) / max(
                                    hist(t, i, j) for j in range(k + 1)
                                )
                            if mode == "surge":
                                return r - rate(t, i, 1)
                            returns = [
                                hist(t, i, j) / hist(t, i, j + 1) - 1 for j in range(k)
                            ]
                            if mode == "smooth":
                                return r / (statistics.stdev(returns) or 0.001)
                            if mode == "steady":
                                return sum(x > 0 for x in returns)
                            if mode == "quiet":
                                return -statistics.stdev(returns)

                        a = sorted(names, key=score, reverse=True)
                        book.extend([even(a[:n]), None, None])
                    if mode == "leaders" and size != max(5, n):
                        continue
                    check(f"{mode} {n}/{size} {k}", book[:241], "stocks")
                    for safe in ("GLD", "SHY"):
                        for length in (6, 10, 12):
                            sign = [
                                (b if signal("SPY", i, length, "trend") else {safe: 1})
                                if b
                                else None
                                for i, b in enumerate(book[:241])
                            ]
                            check(
                                f"{mode} {n}/{size} {k} SPY MA{length} else {safe}",
                                sign,
                                "defensive",
                            )


# Replace a losing individual position with gold or short Treasury bonds.
def protect():
    for size in [3, 5, 10, 15, 20]:
        for n in (1, 2, 3, 5, 10, 15, 20):
            if n > size:
                continue
            for k in (3, 6, 9, 12):
                for mode in ("trend", "gain", "high", "beat"):
                    for rank in ("size", "gain", "near") if n < size else ("size",):
                        for safe in ("GLD", "SHY"):
                            book = []
                            for i in range(0, N + 1, 3):
                                names = [t for t in universe(i)[:size] if hist(t, i, k)]
                                if "GOOG" in names and "GOOGL" in names:
                                    names.remove("GOOG")
                                if rank == "gain":
                                    names.sort(
                                        key=lambda t: rate(t, i, k), reverse=True
                                    )
                                if rank == "near":
                                    names.sort(
                                        key=lambda t: prev(t, i)
                                        / max(hist(t, i, j) for j in range(k + 1)),
                                        reverse=True,
                                    )
                                selected = names[:n]
                                w = defaultdict(float)
                                for t in selected:
                                    w[t if signal(t, i, k, mode) else safe] += 1 / len(
                                        selected
                                    )
                                book.extend([dict(w), None, None])
                            if rank == "size" and n < size:
                                continue
                            check(
                                f"{rank} {n}/{size} {mode} {k} else {safe}",
                                book[:241],
                                "individual",
                            )


if __name__ == "__main__":
    funds()
    stocks()
    protect()
    assert len(results) == 6310 and len(choices) == len(results)
    with open("recomputed.csv", "w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=results[0], lineterminator="\n")
        out.writeheader()
        out.writerows(results)
    for key in ("SOXX high 9 else GLD", "gain 1/15 high 9 else GLD", "high 3/5 12"):
        rule = choices[key]
        v, days, w = invest(rule, detail=True)
        print(
            key,
            "end",
            v[-1],
            "daily drawdown",
            dd(days),
            "five-year wins",
            wins(v, 60),
            "0.50% costs",
            invest(rule, 0.005)[0][-1],
            "lag",
            invest(rule, delay=4)[0][-1],
            "last target",
            w[-1],
        )
    print("S&P 500", sp[-1], dd(px(idx)[start[0] : start[-1] + 1]))
