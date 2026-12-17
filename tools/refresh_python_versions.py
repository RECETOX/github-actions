#!/usr/bin/env python3
"""Rewrite versions/python-versions.json from endoflife.date (used by matrix-refresh)."""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import date
from pathlib import Path


def main() -> int:
    url = "https://endoflife.date/api/python.json"
    with urllib.request.urlopen(url, timeout=30) as r:  # noqa: S310 (fixed https URL)
        cycles = json.load(r)
    today = date.today()
    supported = []
    for c in cycles:
        eol = c.get("endOfLife")
        if not isinstance(eol, str):
            continue
        try:
            eol_d = date.fromisoformat(eol)
        except ValueError:
            continue
        cycle = str(c.get("cycle", ""))
        parts = cycle.split(".")
        if len(parts) < 2:
            continue
        if eol_d >= today:
            supported.append(".".join(parts[:2]))
    supported.sort(key=lambda s: tuple(int(x) for x in s.split(".")))
    path = Path("versions/python-versions.json")
    data = json.loads(path.read_text("utf-8"))
    if supported == data.get("supported"):
        print(f"unchanged: {supported}")
        return 0
    data["supported"] = supported
    data["updated"] = today.isoformat()
    path.write_text(json.dumps(data, indent=2) + "\n", "utf-8")
    print(f"updated: {' '.join(data.get('supported', []))} -> {' '.join(supported)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
