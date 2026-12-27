from pathlib import Path
import json, pandas as pd
import numpy as np

cache = Path("quotes")


def prices(t):
    r = json.loads((cache / (t + ".json")).read_bytes())["chart"]["result"][0]
    return pd.Series(
        r["indicators"]["adjclose"][0]["adjclose"],
        index=pd.to_datetime(r["timestamp"], unit="s", utc=True)
        .normalize()
        .tz_localize(None),
    )


files = Path(".")
cal = pd.read_csv(files / "filings.csv", index_col=1, parse_dates=[1])
held = json.loads((files / "held.json").read_text())
p = pd.DataFrame(
    {t: prices(t) for t in set(sum(held.values(), [])) | {"SOXX", "GLD", "^SP500TR"}}
).loc["2004-01-01":"2026-12-01"]
p = p[p["^SP500TR"].notna()]
entry = p.groupby([p.index.year, p.index.month]).head(1).loc["2004-12-01":].index
m = p.resample("ME").last()
out = pd.read_csv(files / "observations.csv")
for j in range(3):
    targets = []
    for d in entry:
        last = m.loc[m.index < d]
        if j == 0:
            target = [
                "SOXX" if last.SOXX.iloc[-1] > 0.9 * last.SOXX.tail(9).max() else "GLD"
            ]
        elif d.year >= 2006 and d >= pd.Timestamp("2006-12-01") and d.month % 3 == 0:
            q = cal[cal.index < d].iloc[-1, 0]
            names = held[q][: (5 if j == 2 else 15)]
            if "GOOGL" in names and "GOOG" in names:
                names.remove("GOOG")
            r = last[names]
            if j == 1:
                leader = r.pct_change(periods=9, fill_method=None).iloc[-1].idxmax()
                target = [
                    leader
                    if r[leader].iloc[-1] / r[leader].tail(9).max() > 0.90
                    else "GLD"
                ]
            else:
                target = (r.iloc[-1] / r.tail(13).max()).nlargest(3).index.tolist()
        else:
            target = None
        targets.append(target)

    def verify(start, end):
        wealth = 1.0
        cash = 1.0
        units = {}
        history = []
        monthly = []
        for i in range(start, end):
            dt = entry[i]
            monthly.append(wealth)
            if targets[i]:
                turnover = sum(
                    abs(
                        units.get(k, 0) * p.loc[dt, k]
                        - (wealth / len(targets[i]) if k in targets[i] else 0)
                    )
                    for k in set(units) | set(targets[i])
                )
                units = {
                    k: (wealth - turnover * 0.001) / len(targets[i]) / p.loc[dt, k]
                    for k in targets[i]
                }
            path = p.loc[dt : entry[i + 1], list(units)].dot(pd.Series(units))
            history.extend(path.iloc[:-1])
            wealth = path.iloc[-1]
        history.append(wealth)
        monthly.append(wealth)
        if start == 24:
            np.testing.assert_allclose(monthly, out.iloc[:, j + 2], rtol=0.0000001)
        print(j, wealth, min(history / np.maximum.accumulate(history) - 1))

    if j == 0:
        verify(0, 24)
    verify(24, len(entry) - 1)
    print(targets[-1])
