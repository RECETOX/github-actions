# Development (Python)

Local development setup for RECETOX Python packages. How CI is organised and
why: see [CONTRIBUTING.md](CONTRIBUTING.md).

## One tool: uv

Every RECETOX Python repository manages dependencies, environments, builds,
publishing and version bumps with [uv](https://docs.astral.sh/uv/) - and with
nothing else. There is no Poetry, pipenv, `setup.py`, hand-written
`requirements.txt` or conda environment for Python: the CI `policy` job fails
repositories that add one. If you find yourself reaching for another tool, the
shared workflow is missing something - open an issue against
`RECETOX/github-actions`.

## Requirements

- [uv](https://docs.astral.sh/uv/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Python >= 3.11 - you do not install it yourself: uv provisions the
  interpreter named in `.python-version` / `requires-python`.

## Quickstart

```bash
uv sync --extra test   # creates .venv from uv.lock, installs project + test extras
uv run pytest          # runs tests and writes coverage.xml (uploaded by CI)
uv run ruff check .    # lint
uv run ruff format .   # format (same rules as the pre-commit hooks)
uv run mypy            # type-check src/
```

`uv run <cmd>` always executes inside the project environment; prefer it over
activating the venv manually. `uv sync --extra docs` adds the documentation
stack (`uv run mkdocs serve` previews the site).

## Dependencies

| Task | Command |
|---|---|
| add a runtime dependency | `uv add numpy` |
| add a test/docs-only dependency | `uv add --optional test pytest` / `--optional docs mkdocs-material` |
| remove one | `uv remove numpy` |
| upgrade everything | `uv lock --upgrade && uv sync` |
| upgrade one package | `uv lock --upgrade-package numpy && uv sync` |
| install exactly what CI installs | `uv sync --locked` (fails if `uv.lock` is stale) |

Rules:

- `pyproject.toml` (`[project]` + `[project.optional-dependencies]`) declares
  *what* you need; `uv.lock` records the exact resolution and **must be
  committed** - CI refuses to run without it and never re-locks.
- **Lint/type tooling is not declared by the package**: CI injects the
  org-pinned ruff and mypy (`versions/tool-versions.txt` upstream), so leave
  them out or leave them open - either way CI decides the version.
- **Docs tooling is different: declare it, and name the builder**
  (`uv add --optional docs mkdocs mkdocs-material`). Read the Docs installs
  exactly the `[docs]` extra and cannot see the org pin file, so CI and RTD can
  only resolve identically if the builder comes from your own `uv.lock`.
- Commit `pyproject.toml` and `uv.lock` together.

## Pre-commit

```bash
uv run pre-commit install
uv run pre-commit run --all-files
```

Keep hooks green before pushing; CI assumes the same ruff lint/format rules.

## Versioning and releases

One scheme, no exceptions: a static `version` in `pyproject.toml`, bumped with
uv, and a git tag with the same number. No `setuptools-scm`, no
`dynamic = ["version"]`, no hand-edited `__version__` - the release job checks
that tag, `pyproject.toml` and `uv.lock` agree and fails otherwise.

```bash
uv version --bump minor            # rewrites pyproject.toml (and the lock entry)
uv lock                            # keep uv.lock in sync
git commit -am "release: v0.6.0"
git tag v0.6.0 && git push --follow-tags
gh release create v0.6.0 --generate-notes   # the publish job runs on this event
```

`uv version` (no arguments) prints the current version. Pre-releases:
`uv version 0.7.0rc1`.

## Documentation

Documentation is hosted by **Read the Docs** - the only Python doc host in this
org - and there is nothing to deploy and nothing to authorise: RTD pulls from
GitHub, and `.readthedocs.yaml` in this repository is its complete build
configuration (RTD ignores its dashboard settings while that file exists). No
token, no webhook, no Pages.

```bash
uv sync --extra docs
uv run mkdocs serve               # live preview
uv run mkdocs build --strict      # exactly what CI and RTD run
# sphinx repos instead:
uv run python -m sphinx -b html -W --keep-going docs docs/_build/html
```

- Add a page: create the file, then list it in `mkdocs.yml` `nav:` (or the
  `toctree:` in `docs/index.rst`). An orphan page is a warning, and warnings are
  errors here.
- Add docs-only tooling: `uv add --optional docs <package>` - Read the Docs
  installs exactly that extra.
- `.readthedocs.yaml` must stay a `version: 2` file with a single
  `method: uv` / `command: sync` install entry; that is what makes CI's `docs.yml`
  job and the RTD build resolve the same `uv.lock`.
- The site lives at `https://<slug>.readthedocs.io/` where `<slug>` is the
  repository name with underscores turned into dashes. README badges and
  `[project.urls] Documentation` must use that URL - `check_rtd_config.py` in CI
  complains when they do not.
- `latest` tracks the default branch; tagged releases appear as their own
  versions automatically once the tag is pushed.

## Tests that cannot run on CI must self-skip

CI runs the full test suite in the default matrix: every officially
supported CPython version on ubuntu, windows and macOS. Rules:

- Never delete, comment out, or deselect a test just because it fails on
  CI. Make it skip itself with a stated reason.
- One-off conditions:

```python
import os

import pytest

@pytest.mark.skipif(os.getenv("CI") is not None, reason="needs a local display")
def test_opens_plot():
    ...
```

- Recurring conditions belong in a registered marker (the template's
  `tests/conftest.py` registers `requires_external_service` and marks those
  items to skip on CI):

```python
@pytest.mark.requires_external_service
def test_uses_live_api():
    ...
```

- Long-running or environment-specific suites (nightly, integration against
  external services) live in repo-owned workflow files, never in the shared
  reusable workflow.

## Coverage

pytest writes `coverage.xml` via `pytest-cov` and CI uploads it to Codecov.
Set `CODECOV_TOKEN` (org or repository secret): Codecov rejects tokenless
uploads, so without it the coverage number is computed and printed but never
uploaded, and the run says so in a warning.
