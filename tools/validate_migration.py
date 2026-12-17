#!/usr/bin/env python3
"""Pre/post migration validator for one repository.

Usage: python tools/validate_migration.py REPO [--base main] [--head BRANCH]

Downloads .github/workflows from two refs and reports:
  * workflows removed / added / modified
  * for each retained workflow: python matrix + OS coverage before/after
  * whether the head version calls RECETOX/github-actions reusable workflows
Exit 0 = report only (a human/validator agent signs off), 1 = fetch failure.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from urllib.parse import quote


def gh_api(path: str, raw: bool = False) -> bytes | None:
    cmd = ["gh", "api", path]
    if raw:
        cmd += ["-H", "Accept: application/vnd.github.raw+json"]
    r = subprocess.run(cmd, capture_output=True)
    return None if r.returncode else r.stdout


def workflows(repo: str, ref: str) -> dict[str, str]:
    listing = gh_api(f"repos/{repo}/contents/.github/workflows?ref={ref}")
    if listing is None:
        return {}
    out = {}
    for e in json.loads(listing):
        if e["type"] == "file" and e["name"].endswith((".yml", ".yaml")):
            raw = gh_api(f"repos/{repo}/contents/{quote(e['path'])}?ref={ref}", raw=True)
            if raw is not None:
                out[e["name"]] = raw.decode("utf-8", "replace")
    return out


def summarize(txt: str) -> dict:
    os_lbl = sorted({k for k in ("ubuntu", "windows", "macos") if k in txt.lower() and "runs-on" in txt})
    return {
        "py": sorted(set(re.findall(r"[\"'](3\.\d+)[\"']", txt))),
        "os": os_lbl,
        "reusable": sorted(set(re.findall(r"uses:\s*RECETOX/github-actions/([\w./-]+)", txt))),
        "checkout": sorted(set(re.findall(r"actions/checkout@v(\d+)", txt))),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", help="e.g. RECETOX/freqsap")
    ap.add_argument("--base", default="main")
    ap.add_argument("--head", default="")
    args = ap.parse_args()

    base = workflows(args.repo, args.base)
    head = workflows(args.repo, args.head) if args.head else {}

    print(f"== {args.repo}: {args.base} -> {args.head or 'HEAD'} ==")
    for name in sorted(set(base) | set(head)):
        b, h = base.get(name), head.get(name)
        if b is not None and h is None:
            print(f"  - REMOVED {name}   (was: {summarize(b)})")
        elif h is not None and b is None:
            print(f"  + ADDED   {name}   (now: {summarize(h)})")
        elif b != h:
            print(f"  ~ MODIFIED {name}")
            print(f"      before: {summarize(b)}")
            print(f"      after : {summarize(h)}")
        else:
            print(f"  = unchanged {name}")
    if head:
        called = sorted({r for w in head.values() for r in summarize(w)["reusable"]})
        print(f"  reusables used on head: {called or 'NONE'}")
        local_tests = [n for n, w in head.items()
                       if re.search(r"pytest|tox|R CMD check", w) and not summarize(w)["reusable"]]
        if local_tests:
            print(f"  ::note repo-owned test runners (must be kept healthy): {local_tests}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
