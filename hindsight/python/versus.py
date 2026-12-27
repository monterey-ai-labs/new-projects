"""How each idea did against the S&P 500 with dividends, from every start date, and what it would pick today.

Two sources, kept apart:
  ours   this project's table, 2010 on. Tests the exact rule.
  long   Portfolios made by finance researchers from the CRSP database, which includes every dead company, going back
         decades. They test the closest standard version of an idea, not the exact rule, and only exist for some.
"""
import json
import re
import sys
import urllib.request

import duckdb
import numpy as np

SPANS = {"1 year": 12, "3 years": 36, "5 years": 60, "10 years": 120}


def sp500(path="raw/sp500tr.json"):
    """Monthly returns of the S&P 500 with dividends reinvested, from Yahoo's ^SP500TR."""
    close = dict(map(tuple, json.load(open(path))))
    months = sorted(close)
    return {b: close[b] / close[a] - 1 for a, b in zip(months, months[1:])}


def french(path, section, column):
    lines = open(path, errors="replace").read().splitlines()
    at = next(i for i, line in enumerate(lines) if re.search(rf"{section} Weight(ed)? Returns -- Monthly", line))
    k = [x.strip() for x in lines[at + 1].split(",")].index(column)
    out = {}
    for line in lines[at + 2:]:
        p = [x.strip() for x in line.split(",")]
        if not re.fullmatch(r"\d{6}", p[0]):
            break
        if float(p[k]) > -99:
            out[f"{p[0][:4]}-{p[0][4:]}"] = float(p[k]) / 100
    return out


def open_source(path, signal):
    """The tenth of companies ranked best on one signal, from Open Source Asset Pricing."""
    rows = duckdb.connect().execute(f"select strftime(date, '%Y-%m'), ret from '{path}' where signalname = '{signal}' and port = '10' and ret is not null order by 1").fetchall()
    return {m: r / 100 for m, r in rows}


def yearly(r):
    return float(np.prod(1 + np.asarray(r)) ** (12 / len(r)) - 1)


def compare(months, mine, index):
    """Growth, and how often it won over every possible stretch of each length."""
    keep = [i for i, m in enumerate(months) if m in index]
    months = [months[i] for i in keep]
    a, b = np.array([mine[i] for i in keep]), np.array([index[m] for m in months])
    la, lb = np.concatenate([[0], np.cumsum(np.log1p(a))]), np.concatenate([[0], np.cumsum(np.log1p(b))])
    wins = {}
    for name, n in SPANS.items():
        if len(a) >= n + 12:
            gap = (la[n:] - la[:-n]) - (lb[n:] - lb[:-n])
            wins[name] = {"won": float((gap > 0).mean()), "tries": len(gap), "worst": float(np.exp(gap.min() * 12 / n) - 1), "median": float(np.exp(np.median(gap) * 12 / n) - 1)}
    path = np.exp(la)
    fall = lambda p: float((p / np.maximum.accumulate(p) - 1).min())
    years = {}
    for y in sorted({m[:4] for m in months}):
        i = [k for k, m in enumerate(months) if m[:4] == y]
        years[y] = [round(float(np.prod(1 + a[i]) - 1), 4), round(float(np.prod(1 + b[i]) - 1), 4), len(i)]
    return {"months": months, "mine": [round(float(x), 5) for x in a], "index": [round(float(x), 5) for x in b], "a_year": yearly(a), "index_a_year": yearly(b), "wins": wins, "fall": fall(path), "index_fall": fall(np.exp(lb)), "years": years}
