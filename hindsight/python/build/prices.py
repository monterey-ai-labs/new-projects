"""Step 1. One monthly price history per company, dead ones included.

Prices come from the SEC's fails-to-deliver files. Those list the closing price of nearly every US security on
nearly every day, and they never drop a company for having died, which is what free price data usually does.
They aren't adjusted for anything, so splits and dividends are worked out here.
"""
import datetime as dt
import math

import duckdb
import numpy as np

FORWARD = [1.5, 2, 3, 4, 5, 6, 7, 8, 10, 12, 15, 20, 25, 30, 40, 50]
BACKWARD = [1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 15, 16, 18, 20, 22, 24, 25, 28, 30, 32, 35, 40, 45, 50, 60, 70, 75, 80, 100, 120, 125, 150, 200, 250, 300, 400, 500, 1000]
FOLLOW = {1067983: "BRKA"}  # Berkshire reports its share count in A shares, so follow the A price
plain = "regexp_replace(upper({}), '[^A-Z0-9]', '', 'g')"


def link(c):
    """Which company was behind each CUSIP? Insiders write their company's ticker on every form, so match on ticker and date."""
    c.execute(f"""create table forms as select try_cast(issuer_cik as int) cik, {plain.format('ticker')} symbol, date_trunc('month', knowledge_date::date)::date m, count(*) n
        from 'raw/insider_*.parquet' where ticker is not null group by all""")
    c.execute(f"""create temp view ftd as select d - (case dayofweek(d) when 1 then 3 when 0 then 2 else 1 end)::int as d, cusip, {plain.format('symbol')} symbol, price, quantity
        from 'raw/ftd_*.parquet' where price > 0 and symbol is not null""")
    c.execute("create table spans as select cusip, symbol, min(d) a, max(d) b, count(*) n from ftd group by all")
    # today's tickers, for companies whose insiders never filed a form
    c.execute(f"""create table listed as select cik, {plain.format("l.ticker")} symbol from (select cik, unnest(listings) l from 'raw/profiles.parquet')""")
    c.execute("""create table owner as
        with votes as (select s.cusip, s.symbol, f.cik, sum(f.n) votes from spans s join forms f on f.symbol = s.symbol and f.m between s.a - 120 and s.b + 120 group by all
              union all select s.cusip, s.symbol, l.cik, 0.5 from spans s join listed l using (symbol) where s.b > date '2026-08-01'),
        tally as (select cusip, cik, sum(votes) votes from votes group by all)
        select cusip, cik, votes from tally qualify row_number() over (partition by cusip order by votes desc, cik) = 1""")
    # A company can have several share classes. Each month, follow the one its insiders name most, then the one with most prices.
    follow = " or ".join(f"(t.cik = {k} and t.symbol = '{v}')" for k, v in FOLLOW.items())
    c.execute(f"""create table daily as
        with tagged as (select f.d, f.cusip, f.symbol, f.price, f.quantity, o.cik, year(f.d) y from ftd f join owner o using (cusip)),
        named as (select cik, symbol, year(m) y, sum(n) n from forms group by all),
        best as (select t.cik, t.y, t.symbol, count(*) as days, coalesce(any_value(n.n), 0) + coalesce(any_value(p.n), 0) + case when {follow} then 1e9 else 0 end named from tagged t
              left join named n on n.cik = t.cik and n.symbol = t.symbol and n.y = t.y left join named p on p.cik = t.cik and p.symbol = t.symbol and p.y = t.y - 1 group by 1, 2, 3
              qualify row_number() over (partition by t.cik, t.y order by named desc, days desc, t.symbol) = 1)
        select t.cik, t.d, t.symbol, any_value(t.cusip) cusip, median(t.price)::double price, sum(t.quantity) quantity from tagged t join best b using (cik, y, symbol) group by all order by cik, d""")


def nearest(x, options):
    return min(options, key=lambda o: abs(math.log(x / o)))


def splits(price, day, cusip, shares, known):
    """Find the jumps that are splits, not news. Returns the factor between each pair of neighbouring prices."""
    n = len(price)
    f = np.ones(n)
    log = np.log(price)
    for i in np.flatnonzero(np.abs(np.diff(log)) > math.log(1.32)) + 1:
        jump = price[i] / price[i - 1]
        event = [r for d, r in known if -4 <= (day[i] - d).days <= max(6, (day[i] - day[i - 1]).days + 3)]
        if event and abs(math.log(jump * event[0])) < min(0.5, abs(math.log(jump)) * 0.8):
            f[i] = event[0]
            continue
        before = [v for d, v in shares if d <= day[i - 1]][-1:]
        after = [v for d, v in shares if d >= day[i]][:1]
        moved = after[0] / before[0] if before and after and before[0] > 0 and after[0] > 0 else None
        if jump < 1:
            r = nearest(1 / jump, FORWARD)
            if moved and moved > 1.35 and abs(math.log(moved / r)) < 0.25 and abs(math.log(jump * r)) < 0.25:
                f[i] = r
        else:
            r = nearest(jump, BACKWARD)
            shrank = moved and moved < 0.75 and abs(math.log(moved * jump)) < 0.75
            relabelled = cusip[i] != cusip[i - 1] and jump > 1.8
            if shrank or relabelled or jump > 8:
                f[i] = 1 / (nearest(1 / moved, BACKWARD) if shrank else r)
    return f


def clean(price):
    """Which prices to believe. The SEC's files sometimes carry a stand-in like $0.01.

    One that's far from the prices both before and after it is dropped. A real split or crash only differs from one side.
    A run of them at the very end needs care: it follows a buyout, where holders were paid the last real price, but it
    also follows a failure, where they lost nearly everything. Failures had already crashed, so that decides it.
    """
    n = len(price)
    keep = np.ones(n, bool)
    for i in range(n):
        past, ahead = price[max(0, i - 15):i][keep[max(0, i - 15):i]], price[i + 1:i + 16]
        if len(past) and len(ahead) >= 3:
            a, b = price[i] / np.median(past), price[i] / np.median(ahead)
            if (a < 0.12 and b < 0.12) or (a > 8 and b > 8):
                keep[i] = False
        if 0 < i < n - 1 and keep[i]:
            a, x, b = price[i - 1], price[i], price[i + 1]
            if abs(math.log(x / a)) > 0.6 and abs(math.log(x / b)) > 0.6 and abs(math.log(a / b)) < 0.25:
                keep[i] = False
    good = np.flatnonzero(keep)
    k = len(good)
    while k > 0 and price[good[k - 1]] <= 0.15:
        k -= 1
    end = good[k:]
    if 0 < k < len(good) and len(end) <= 60 and len(set(price[end])) <= 3:
        last, high = price[good[k - 1]], price[good[max(0, k - 60):k]].max()
        if price[end[0]] / last < 0.12 and last >= 2 and last > high * 0.5:
            keep[end] = False
    return keep


def build(db="work.duckdb"):
    c = duckdb.connect(db)
    c.execute("set memory_limit='10GB'")
    if not c.execute("select count(*) from information_schema.tables where table_name = 'daily'").fetchone()[0]:
        link(c)
    c.execute(f"""create or replace table known_splits as select l.cik, s.report_date::date d, split_part(split_factor, ':', 1)::double / split_part(split_factor, ':', 2)::double r
        from 'raw/stock_split_events.parquet' s join listed l on l.symbol = {plain.format('s.symbol')} where split_part(split_factor, ':', 2)::double > 0""")
    c.execute("""create or replace table share_counts as select cik, e, arg_max(v, filed) v from (select cik, e, v, filed from 'raw/shares.parquet' where v > 1000
        union all select cik, e, v, filed from 'raw/facts.parquet' where item = 'CommonStockSharesOutstanding' and unit = 'shares' and v > 1000) where e between '2008-01-01' and '2026-12-31' group by all""")
    known, shares = {}, {}
    for k, d, r in c.execute("select cik, d, r from known_splits where r > 0 order by d").fetchall():
        known.setdefault(k, []).append((d, r))
    for k, e, v in c.execute("select cik, e, v from share_counts order by e").fetchall():
        shares.setdefault(k, []).append((e, v))
    rows = c.execute("select cik, d, cusip, symbol, price, quantity from daily order by cik, d").fetchall()
    out, marks, i = [], [], 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j][0] == rows[i][0]:
            j += 1
        block, cik = rows[i:j], rows[i][0]
        i = j
        if len(block) < 15:
            continue
        price = np.array([r[4] for r in block])
        keep = clean(price)
        block, price = [r for r, k in zip(block, keep) if k], price[keep]
        f = splits(price, [r[1] for r in block], [r[2] for r in block], shares.get(cik, []), known.get(cik, []))
        scale = np.cumprod(f)
        for k in np.flatnonzero(f != 1):
            marks.append((cik, block[k][1], float(f[k]), float(price[k - 1]), float(price[k])))
        month = {}
        for k, r in enumerate(block):
            m = month.setdefault(r[1].replace(day=1), [None, 0, 0.0, 0])
            m[0], m[1] = k, m[1] + 1
            m[2] += r[5]
            m[3] = max(m[3], r[5])
        for m, (k, days, fails, _) in month.items():
            out.append((cik, m, block[k][3], float(price[k]), float(price[k] * scale[k]), float(scale[k]), days, fails / days, block[k][1]))
    c.execute("create or replace table monthly (cik int, m date, symbol text, price double, adjusted double, scale double, days int, fails double, seen date)")
    c.execute("create or replace table split_marks (cik int, d date, factor double, before double, after double)")
    import pyarrow as pa
    for name, data in (("monthly", out), ("split_marks", marks)):
        cols = [x[0] for x in c.execute(f"describe {name}").fetchall()]
        t = pa.table({k: list(v) for k, v in zip(cols, zip(*data))})
        c.register("t", t)
        c.execute(f"insert into {name} select * from t")
        c.unregister("t")
    print("companies", len({r[0] for r in out}), "company-months", len(out), "splits", len(marks))


if __name__ == "__main__":
    build()
