from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess, json, time, datetime


def fetch(symbol):
    p = Path(f"quotes/{symbol}.json")
    for i in range(4):
        try:
            if not p.exists():
                b = subprocess.check_output(
                    [
                        "curl",
                        "-fsSL",
                        "--compressed",
                        "--max-time",
                        "35",
                        "-A",
                        "Mozilla/5.0",
                        "https://query"
                        + str(i % 2 + 1)
                        + ".finance.yahoo.com/v8/finance/chart/"
                        + symbol.replace("^", "%5E")
                        + "?period1=1072915200&period2=1798243200&interval=1d",
                    ]
                )
                assert json.loads(b)["chart"]["result"]
                p.write_bytes(b)
            d = json.loads(p.read_bytes())["chart"]["result"][0]
            t = d["timestamp"]
            print(
                symbol,
                len(t),
                *[datetime.date.fromtimestamp(t[j]) for j in [0, -1]],
                round(d["indicators"]["adjclose"][0]["adjclose"][-1], 2),
                flush=True,
            )
            break
        except Exception as e:
            print(symbol, str(e)[:30], flush=True)
            time.sleep(i + 1)


funds = "SPY ^SP500TR QLD GLD QQQ SSO SMH VGT XLK IWM XLY XLP XLU XLB XLE XLF XLV XLI ITA SOXX IBB TLT SHY IEF RSP VTI VUG VTV MDY EFA EEM VNQ XBI XSD IWF IWD IGV IYW IHI XRT VCR IWC PRF XME IAI XOP XHB XPH IHF IYT IHE IAT IAK".split()
names = set(sum(json.load(open("held.json")).values(), []))
Path("quotes").mkdir(exist_ok=True)
with ThreadPoolExecutor(2) as pool:
    list(pool.map(fetch, sorted(names | set(funds))))
