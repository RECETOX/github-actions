#!/usr/bin/env python3
"""Consistency gate: declared Python support vs the CI matrix actually tested.

Run from the package repo root. Reads the effective matrix from MATRIX_JSON env
(the JSON printed by plan_matrix.py). Exit codes:
  1 -> a tested version is OUTSIDE the declared support range (false CI claim)
  warnings -> declared range is wider than tested range (silent support drop)
"""
from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from pathlib import Path


def parse_declared(root: Path) -> tuple[tuple[int, int] | None, tuple[int, int] | None]:
    """Return (min_version, max_cap) as (major, minor) tuples, either may be None.

    uv-only policy (D7): PEP 621 ``[project] requires-python`` is the single
    declaration - no poetry / setup.cfg fallbacks.
    """
    lo: tuple[int, int] | None = None
    hi: tuple[int, int] | None = None
    pyproj = root / "pyproject.toml"
    if pyproj.is_file():
        data = tomllib.loads(pyproj.read_text("utf-8", "replace"))
        spec: str | None = data.get("project", {}).get("requires-python")
        if spec:
            for m in re.finditer(r"~=\s*(\d+)\.(\d+)", spec):
                # compatible release: floor only (the ==X.* cap is not modelled)
                lo = (int(m.group(1)), int(m.group(2)))
            for m in re.finditer(r"==\s*(\d+)\.(\d+)", spec):
                cand = (int(m.group(1)), int(m.group(2)))
                lo = hi = cand
            for m in re.finditer(r">=\s*(\d+)\.(\d+)", spec):
                lo = (int(m.group(1)), int(m.group(2)))
            for m in re.finditer(r"<\s*(\d+)\.(\d+)", spec):
                cand = (int(m.group(1)), int(m.group(2)) - 1)  # exclusive cap
                hi = cand if hi is None or cand > hi else hi
            for m in re.finditer(r"<=\s*(\d+)\.(\d+)", spec):
                cand = (int(m.group(1)), int(m.group(2)))
                hi = cand if hi is None or cand > hi else hi
    return lo, hi


def key(text: str) -> tuple[int, int]:
    major, minor = text.split(".")[:2]
    return (int(major), int(minor))


def main() -> int:
    matrix = json.loads(os.environ.get("MATRIX_JSON", "{}"))
    tested = [key(p) for p in matrix.get("python", [])]
    if not tested:
        print("::warning title=consistency::no python versions in matrix - nothing to check")
        return 0
    lo, hi = parse_declared(Path(os.getcwd()))
    if lo is None and hi is None:
        print("::error title=consistency::no [project] requires-python in pyproject.toml - "
              "uv-only policy (D7) requires PEP 621 metadata (docs/MIGRATING.md#convert-to-uv)")
        return 1

    rc = 0
    if lo is not None:
        below = [t for t in tested if t < lo]
        if below:
            print(f"::error title=CI tests unsupported python::requires-python floor is "
                  f"{lo[0]}.{lo[1]} but matrix tests {['%d.%d' % t for t in below]}")
            rc = 1
    if hi is not None:
        above = [t for t in tested if t > hi]
        if above:
            print(f"::error title=CI tests beyond declared cap::declared cap is "
                  f"{hi[0]}.{hi[1]} but matrix tests {['%d.%d' % t for t in above]}")
            rc = 1
    if lo is not None and min(tested) > lo:
        print(f"::warning title=support floor not tested::declared floor "
              f"{lo[0]}.{lo[1]} is older than the oldest tested "
              f"{min(tested)[0]}.{min(tested)[1]} - raise requires-python or add an include")
    if hi is not None and max(tested) < hi:
        print(f"::warning title=declared cap untested::declared cap {hi[0]}.{hi[1]} "
              "is newer than the newest tested version")
    if rc:
        print("consistency check FAILED")
        return rc
    print(f"consistency OK: declared lo={lo} hi={hi}, tested="
          f"{sorted('%d.%d' % t for t in tested)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
