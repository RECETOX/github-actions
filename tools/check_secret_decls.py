#!/usr/bin/env python3
"""Every secret a workflow dereferences must be declared in its own header.

In a reusable workflow, `${{ secrets.foo }}` for a name not listed under
`on.workflow_call.secrets` does not fail - it expands to the empty string. Most
of this org's steps treat empty as "skip" (codecov upload, project automation),
so a typo'd or renamed secret quietly removes capability instead of reporting a
problem. That is the failure mode this checks for, on both shapes:

* reusable workflow  -> every used name must be declared in workflow_call.secrets
* local workflow     -> only the built-in GITHUB_TOKEN may be used at all

Usage: python tools/check_secret_decls.py [path-to-.github/workflows]
"""
from __future__ import annotations

import pathlib
import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover
    print("::error::check_secret_decls needs PyYAML: uv run --with pyyaml ...", file=sys.stderr)
    raise

BUILTIN = {"GITHUB_TOKEN"}


def code_only(text: str) -> str:
    """Drop comment lines: header comments quote the CALLER's spelling
    (`secrets.CODECOV_TOKEN`), which is not what this file dereferences."""
    return "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))


def check(workflows: pathlib.Path) -> list[str]:
    problems: list[str] = []
    for path in sorted(workflows.glob("*.y*ml")):
        used = set(re.findall(r"secrets\.([A-Za-z_][\w-]*)", code_only(path.read_text("utf-8", "replace"))))
        used -= BUILTIN
        doc = yaml.safe_load(path.read_text("utf-8", "replace")) or {}
        # PyYAML reads the `on:` key as boolean True
        trigger = doc.get("on", doc.get(True)) or {}
        call = trigger.get("workflow_call") or {}
        declared = set(call.get("secrets") or {})
        undeclared = used - declared
        if undeclared:
            where = "declares only " + ", ".join(sorted(declared)) if declared else "is not a reusable workflow"
            problems.append(f"{path.name}: uses {', '.join(sorted(undeclared))} but {where}")
    return problems


def main() -> int:
    target = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows")
    if not target.is_dir():
        print(f"::error file={target}::no such directory", file=sys.stderr)
        return 2
    problems = check(target)
    for msg in problems:
        print(f"::error::{msg}")
    if not problems:
        print(f"secret declarations OK ({len(list(target.glob('*.y*ml')))} workflows)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
