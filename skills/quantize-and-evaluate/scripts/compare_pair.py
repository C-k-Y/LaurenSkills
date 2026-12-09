"""Compatibility entry point for the original quantize-and-evaluate CLI."""

import runpy
from pathlib import Path


if __name__ == "__main__":
    script = Path(__file__).resolve().parents[2] / "quantize-autoeval/scripts/compare_pair.py"
    if not script.is_file():
        raise SystemExit("Install quantize-autoeval next to quantize-and-evaluate, or run its packaged CLI directly.")
    runpy.run_path(str(script), run_name="__main__")
