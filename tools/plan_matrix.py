#!/usr/bin/env python3
"""Plan the CI matrix for RECETOX reusable workflows.

Reads the org-default Python matrix (versions/python-versions.json next to the
workflow, unless a literal JSON list is passed), the `os` JSON input and the
`exclude` JSON input, and prints a GitHub Actions matrix as a single-line JSON
object on stdout.

Exclude entries may be:
  "3.14+windows"            shorthand (os suffix '-latest' is matched loosely)
  {"python": "3.14", "os": "windows-latest"}
Anything that cannot be parsed is reported via a ::warning annotation on
**stderr** (stdout carries only the JSON, so callers can pipe it) but does
not fail the job.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def default_python_versions() -> list[str]:
    here = Path(__file__).resolve().parent.parent  # repo root
    data = json.loads((here / "versions" / "python-versions.json").read_text("utf-8"))
    return list(data["supported"])


def norm_os(value: str) -> str:
    v = value.lower()
    for family in ("ubuntu", "windows", "macos"):
        if v.startswith(family):
            return family
    return v


def main() -> int:
    py_raw = os.environ.get("INPUT_PYTHON_VERSIONS", "auto").strip()
    if py_raw == "auto":
        pythons = default_python_versions()
    else:
        pythons = [str(p) for p in json.loads(py_raw)]

    oses = [str(o) for o in json.loads(os.environ.get("INPUT_OS", '["ubuntu-latest","windows-latest","macos-latest"]'))]

    excludes_in = json.loads(os.environ.get("INPUT_EXCLUDE", "[]"))
    excludes: list[dict[str, str]] = []
    for item in excludes_in:
        if isinstance(item, str) and "+" in item:
            py, os_part = item.split("+", 1)
            excludes.append({"python": py.strip(), "os": os_part.strip()})
        elif isinstance(item, dict) and ("python" in item or "os" in item):
            excludes.append({k: str(v) for k, v in item.items()})
        else:
            print(f"::warning title=invalid exclude::ignored exclude entry {item!r}; "
                  'use "3.14+windows-latest" or {"python":"3.14","os":"windows-latest"}',
                  file=sys.stderr)

    # sanity: drop excludes that match nothing (stale excludes would silently rot)
    live = []
    for ex in excludes:
        py, o = ex.get("python"), ex.get("os")
        py_ok = py is None or py in pythons
        os_ok = o is None or any(norm_os(o) == norm_os(c) for c in oses)
        if py_ok and os_ok:
            live.append(ex)
        else:
            print(f"::warning title=stale exclude::exclude {ex} matches no cell "
                  "of the current matrix - remove it", file=sys.stderr)

    matrix = {"os": oses, "python": pythons, "exclude": live}
    print(json.dumps(matrix))  # stdout carries ONLY the JSON
    return 0


if __name__ == "__main__":
    sys.exit(main())
