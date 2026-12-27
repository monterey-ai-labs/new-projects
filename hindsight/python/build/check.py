"""Compare the finished table with two outside sources it wasn't built from.

1. Monthly price changes, allowing for splits, against Yahoo's, for every tenth block of its companies.
2. The whole market against the market return in Ken French's data library.
"""
import io
import json
import os
import urllib.request
import zipfile

import duckdb
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from fetch import AGENT, HF, columns


def yahoo(panel):
    raw, every = "raw/yahoo_sample.parquet", 10
    if not os.path.exists(raw):
        columns(HF + "defeatbeta/yahoo-finance-data/resolve/main/data/US/stock_prices.parquet", raw, {"symbol", "report_date", "close"}, every=every)
    f = pq.ParquetFile(raw)
    table = pa.concat_tables(f.read_row_group(i, columns=["symbol", "report_date", "close"]) for i in range(0, f.num_row_groups, every))
    c = duckdb.connect()
    c.register("y", table)
    c.execute("""create table theirs as with e as (select symbol, date_trunc('month', report_date::date)::date m, arg_max(close::double, report_date) p from y where report_date >= '2009-12-01' group by all)
        select symbol, m, lead(p) over w / p - 1 r, lead(m) over w nm from e window w as (partition by symbol order by m)""")
    r = c.execute(f"""select p.ticker, p.month, p.return_1m ours, t.r theirs from '{panel}' p join (select ticker, max(month) from '{panel}' group by 1 having max(month) >= '2026-10') using (ticker)
        join theirs t on t.symbol = p.ticker and strftime(t.nm, '%Y-%m') = p.month and date_diff('month', t.m, t.nm) = 1 where p.tradable and p.return_1m is not null and t.r is not null""").fetchnumpy()
    a, b = np.asarray(r["ours"], float), np.asarray(r["theirs"], float)
    gap = np.abs(a - b)
    out = {"companies": len(set(r["ticker"])), "months": len(a), "correlation": float(np.corrcoef(np.clip(a, -1, 3), np.clip(b, -1, 3))[0, 1]), "within_1pt": float((gap < 0.01).mean()), "within_5pt": float((gap < 0.05).mean()), "off_30pt": float((gap > 0.3).mean()), "mean_ours": float(a.mean()), "mean_theirs": float(b.mean())}
    worst = np.argsort(-gap)[:25]
    return out, [(r["ticker"][i], r["month"][i], round(a[i], 3), round(b[i], 3)) for i in worst]


def french(panel):
    url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
    if not os.path.exists("raw/french.csv"):
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        open("raw/french.csv", "wb").write(z.read(z.namelist()[0]))
    theirs = {}
    for line in open("raw/french.csv", errors="replace"):
        p = [x.strip() for x in line.split(",")]
        if len(p) >= 5 and len(p[0]) == 6 and p[0].isdigit():
            theirs[f"{p[0][:4]}-{p[0][4:]}"] = (float(p[1]) + float(p[4])) / 100
    r = duckdb.connect().execute(f"select month, sum(market_cap * next_return) / sum(market_cap) from '{panel}' where tradable and next_return is not null and market_cap > 0 group by 1 order by 1").fetchall()
    pairs = [(v, theirs[n]) for (m, v), (n, _) in zip(r, r[1:]) if n in theirs]
    a, b = np.array(pairs).T
    year = lambda x: float(np.prod(1 + x) ** (12 / len(x)) - 1)
    return {"months": len(a), "correlation": float(np.corrcoef(a, b)[0, 1]), "ours_a_year": year(a), "theirs_a_year": year(b), "worst_month_gap": float(np.abs(a - b).max())}


if __name__ == "__main__":
    y, worst = yahoo("panel.parquet")
    f = french("panel.parquet")
    print(json.dumps({"yahoo": y, "french": f}, indent=1))
    print("largest gaps with Yahoo:", *worst, sep="\n  ")
    json.dump({"yahoo": y, "french": f}, open("check.json", "w"), indent=1)
