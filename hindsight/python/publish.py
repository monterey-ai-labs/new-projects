"""Turn report.json into the page's results.json. The words live here, the numbers come from report.py."""
import json
import sys
from pathlib import Path

from words import ALL_LEAD, BY_SIZE, EXTRA, HOW, LEAD, NOTES, RULES, TITLE

r = json.load(open("report.json"))
ideas = {i["name"]: i for i in r["ideas"]}
since = lambda run: run["months"][0][:4]


def runs(i):
    pct = lambda v: f"{v * 100:.1f}%"
    equal = i["equal"] | {"name": "Equal amounts", "about": f"This exact rule, with the same amount in every stock. Checked each month since {since(i['equal'])}, after 0.2% on each trade. About {i['equal']['names']:.0f} companies at a time."}
    size = i["size"] | {"name": "By size", "about": f"This exact rule, with more in larger companies, the way the S&P 500 does it. Checked each month since {since(i['size'])}, after 0.2% on each trade."}
    out = [size, equal] if i["name"] in BY_SIZE else [equal, size]
    if "long" in i:
        x = i["long"]
        out.append(x | {"name": "Past 20 years", "about": f"{x['about']} Since {x['since'][:4]} it made {pct(x['since_a_year'])} a year, against {pct(x['since_index'])}."})
    keep = ("name", "about", "months", "mine", "index", "a_year", "index_a_year", "wins", "years", "fall", "index_fall")
    return [{k: v for k, v in x.items() if k in keep} for x in out]


def says(i):
    if i["verdict"] == "held":
        return "Passed every test."
    if i["verdict"] == "close":
        return "Pointed the right way in both halves, but not strongly enough to be sure."
    right = (i["late"] or 0) * (1 if i["side"] == "own" else -1) > 0
    return "Failed: " + ("the difference is small enough to be luck." if right else "it stopped working after 2017.")


page = {"title": TITLE, "lead": LEAD, "asof": r["asof"], "how": HOW, "all_lead": ALL_LEAD,
        "finalists": [{"name": n, "why": ideas[n]["why"], "rule": RULES[n], "held": NOTES.get(n) or says(ideas[n]), "runs": runs(ideas[n]), "today": ideas[n]["today"]} for n in [*r["finalists"], *EXTRA]],
        "all": sorted(({"name": i["name"] if i["side"] == "own" else f"Avoid: {i['name'][0].lower()}{i['name'][1:]}", "edge": i["equal"]["a_year"] - i["equal"]["index_a_year"], "a_year": i["equal"]["a_year"], "verdict": i["verdict"], "says": says(i)} for i in r["ideas"]), key=lambda i: -i["edge"])}
out = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "results.json")
out.write_text(json.dumps(page, separators=(",", ":"), default=float))
print(out, f"{out.stat().st_size / 1e3:.0f} KB")
