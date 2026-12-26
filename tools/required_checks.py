#!/usr/bin/env python3
"""Print the required-status-check names a repository actually produces.

Why this exists rather than a list in a doc: a status check only blocks when its name exists.
Jobs that come from a reusable workflow are reported as

    <caller job id> / <reusable job name>

which is not what the reusable workflow's own YAML calls the job. Measured on the sandboxes on
2026-12-26: `ci / Policy (uv-only + declared range)`, `ci / Test 3.12 / ubuntu-latest`,
`docs / Docs build (RTD parity)`, `lint / lint (lintr)`. Protect the shorter name, the ruleset
accepts it, the check never appears, and the branch is unprotected in a way nobody notices
until something merges that should not have. The matrix multiplies the problem: renaming a
job, or adding a Python version, changes the set silently.

Usage:  required_checks.py <org/repo> [ref]

Stdout is the sorted names (one per line, paste-safe); stderr is the gh snippet and the
caveats, so `> checks.txt` gives just the names.
"""
from __future__ import annotations

import subprocess
import sys


def gh(*args: str) -> str:
    r = subprocess.run(("gh", *args), capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"gh {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def resolve_sha(repo: str, ref: str) -> str:
    hexish = all(c in "0123456789abcdef" for c in ref) and len(ref) in (7, 40)
    if hexish:
        return gh("api", f"repos/{repo}/commits/{ref}", "--jq", ".object.sha").strip()
    return gh("api", f"repos/{repo}/git/ref/heads/{ref}", "--jq", ".object.sha").strip()


def check_names(repo: str, sha: str) -> list[str]:
    out = gh("api", f"repos/{repo}/commits/{sha}/check-runs?per_page=100", "--paginate",
             "--jq", ".check_runs[].name")
    return sorted({line for line in out.splitlines() if line.strip()})


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    repo = argv[1]
    ref = argv[2] if len(argv) > 2 else "HEAD"

    sha = resolve_sha(repo, ref)
    names = check_names(repo, sha)
    if not names:
        print(f"::error::no check runs for {repo}@{sha[:7]} - wrong ref, or the run has not "
              f"finished; a protection rule added now would name nothing", file=sys.stderr)
        return 1

    for name in names:
        print(name)

    print(f"\n# {len(names)} checks on {repo}@{sha[:7]}", file=sys.stderr)
    print(f"# gh api -X PUT /repos/{repo}/rulesets/<id> with required_status_checks:",
          file=sys.stderr)
    for name in names:
        print(f'#   {{ "context": "{name}" }},', file=sys.stderr)
    print("# Take the names from this output, never from the reusable workflow's YAML: a job",
          file=sys.stderr)
    print("# inside a reusable is prefixed with the CALLER's job id. Re-run after any job",
          file=sys.stderr)
    print("# rename or matrix change - the set moves with them and nothing warns you.",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
