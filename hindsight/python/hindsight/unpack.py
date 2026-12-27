"""Turn the web page's packed files back into one table, so Python works without rebuilding anything."""
import gzip
import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq


def unpack(folder, out):
    folder = Path(folder)
    read = lambda name: gzip.decompress((folder / name).read_bytes())
    manifest, co = json.loads((folder / "manifest.json").read_text()), json.loads(read("companies.bin"))
    length = np.array(co["length"])
    n = int(length.sum())
    company = np.repeat(np.arange(len(length)), length)
    month = np.arange(n) - np.repeat(np.cumsum(length) - length, length) + np.repeat(co["first"], length)
    pick = lambda values, index, gap=None: pa.DictionaryArray.from_arrays(pa.array(index, pa.int32(), mask=gap), pa.array(values, pa.string())).cast(pa.string())
    table = {"row": pa.array(np.arange(n), pa.int32()), "company": pa.array(company, pa.int32()), "name": pick(co["name"], company), "ticker": pick(co["ticker"], company), "month": pick(manifest["months"], month)}
    for name, f in manifest["fields"].items():
        raw = np.frombuffer(read(f["file"]), np.uint8)
        if f["kind"] == "num":
            v = raw.reshape(4, -1).T.copy().view("<f4").ravel()
            table[name] = pa.array(v, mask=np.isnan(v))
        elif f["kind"] == "bool":
            table[name] = pa.array(raw == 1, mask=raw == 255)
        else:
            table[name] = pick(f["values"], np.where(raw == 255, 0, raw).astype(np.int32), raw == 255)
    pq.write_table(pa.table(table), out, compression="zstd")
    return out
