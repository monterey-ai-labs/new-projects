"""Makes ../results.json, which the page draws.

Written before any idea had been run, so the finalists can't be chosen to look good:
  A finalist is an idea to own that held up, or came close, by the rules in ideas.py, and that also beat the S&P 500
  with dividends after costs from 2010 on, both with equal amounts in every stock and with more in larger companies.
  Finalists are ordered by the weaker of those two leads. At most five are shown. Every idea appears in the full list.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

from hindsight import market, run
from ideas import IDEAS
from judge import judge
from versus import compare, french, open_source, sp500

# The closest standard portfolio, where there is one. Chosen from its definition, before looking at its returns.
FRENCH, OPEN = "Ken French’s data library", "Open Source Asset Pricing"
LONG = {
    "Quiet shrinkers": (FRENCH, "Portfolios_Formed_on_NI.csv", "< 0", "Every company whose share count fell the year before, without this rule’s cash tests."),
    "Cash profits": (FRENCH, "Portfolios_Formed_on_OP.csv", "Hi 10", "The tenth of companies earning the most profit on their shareholders’ money. This rule goes by cash and by assets instead."),
    "Research counted as a loss": (OPEN, "oap_VW.parquet", "RD", "The tenth of companies spending the most on research for what they’re worth, without this rule’s test that the business brings in cash."),
    "Cash box with a heartbeat": (OPEN, "oap_VW.parquet", "NetDebtPrice", "The tenth of companies with the most cash, after debts, for what they’re worth, without this rule’s test that the business brings in cash."),
}
DATA = Path("raw")


def tidy(name):
    """MICRON TECHNOLOGY INC /DE/ -> Micron Technology Inc"""
    name = re.sub(r"\s*/[A-Z]{2,4}/?\s*$", "", name or "").strip()
    small = lambda w: w if (len(w) <= 3 and w.isalpha() and w not in "INC CO LTD THE AND NEW AIR BIO ONE SUN OIL GAS SEA ALL OF FOR".split()) or "." in w[:-1] or "&" in w else w.capitalize()
    return " ".join(small(w) for w in name.split()) if name.isupper() or sum(c.isupper() for c in name) > 0.6 * sum(c.isalpha() for c in name) else name


def picks(out, m):
    """What the idea holds at the newest month's end."""
    rows = {t: (n, c) for t, n, c in m.db.execute(f"select ticker, name, market_cap from panel where month = '{m.labels[-1]}' and tradable").fetchall()}
    held = [(t, *rows[t]) for t in out.now() if t in rows]
    return [{"ticker": t, "name": tidy(n), "cap": float(c), "weight": 1 / len(held)} for t, n, c in sorted(held, key=lambda h: -h[2])]


if __name__ == "__main__":
    m, index = market(sys.argv[1] if len(sys.argv) > 1 else None), sp500(DATA / "sp500tr.json")
    ideas = []
    for idea in IDEAS:
        j = judge(*idea, m)
        for way, extra in (("equal", ""), ("size", " with(weight = market_cap)")):
            out = run(j["query"] + extra, m)
            # empty months hold cash, so an idea that started late is judged from its first holding
            first = next((i for i, n in enumerate(out["counts"]) if n), 0)
            j[way] = compare(out["months"][first:], out["returns"][first:], index)
            j[way]["names"] = float(np.mean([n for n in out["counts"] if n] or [0]))
            if way == "equal":
                j["today"] = picks(out, m)
        j["lead"] = min(j["equal"]["a_year"] - j["equal"]["index_a_year"], j["size"]["a_year"] - j["size"]["index_a_year"])
        if LONG.get(j["name"]):
            source, f, column, about = LONG[j["name"]]
            r = french(DATA / f, "Value", column) if source == FRENCH else open_source(DATA / f, column)
            months = [x for x in sorted(r) if x in index]
            all_of_it = compare(months, [r[x] for x in months], index)
            months = [x for x in months if x >= "2006-01"]
            j["long"] = compare(months, [r[x] for x in months], index) | {"since": all_of_it["months"][0], "since_a_year": all_of_it["a_year"], "since_index": all_of_it["index_a_year"], "about": f"{about} Larger companies count for more, and there are no trading costs. From {source}, which includes companies that died."}
        ideas.append(j)
        show = lambda v: f"{v * 100:+6.1f}"
        print(f"{j['side']:6}{j['name'][:30]:32}{j['verdict']:7} t {j['t']:5.1f}  equal {show(j['equal']['a_year'])}  size {show(j['size']['a_year'])}  S&P {show(j['equal']['index_a_year'])}  now {len(j['today'])}", flush=True)
    finalists = sorted((j for j in ideas if j["side"] == "own" and j["verdict"] != "failed" and j["lead"] > 0), key=lambda j: -j["lead"])[:5]
    json.dump({"asof": str(m.labels[-1]), "ideas": ideas, "finalists": [f["name"] for f in finalists]}, open("report.json", "w"), default=float)
    print("finalists:", [f["name"] for f in finalists])
