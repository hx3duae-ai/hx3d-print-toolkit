"""Repeatable micro-benchmark for G-code inspection (no third-party deps)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import statistics
import time

from hx3d_print_toolkit.slicer import inspect_sliced_gcode


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("gcode", nargs="?", default=str(
        Path(__file__).parents[1] / "tests" / "fixtures" / "slicer" / "golden-fake-1.2.3.gcode"
    ))
    parser.add_argument("--iterations", type=int, default=20)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be positive")
    path = Path(args.gcode)
    timings = []
    for _ in range(args.iterations):
        started = time.perf_counter()
        inspect_sliced_gcode(path)
        timings.append(time.perf_counter() - started)
    print(json.dumps({
        "fixture": path.name,
        "iterations": args.iterations,
        "median_seconds": statistics.median(timings),
        "minimum_seconds": min(timings),
        "maximum_seconds": max(timings),
        "bytes": path.stat().st_size,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
