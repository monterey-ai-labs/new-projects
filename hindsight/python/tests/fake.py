"""A small made-up market with every field, for testing without the real data."""
import sys
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).parent.parent / "build"))
from panel import FIELDS


def make(path, companies=300, months=80, seed=4):
    rng = np.random.default_rng(seed)
    rows = []
    for k in range(companies):
        a = int(rng.integers(0, 30)) if k % 3 else 0
        b = months if k % 4 else int(rng.integers(a + 5, months))
        rows += [(k, m) for m in range(a, b)]
    company, month = np.array(rows).T
    n = len(rows)
    t = {"row": np.arange(n, dtype=np.int32), "company": company.astype(np.int32), "name": [f"Company {c}" for c in company], "ticker": [f"C{c}" for c in company],
         "month": [f"{2010 + m // 12}-{m % 12 + 1:02d}" for m in month], "tradable": rng.random(n) < 0.9, "fresh": rng.random(n) < 0.85, "founder_then": rng.random(n) < 0.1, "next_return": rng.normal(0.01, 0.1, n).astype(np.float32)}
    t["next_return"] = pa.array(t["next_return"], mask=month == months - 1)
    for name, (_, unit, _) in FIELDS.items():
        gap = rng.random(n) < 0.15
        if unit == "yes/no":
            t[name] = pa.array(rng.random(n) < 0.3, mask=gap)
        elif unit == "text":
            t[name] = pa.array(rng.choice(["male", "female"] if "gender" in name else ["Technology", "Energy", "Utilities"], n), mask=gap)
        elif name == "size_group":
            t[name] = pa.array(rng.integers(0, 10, n).astype(np.float32), mask=~t["tradable"])
        else:
            t[name] = pa.array(np.round(np.exp(rng.normal(3, 1, n)), 1 if k % 2 else 0).astype(np.float32), mask=gap & (name != "market_cap"))
    pq.write_table(pa.table(t), path)
