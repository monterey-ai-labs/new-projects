"""Run every idea in ideas.py once and mark it against the rules written there."""
import json
import sys

import numpy as np

from hindsight import market, run
from hindsight.stats import t_stat, yearly
from ideas import IDEAS, SPLIT


def judge(side, name, query, why, m):
    sign = 1 if side == "own" else -1
    out = run(query, m)
    edge, on, months = np.array(out["returns"]) - out["peers"], np.array(out["counts"]) > 0, np.array(out["months"])
    early, late = on & (months <= SPLIT), on & (months > SPLIT)
    year = lambda pick: float(edge[pick].mean() * 12) if pick.sum() >= 12 else None
    t = lambda pick: float(v) if (v := t_stat(edge[pick])) == v else None
    top = [c for c, _ in sorted(out["gains"].items(), key=lambda g: -sign * g[1])[:3]]
    trimmed = run(query, m, skip=top)["stats"]["edge"]
    r = {"side": side, "name": name, "query": query, "why": why, "early": year(early), "late": year(late), "t_early": t(early), "t_late": t(late), "edge": out["stats"]["edge"], "t": out["stats"]["t"],
         "trimmed": trimmed, "cagr": out["stats"]["cagr"], "peers": out["stats"]["peers"], "names": out["stats"]["names"], "turnover": out["stats"]["turnover"], "months": int(on.sum()),
         "top": [m.db.execute("select any_value(name) from panel where company = ?", [int(c)]).fetchone()[0] for c in top]}
    right = lambda v: v is not None and v * sign > 0
    both = right(r["early"]) and right(r["late"]) and r["t_late"] is not None
    r["verdict"] = "held" if both and r["t_late"] * sign >= 2 and r["t"] * sign >= 3 and right(trimmed) else "close" if both and r["t"] * sign >= 2 else "failed"
    return r


if __name__ == "__main__":
    m = market(sys.argv[1] if len(sys.argv) > 1 else None)
    done = [judge(*i, m) for i in IDEAS]
    json.dump(done, open("marks.json", "w"), indent=1, default=float)
    show = lambda v: "   –  " if v is None else f"{v * 100:+6.1f}"
    print(f"{'':34}{'10-17':>7}{'18-26':>7}{'t late':>7}{'t all':>7}{'trim':>7}{'names':>6}")
    for r in done:
        print(f"{r['side']:6}{r['name'][:27]:28}{show(r['early'])} {show(r['late'])}{r['t_late'] or 0:7.1f}{r['t']:7.1f} {show(r['trimmed'])}{r['names']:6.0f}  {r['verdict']}")
