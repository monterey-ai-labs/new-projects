"""Step 5. Pack the table for the web page: one small zipped file per field."""
import gzip
import json
import pathlib

import duckdb
import numpy as np

from panel import FIELDS, HIDDEN

BITS = {"next_return": 13, "price": 12}  # digits kept, in binary. Nine bits is about 0.1%, finer than the filings deserve


def pack(values, bits):
    """Round, then stack each number's four bytes separately, which zips several times smaller."""
    raw = values.astype("<f4").view("<u4")
    drop = 23 - bits
    nan = np.isnan(values)
    rounded = ((raw.astype(np.uint64) + (1 << drop >> 1)) >> drop << drop).astype("<u4")
    rounded[values == 0] = 0
    rounded[nan] = 0x7FC00000
    return rounded.view("u1").reshape(-1, 4).T.tobytes()


def build(panel="panel.parquet", out="data", about="", people="", headcount=""):
    c = duckdb.connect()
    folder = pathlib.Path(out)
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.bin"):
        old.unlink()
    save = lambda name, data: (folder / f"{name}.bin").write_bytes(gzip.compress(data, 9, mtime=0))
    months = [r[0] for r in c.execute(f"select distinct month from '{panel}' order by 1").fetchall()]
    co = c.execute(f"""select company, arg_max(name, month), arg_max(ticker, month), count(*), min(month), max(month) from '{panel}' group by 1 order by 1""").fetchall()
    save("companies", json.dumps({"name": [r[1] for r in co], "ticker": [r[2] for r in co], "length": [r[3] for r in co], "first": [months.index(r[4]) for r in co], "gone": [int(r[5] < months[-1]) for r in co]}, separators=(",", ":")).encode())
    fields = {}
    for name in [*FIELDS, *HIDDEN]:
        group, unit, text = FIELDS.get(name, ("", HIDDEN.get(name), ""))
        got = c.execute(f'select "{name}" from \'{panel}\' order by row').fetchnumpy()[name]
        f = {"file": f"{name.replace('.', '_')}.bin"}
        if text:
            f.update(group=group, unit=unit, about=text)
        if unit == "text":
            values = sorted({v for v in np.ma.compressed(np.ma.masked_equal(np.ma.asarray(got), None)) if v})
            code = {v: i for i, v in enumerate(values)}
            data = bytes(code.get(v, 255) if v is not None else 255 for v in np.ma.filled(got, None))
            f.update(kind="cat", values=values)
        elif unit in ("yes/no", "bool"):
            data = np.where(np.ma.getmaskarray(got), 255, np.ma.filled(got, False).astype(np.uint8)).astype(np.uint8).tobytes()
            f.update(kind="bool")
        else:
            data = pack(np.ma.filled(got.astype(np.float32), np.nan), BITS.get(name, 9))
            f.update(kind="num")
        save(f["file"][:-4], data)
        fields[name] = f
    (folder / "manifest.json").write_text(json.dumps({"months": months, "about": about, "people": people, "headcount": headcount, "fields": fields}, indent=1))
    sizes = {p.name: p.stat().st_size for p in folder.glob("*")}
    print(f"{sum(sizes.values()) / 1e6:.1f} MB in {len(sizes)} files; largest", sorted(sizes.items(), key=lambda x: -x[1])[:4])


if __name__ == "__main__":
    build()
