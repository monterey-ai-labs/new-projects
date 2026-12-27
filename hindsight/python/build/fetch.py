"""Step 0. Download the raw data: about 1.5 GB over the wire, 700 MB kept. Safe to stop and start again.

    python build/fetch.py            everything
    python build/fetch.py prices     one part

The large files are public copies of SEC data on Hugging Face. For those we fetch only the columns we need: a parquet
file keeps an index at its end, so we read that, work out which byte ranges matter, and skip the rest.
"""
import http.client
import json
import os
import queue
import re
import shutil
import struct
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import duckdb

HF = "https://huggingface.co/datasets/"
CONVERTED = "/resolve/refs%2Fconvert%2Fparquet/default/train/"
INSIDERS = "ZipLime/insider-trading"
FACTS = HF + "DenyTranDFW/edgar_xbrl_companyfacts/resolve/main/"
AGENT = {"User-Agent": "stock-research-tool/1.0"}
KEEP_FREE = 1e9  # stop before the disk gets this full
LOCAL = threading.local()


class Remote:
    def __init__(self, url):
        self.url, self.real, self.lock = url, None, threading.Lock()

    def address(self, fresh=False):
        """The file's direct address, which lasts a while, so we only ask for it now and then."""
        with self.lock:
            if fresh or not self.real or time.time() - self.at > 1500:
                with urllib.request.urlopen(urllib.request.Request(self.url, headers={**AGENT, "Range": "bytes=0-0"}), timeout=45) as r:
                    self.real, self.size, self.at = r.geturl(), int(r.headers["Content-Range"].split("/")[1]), time.time()
            return self.real

    def read(self, a, b):
        """Bytes a to b, over a connection each thread keeps open."""
        err = None
        for tries in range(14):
            try:
                u = urllib.parse.urlsplit(self.address(tries > 2))
                if getattr(LOCAL, "conn", None) is None or LOCAL.host != u.netloc:
                    LOCAL.conn, LOCAL.host = http.client.HTTPSConnection(u.netloc, timeout=40), u.netloc
                LOCAL.conn.request("GET", f"{u.path}?{u.query}", headers={**AGENT, "Range": f"bytes={a}-{b}"})
                r = LOCAL.conn.getresponse()
                data = r.read()
                if r.status == 206 and len(data) == b - a + 1:
                    return data
                err = r.status
            except Exception as e:
                err = e
            LOCAL.conn = None
            time.sleep(1 + tries)
        raise OSError(f"gave up: {err}")


def columns(url, out, names, conns=24, every=1):
    """Copy the named columns into a sparse local file, at the same positions, so DuckDB can read them normally. `every` samples row groups."""
    remote, part, log = Remote(url), out + ".part", out + ".done"
    remote.address()
    size = remote.size
    fd = os.open(part, os.O_RDWR | os.O_CREAT)
    os.ftruncate(fd, size)
    tail = remote.read(size - 8, size - 1)
    n = struct.unpack("<I", tail[:4])[0]
    piece = 1 << 17
    with ThreadPoolExecutor(16) as pool:
        index = b"".join(pool.map(lambda a: remote.read(a, min(a + piece, size - 8) - 1), range(size - 8 - n, size - 8, piece)))
    for data, at in ((index, size - 8 - n), (tail, size - 8), (b"PAR1", 0)):
        os.pwrite(fd, data, at)
    index = duckdb.connect().execute(f"""select path_in_schema, least(data_page_offset, coalesce(nullif(dictionary_page_offset, 0), data_page_offset)) a, total_compressed_size
        from parquet_metadata('{part}') where row_group_id % {every} = 0 order by a""").fetchall()
    ranges = []
    for path, a, length in index:
        if names and path.split(",")[0].strip().lower() not in names:
            continue
        if ranges and a - ranges[-1][1] < 6000 and a + length - ranges[-1][0] < 2 << 20:
            ranges[-1][1] = a + length
        else:
            ranges.append([a, a + length])
    ranges = [[a, min(a + (4 << 20), end)] for start, end in ranges for a in range(start, end, 4 << 20)]  # a dropped connection then costs little
    have = set(open(log).read().split()) if os.path.exists(log) else set()
    todo = queue.Queue()
    for r in ranges:
        if str(r[0]) not in have:
            todo.put(r)
    need = sum(b - a for a, b in ranges)
    if shutil.disk_usage(".").free - need < KEEP_FREE:
        raise SystemExit(f"Not enough free disk for {out}: it needs {need / 1e6:.0f} MB")
    lock, failed = threading.Lock(), []

    def work():
        while True:
            try:
                a, b = todo.get_nowait()
            except queue.Empty:
                return
            try:
                os.pwrite(fd, remote.read(a, b - 1), a)
                with lock, open(log, "a") as f:
                    f.write(f"{a}\n")
            except OSError as e:
                failed.append(e)

    threads = [threading.Thread(target=work, daemon=True) for _ in range(min(conns, max(1, len(ranges))))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    os.close(fd)
    if failed:
        raise OSError(f"{out}: {failed[0]}")
    os.rename(part, out)
    if os.path.exists(log):
        os.remove(log)


def keep(url, names, out, sql):
    """Fetch, keep only the rows and columns we use, and drop the rest."""
    if os.path.exists(out):
        return
    raw = out.replace("raw/", "raw/raw_")
    columns(url, raw, names)
    c = duckdb.connect()
    c.execute("set memory_limit='8GB'; set preserve_insertion_order=false")
    c.execute(f"copy ({sql.replace('RAW', raw)}) to '{out}.tmp' (format parquet, compression zstd)")
    os.rename(out + ".tmp", out)
    os.remove(raw)
    print("got", out, flush=True)


def whole(url, out):
    if not os.path.exists(out):
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120) as r, open(out + ".part", "wb") as f:
            shutil.copyfileobj(r, f)
        os.rename(out + ".part", out)
        print("got", out, flush=True)


def prices():
    """SEC fails-to-deliver: closing prices since 2010 for nearly every security, dead or alive."""
    for i in range(4):
        keep(f"{HF}XOOMAR/sec-fails-to-deliver{CONVERTED}{i:04d}.parquet", {"settlement_date", "cusip", "symbol", "price", "quantity"}, f"raw/ftd_{i}.parquet",
             "select cast(settlement_date as date) d, cusip, symbol, price::float price, quantity::bigint quantity from 'RAW' order by symbol, d")


def facts():
    """Every number in every annual and quarterly report, with the day it was filed."""
    from fundamentals import FLOWS, STOCKS
    tags = {t for group in (FLOWS, STOCKS) for v in group.values() for t in v.split()} | {"CommonStockSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"}
    dates = """try_cast("end" as date) e, try_cast(filed as date) filed, form"""
    keep(FACTS + "EntityCommonStockSharesOutstanding.parquet", {"source_folder", "val_text", "end", "filed", "form"}, "raw/shares.parquet", f"select cast(substr(source_folder, 4, 10) as int) cik, try_cast(val_text as double) v, {dates} from 'RAW'")
    keep(FACTS + "Facts_UsGaap.parquet", {"source_folder", "item", "unit_type", "val_text", "start", "end", "filed", "form"}, "raw/facts.parquet",
         f"""select cast(substr(source_folder, 4, 10) as int) cik, item, unit_type unit, try_cast(val_text as double) v, try_cast("start" as date) s, {dates} from 'RAW'
         where item in ({', '.join(map(repr, sorted(tags)))}) and unit_type in ('USD', 'shares', 'USD/shares', 'pure')""")


def insiders():
    """Form 4: who bought and sold, what job they had, and which ticker the company used that day."""
    url, paths = f"https://huggingface.co/api/datasets/{INSIDERS}/tree/main?recursive=true&limit=1000", []
    while url:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
            paths += [x["path"] for x in json.load(r) if x["path"].endswith(".parquet")]
            more = re.search(r'<([^>]+)>; rel="next"', r.headers.get("Link") or "")
            url = more and more[1]
    cols = "knowledge_date issuer_cik ticker insider_name insider_cik primary_role is_officer is_director transaction_code economic_type transaction_value shares price shares_owned_after is_10b5_1 is_derivative accession_number".split()
    jobs = [(p, None, f"raw/owners_{k}.parquet", "select * from 'RAW'") for k, p in enumerate(sorted(p for p in paths if p.startswith("data/owners/")))]
    for year in range(2009, 2027):
        jobs += [(p, set(cols), f"raw/insider_{year}_{k}.parquet", f"select {', '.join(sorted(cols))} from 'RAW'") for k, p in enumerate(sorted(p for p in paths if f"data/pit/knowledge_year={year}/" in p))]
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda j: keep(f"{HF}{INSIDERS}/resolve/main/{j[0]}", *j[1:]), jobs))


def companies():
    keep(f"{HF}open-edgar-sec/filing-catalog/resolve/main/company_profiles.parquet", {"cik", "identity", "classification", "listings"}, "raw/profiles.parquet",
         """select try_cast(cik as int) cik, "identity"."name" as company, "identity".former_names former_names, classification.sic_code sic, classification.entity_type entity_type, listings from 'RAW'""")
    for name in ("stock_officers", "stock_profile", "stock_split_events", "stock_dividend_events"):
        whole(f"{HF}defeatbeta/yahoo-finance-data/resolve/main/data/US/{name}.parquet", f"raw/{name}.parquet")
    whole(f"{HF}amoswskpf/chiefindex-open-ceo-panel/resolve/main/chiefindex_ceo_tenures_2003_2026.csv", "raw/ceo_tenures.csv")
    whole("https://site.warrington.ufl.edu/ritter/files/IPO-age.xlsx", "raw/ipo_age.xlsx")


def wikidata():
    where = {"cik": "?co wdt:P5531 ?cik .", "nyse": "?co p:P414 ?l . ?l ps:P414 wd:Q13677 ; pq:P249 ?tick .", "nasdaq": "?co p:P414 ?l . ?l ps:P414 wd:Q82059 ; pq:P249 ?tick ."}
    for role, prop in (("founder", "P112"), ("ceo", "P169")):
        for name, match in where.items():
            out = f"raw/wiki_{role}_{name}.json"
            if os.path.exists(out):
                continue
            q = f"""SELECT ?co ?coLabel ?cik ?tick ?inc ?p ?pLabel ?dob ?g WHERE {{ {match} ?co wdt:{prop} ?p . ?p wdt:P31 wd:Q5 . OPTIONAL {{ ?co wdt:P571 ?inc }} OPTIONAL {{ ?p wdt:P569 ?dob }}
                OPTIONAL {{ ?p wdt:P21 ?g }} SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en" }} }}"""
            with urllib.request.urlopen(urllib.request.Request("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"}), headers=AGENT), timeout=70) as r:
                rows = json.load(r)["results"]["bindings"]
            json.dump([{k: v["value"].rsplit("/", 1)[-1] if k in ("co", "p", "g") else v["value"] for k, v in b.items()} for b in rows], open(out, "w"))
            print("got", out, flush=True)


if __name__ == "__main__":
    os.makedirs("raw", exist_ok=True)
    for part in sys.argv[1:] or ["companies", "wikidata", "insiders", "prices", "facts"]:
        globals()[part]()
