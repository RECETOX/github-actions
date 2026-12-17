#!/usr/bin/env python3
"""Release gate: git tag == the uv-managed project version (policy D7).

The org has ONE versioning scheme: a static ``[project] version`` that is bumped
with ``uv version --bump <level>`` and committed together with ``uv.lock``; the
release is cut by tagging the same number. This tool proves the three sources
agree before anything is uploaded to PyPI, so a published artifact can never
claim a version it does not carry.

Usage:
    RELEASE_TAG=v1.2.3 python tools/check_release_version.py [REPO_ROOT]
    python tools/check_release_version.py [REPO_ROOT] --expect 1.2.3

Exit 1 on any mismatch.
"""
from __future__ import annotations

import argparse
import os
import sys
import tomllib
from pathlib import Path


def lock_version(root: Path, name: str) -> str | None:
    lock = root / "uv.lock"
    if not lock.is_file():
        return None
    data = tomllib.loads(lock.read_text("utf-8", "replace"))
    for pkg in data.get("package", []):
        if pkg.get("name") == name:
            return str(pkg.get("version"))
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".")
    ap.add_argument("--expect", default="", help="explicit version to compare with")
    args = ap.parse_args()

    root = Path(args.root)
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        print("::error::no pyproject.toml")
        return 1

    data = tomllib.loads(pyproject.read_text("utf-8", "replace"))
    project = data.get("project", {})
    name = str(project.get("name", ""))
    declared = str(project.get("version", ""))

    tag = args.expect or os.environ.get("RELEASE_TAG", "")
    tag = tag[1:] if tag.startswith("v") else tag

    if not declared:
        print("::error::[project] version is missing or dynamic - the org scheme is "
              "a static version bumped with 'uv version --bump'")
        return 1

    lock = lock_version(root, name)
    if lock is None:
        print(f"::error::{name} not found in uv.lock - run 'uv lock' and commit it")
        return 1

    rc = 0
    if lock != declared:
        print(f"::error::uv.lock says {lock} but pyproject.toml says {declared} - "
              "run 'uv lock' and commit the result")
        rc = 1
    if tag:
        if tag != declared:
            print(f"::error::release tag {tag} does not match the project version "
                  f"{declared} - bump with 'uv version', commit, then re-tag")
            rc = 1
    else:
        print("::notice::no RELEASE_TAG supplied - checked pyproject vs uv.lock only")

    if rc == 0:
        print(f"version gate OK: {name} {declared} (pyproject == uv.lock"
              f"{' == tag' if tag else ''})")
    return rc


if __name__ == "__main__":
    sys.exit(main())
