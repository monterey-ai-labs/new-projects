"""Step 0b. Read annual reports for what no table holds: how old the CEO is, whether they founded the company,
when it was founded, and how many people work there.

This matters most for companies that died. Officer lists only cover companies that still exist, so without it a
question about founders would quietly skip the ones who failed. The text comes from EDGAR-CORPUS, which drops tables
of numbers, so ages only turn up where a sentence gives them.

Only the "Business" and "Directors and officers" sections are downloaded, one file at a time.
"""
import collections
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from people import NICK, key

BASE = "https://huggingface.co/datasets/eloukas/edgar-corpus/resolve/refs%2Fconvert%2Fparquet/"
YEARS = [2010, 2014, 2018, 2020]  # 2009 to 2020 exist. A founder named in one report is still the founder in the next, so four will do

NUMBER = r"(\d{1,3}(?:,\d{3})+|\d{1,6})"
KIND = r"(?:(?:full|part)[- ]time|regular|permanent|active|salaried|total|worldwide|global|and|or|equivalent|\(FTE\)|people|persons|individuals)"
STAFF = re.compile(rf"(?:had|have|has|employ(?:s|ed)?|employing|total(?:ed)?|were|was|consisted of|of)\s+(?:a total of |an aggregate of |approximately |about |over |more than |nearly |roughly |some |only )*{NUMBER}\s+(?:{KIND}\s+){{0,5}}(?:employees|associates|team members|colleagues|staff|people employed|teammates)", re.I)
STAFF2 = re.compile(rf"employ(?:s|ed)?\s+(?:a total of |approximately |about |over |more than |nearly )*{NUMBER}\s+(?:{KIND}\s*){{1,5}}", re.I)
FOUNDED = [re.compile(p, re.I) for p in (
    r"\b(?:company|we|corporation|bank|business|inc|corp|it)\b[^.]{0,40}?\b(?:was|were)\s+(?:originally\s+)?(?:founded|established|started)\s+in\s+(?:\w+\s+(?:\d{1,2},\s+)?)?(1[89]\d\d|20[012]\d)",
    r"(?:^|\.\s+)(?:founded|established)\s+in\s+(?:\w+\s+)?(1[89]\d\d|20[012]\d)",
    r"\b(?:company|we|corporation|inc|corp|it)\b[^.]{0,60}?\b(?:was|were)\s+(?:originally\s+)?(?:incorporated|organized|formed)\b[^.]{0,60}?\b(?:in|on)\s+(?:\w+\s+(?:\d{1,2},\s+)?)?(1[89]\d\d|20[012]\d)")]
US = r"(?:the company|our company|the corporation|the bank|the registrant|us\b|this company"


def find_staff(text):
    for rx in (STAFF, STAFF2):
        for m in rx.finditer(text):
            n = int(m[1].replace(",", ""))
            if 0 < n < 3_000_000 and not ("," not in m[1] and 1950 < n < 2030):
                return n


def find_person(text, k, year, company):
    """Age, founder and gender for one CEO, from the sentences that name them."""
    first, last = k
    firsts = {first[:4]} | {n[:4] for n, full in NICK.items() if full == first}
    born, founder, sex = collections.Counter(), False, collections.Counter()
    name = re.compile(rf"\b{re.escape(last)}\b", re.I)
    brand = next((w for w in re.findall(r"[A-Za-z0-9]+", company or "") if len(w) > 2 and w.lower() not in ("the", "inc", "corp", "group", "holdings", "first", "american", "united", "national", "international")), None)
    ours = US + (rf"|{re.escape(brand)}" if brand else "") + ")"
    for m in list(name.finditer(text))[:60]:
        a, b = m.span()
        before, after = text[max(0, a - 45):a], text[b:b + 170]
        if t := re.search(r"\b(Mr|Ms|Mrs)\.?\s*(?:\w+\.?\s+){0,2}$", before):
            sex["male" if t[1] == "Mr" else "female"] += 1
        if any(f in before.lower() or f in after[:25].lower() for f in firsts):
            if g := re.match(r"[\s,.()|*\d/JrSI]{0,14}?(?:M\.?D\.?|Ph\.?D\.?|Jr\.?|Sr\.?|III?|IV)?[\s,.()|*:\-–]{0,12}(?:age[d]?[\s:]*)?\b([2-9]\d)\b(?![,.]?\d|\s*(?:%|years|shares|percent))", after):
                if 22 <= int(g[1]) <= 95:
                    born[year - int(g[1])] += 1
        # Judge one sentence at a time, or the person before them gets the credit. "He" or "She" carries on to the next.
        left, right = text.rfind(". ", max(0, a - 260), a), text.find(". ", b, b + 320)
        said = text[left + 2 if left >= 0 else max(0, a - 260):right if right >= 0 else b + 320]
        if right >= 0 and re.match(r"\. (?:He|She)\b", text[right:right + 6]):
            said += " " + text[right + 2:right + 262].split(". ")[0]
        if re.search(rf"\b(?:co-?\s?)?found(?:ed|er|ers|ing)\b[^;]{{0,45}}\b{ours}", said, re.I) or re.search(r"\b(?:our|company's)\s+(?:co-?\s?)?founders?\b", said, re.I) or re.search(rf"{re.escape(last)}[^;]{{0,60}}\b(?:co-?\s?)?founder\s*(?:,|and|&)\s*(?:chair|chief|president|ceo|director)", said, re.I):
            founder = True
    return (born.most_common(1)[0][0] if born else None), founder, (sex.most_common(1)[0][0] if sex else None)


def read(job):
    cik, year, one, ten, company, ceos = job
    one, ten = one or "", ten or ""
    # full stops inside titles and names would look like the end of a sentence
    calm = lambda t: re.sub(r"\b(Mr|Mrs|Ms|Dr|Jr|Sr|Inc|Corp|Co|Ltd|No|St|[A-Z])\.", r"\1", t)
    one, ten = calm(one), calm(ten)
    text = ten + ". \n" + one
    founded = next((int(m[1]) for rx in FOUNDED if (m := rx.search(one[:12000]))), None)
    if founded and founded > year:
        founded = None
    return (cik, year, find_staff(one), founded), [(cik, year, " ".join(k), *find_person(text, k, year, company)) for k in ceos]


def build(years=YEARS):
    from fetch import columns
    c = duckdb.connect()
    ceos = collections.defaultdict(set)
    for cik, name, a, b in c.execute("""select issuer_cik::int, insider_name, min(year(knowledge_date)), max(year(knowledge_date)) from 'raw/insider_*.parquet' where primary_role = 'CEO' group by 1, 2""").fetchall():
        if k := key(name, True):
            for y in range(a - 1, b + 2):
                ceos[cik, y].add(k)
    names = dict(c.execute("select cik, company from 'raw/profiles.parquet'").fetchall())
    for year in years:
        for split, parts in (("train", 3), ("test", 1), ("validation", 1)):
            for part in range(parts):
                out = f"raw/report_{year}_{split}_{part}.parquet"
                if os.path.exists(out):
                    continue
                raw = out.replace("raw/", "raw/raw_")
                try:
                    columns(f"{BASE}year_{year}/{split}/{part:04d}.parquet", raw, {"cik", "year", "section_1", "section_10"}, 10)
                except Exception as e:
                    print("skip", out, str(e)[:100], flush=True)
                    continue
                rows = duckdb.connect().execute(f"select try_cast(cik as int), section_1, section_10 from '{raw}'").fetchall()
                jobs = [(cik, year, a, b, names.get(cik), ceos.get((cik, year), ())) for cik, a, b in rows if cik]
                with ProcessPoolExecutor(8) as pool:
                    done = list(pool.map(read, jobs, chunksize=40))
                firms, folk = [d[0] for d in done], [p for d in done for p in d[1]]
                pq.write_table(pa.table({k: list(v) for k, v in zip(("cik", "year", "employees", "founded"), zip(*firms))}, schema=pa.schema([("cik", pa.int32()), ("year", pa.int32()), ("employees", pa.int64()), ("founded", pa.int32())])), out)
                schema = pa.schema([("cik", pa.int32()), ("year", pa.int32()), ("who", pa.string()), ("born", pa.int32()), ("founder", pa.bool_()), ("sex", pa.string())])
                pq.write_table(pa.table({f.name: list(v) for f, v in zip(schema, zip(*folk))}, schema=schema), out.replace("report_", "reportceo_"))
                os.remove(raw)
                print("got", out, len(firms), "reports,", sum(f[2] is not None for f in firms), "headcounts,", sum(f[3] is not None for f in firms), "founding years,", len(folk), "CEOs,", sum(p[3] is not None for p in folk), "ages,", sum(p[4] for p in folk), "founders", flush=True)


if __name__ == "__main__":
    build([int(y) for y in sys.argv[1:]] or YEARS)
