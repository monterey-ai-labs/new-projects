"""Rebuild everything: download, clean, join, and pack for the web page. Run it from the folder that should hold the raw data."""
import pathlib
import runpy

HERE = pathlib.Path(__file__).parent
for step in ("fetch", "reports", "prices", "fundamentals", "people", "panel"):
    print(f"--- {step}", flush=True)
    runpy.run_path(str(HERE / f"{step}.py"), run_name="__main__")
