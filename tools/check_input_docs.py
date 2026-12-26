#!/usr/bin/env python3
"""Fail when a reusable workflow's DOCUMENTED inputs and DECLARED inputs disagree.

Why this exists: a reusable workflow rejects a call that passes an input it does not
declare, with "Unexpected input(s)" - and the whole calling job fails, not just the one
input. So a README row or a header `Usage:` block that still shows an input removed in
some earlier release is a trap laid for the next repository that migrates, and it is
green in CI right up until someone copies it.

Four inputs were removed in v1.0.7 (`working-directory`, `pytest_args`, `docs_extra`,
`covr`) and two stale references survived the edit: an example in docs.yml, an example
in r-package.yml, and a README row advertising `RHUB_TOKEN` as an input when it is a
secret. That is the class of thing this checks, mechanically, against the YAML as the
authority.

Rules:
  * a documented input that is not declared  -> fatal
  * a workflow missing from the README table -> fatal
  * a declared input missing from the table  -> reported, not fatal: the table lists what
    a caller normally passes, and that policy is stated in the README.
Usage: check_input_docs.py [repo-root]
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - the step installs pyyaml
    print("::error::pyyaml is required (the self-test step installs it)", file=sys.stderr)
    raise


def declared_inputs(workflow: Path) -> dict[str, object] | None:
    text = workflow.read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    if not isinstance(doc, dict):
        return None
    # `on:` is YAML 1.1 boolean True unless the file quotes it; both spellings occur here.
    on = doc.get(True, doc.get("on")) if isinstance(doc, dict) else None
    if not isinstance(on, dict) or "workflow_call" not in on:
        return None
    call = on.get("workflow_call") or {}
    return {k: (v or {}).get("default") for k, v in (call.get("inputs") or {}).items()}


def readme_table(root: Path) -> dict[str, list[str]]:
    rows: dict[str, list[str]] = {}
    text = (root / "README.md").read_text(encoding="utf-8")
    for m in re.finditer(r"^\| `([-\w.]+\.yml)` \|([^|]*)\|([^|]*)\|\s*$", text, re.M):
        rows[m.group(1)] = re.findall(r"`([\w-]+)`", m.group(3))
    return rows


def example_inputs(workflow: Path, declared: dict[str, object]) -> list[str]:
    """Keys shown under a `with:` in the file's own header comment block."""
    head = workflow.read_text(encoding="utf-8").split("name:", 1)[0]
    found, with_indent = [], None
    for line in head.splitlines():
        m_with = re.match(r"^#(?P<i>\s*)with:\s*$", line)
        if m_with:
            with_indent = len(m_with.group("i"))
            continue
        if with_indent is None:
            continue
        m_key = re.match(r"^#\s{%d,}(?P<key>[a-z_][a-z0-9_]*):" % (with_indent + 1), line)
        if m_key:
            if m_key.group("key") not in declared:
                found.append(m_key.group("key"))
        elif re.match(r"^#\s{1,%d}\S" % with_indent, line):
            with_indent = None  # back at with:'s own level: the example is over
    return found


def main(argv: list[str]) -> int:
    root = Path(argv[1]).resolve() if len(argv) > 1 else Path(__file__).resolve().parent.parent
    workflows = sorted((root / ".github/workflows").glob("*.yml"))
    if not workflows:
        print(f"::error::no workflows found under {root}", file=sys.stderr)
        return 1

    table = readme_table(root)
    fatal: list[str] = []
    notes: list[str] = []
    seen = 0

    for wf in workflows:
        declared = declared_inputs(wf)
        if declared is None:
            continue
        seen += 1
        name = wf.name

        if name not in table:
            fatal.append(f"{name}: reusable workflow with no row in the README table")
        else:
            documented, real = set(table[name]), set(declared)
            for ghost in sorted(documented - real):
                fatal.append(
                    f"{name}: README advertises input {ghost!r} which the workflow does not "
                    f"declare (a caller passing it fails the whole call)"
                )
            for unlisted in sorted(real - documented):
                notes.append(f"{name}: input {unlisted!r} is declared but not in the README row")

        for ghost in example_inputs(wf, declared):
            fatal.append(
                f"{name}: header Usage example passes {ghost!r}, which is not declared"
            )

    print(f"checked {seen} reusable workflows against README.md")
    for line in notes:
        print(f"  note: {line}")
    for line in fatal:
        print(f"::error::{line}")
    return 1 if fatal else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
