# RECETOX/github-actions

Reusable CI for every RECETOX package repo. All test/lint/typecheck/coverage/
docs/publish **logic** and all **workflow tooling pins** live here; package
repositories only *declare* (matrix excludes, extras, channel).

Status: **v1 sandbox phase** - validate in `qa-py-sandbox` / `qa-r-sandbox`
before tagging `v1.0.0`. Migration runbook: [docs/MIGRATING.md](docs/MIGRATING.md).

## Principles

1. **uv is the only Python tool** (D7). Dependencies, environments, lockfiles,
   builds, publishing and version bumps all go through uv - no poetry, no
   pipenv, no `setup.py`, no hand-written `requirements.txt`, no conda
   environments for Python. The `policy` job in `python-package.yml` plus
   `tools/check_uv_only.py` fail any repo that grows a second way; conda stays
   only as a *published channel* that `conda-smoke.yml` validates.
2. **Defaults are the policy**: all officially supported CPython versions
   (`versions/python-versions.json`, monthly auto-refresh) ×
   `ubuntu-latest` + `windows-latest` + `macos-latest`. Deviating requires an
   `exclude:` entry with an issue link - the planner warns on stale excludes.
3. **Tests must be CI-safe**: the shared workflow runs plain `pytest` /
   `R CMD check`; anything that cannot run here self-skips (markers) and is
   executed by a repo-owned dedicated workflow (`tools/validate_migration.py`
   lists those so they cannot silently rot).
4. **One place for tooling deps**: `versions/tool-versions.txt` (uv, ruff, mypy,
   sphinx, mkdocs, twine, ...), injected with `uv run --with <tool>==<pin>` /
   `uvx`. One PR here updates the whole org. Package *runtime* deps stay in the
   package's own `pyproject.toml` / `uv.lock`.
5. **Declared range == tested range**: `tools/check_declared_range.py` fails CI
   when the matrix tests versions outside `[project] requires-python` (and warns
   on silent support drops).
6. **No SonarCloud** (D1): CodeQL + ruff + mypy are the static layer;
   coverage is **Codecov** for Python *and* R.
7. **Publishing via OIDC trusted publishing** - no PyPI tokens (owner must
   register the trusted publisher once per project; reminder is printed by
   `python-publish.yml`).
8. **Read the Docs is the only Python docs host** (D2'). `.readthedocs.yaml` in
   the repo is the entire publishing configuration - RTD ignores its dashboard
   when that file exists - so there is no token, webhook or deploy job anywhere.
   `docs.yml` builds the docs exactly the way RTD will build them (same
   interpreter, same builder, same `uv.lock`) and fails the PR otherwise. R
   packages keep their own answer: pkgdown on GitHub Pages via `r-pkgdown.yml`.

## The one way to manage a Python package (D7)

| Task | Command (run in the package root) |
|---|---|
| create a new package | use `RECETOX/python-package-template`, then `python configure.py` |
| add / remove a dependency | `uv add pkg` / `uv remove pkg` (extras: `uv add --optional test pytest`) |
| create/refresh the lockfile | `uv lock` (commit `uv.lock`; CI uses `uv sync --locked`) |
| create the dev environment | `uv sync --extra test` (interpreter pinned in `.python-version`) |
| run anything inside it | `uv run pytest`, `uv run ruff check .`, `uv run mypy` |
| upgrade deps | `uv lock --upgrade` (or `--upgrade-package pkg`), then re-run tests |
| bump the version | `uv version --bump patch\|minor\|major` (updates `pyproject.toml` + `uv.lock`) |
| cut a release | commit the bump, `git tag vX.Y.Z && git push --follow-tags`, `gh release create vX.Y.Z` |
| build | `uv build` (backend declared in `[build-system]`; `uv_build` for new packages) |
| publish | `uv publish --trusted-publishing always` (CI only, OIDC - no token) |
| one-off CLI tool | `uvx ruff@0.17.7 check .` (workflow tooling is pinned centrally) |

Forbidden (the gate fails on these): `poetry.lock`, `[tool.poetry]`, `Pipfile`,
`setup.py`, `environment.yml`/`conda-lock.yml`, hand-maintained
`requirements*.txt` (`uv export` output is fine), `dynamic = ["version"]`,
`setuptools-scm`/`hatch-vcs`/`versioningit`, `pdm`.

## Reusable workflows

| Workflow | Inputs (main) | Notes |
|---|---|
| `python-package.yml` | `python_versions` `os` `exclude` `extras` `run_lint` `run_typecheck` `coverage` `pytest_args` | plan → policy (uv-only + declared range) → lint → typecheck → test matrix (Codecov per cell) |
| `python-publish.yml` | `test_pypi` `python_version` | tag==version gate → `uv build` → `uvx twine check` → `uv publish --trusted-publishing`; caller sets `id-token: write` |
| `docs.yml` | `rtd_config` `docs_extra` `fail_on_warning` | one workflow for both builders: reads `.readthedocs.yaml` to pick sphinx/mkdocs + interpreter, builds strict, publishes nothing (RTD hosts) |
| `conda-smoke.yml` | `package` `module` `channel` | checks a *published* conda channel (not a dev env) |
| `codeql.yml` | `language` | prefer org code-scanning *default setup* over calling this |
| `housekeeping.yml` | `cff` `link_check` | + project-board automation when `project_token` set |
| `r-package.yml` | `os` `r_versions` `covr` `check_flags` | gold standard = parameterized `mzmlr` setup |
| `r-lint.yml` / `r-pkgdown.yml` / `r-rhub.yml` | see files | pkgdown deploys to GitHub Pages |

Caller (whole `ci.yml` of a package repo):

```yaml
name: CI
on: [push, pull_request]
permissions:
  contents: read
jobs:
  ci:
    uses: RECETOX/github-actions/.github/workflows/python-package.yml@v1
    with:
      extras: "[test]"
      exclude: '["3.11+windows-latest"]'   # example - keep issue link as comment
  docs:
    uses: RECETOX/github-actions/.github/workflows/docs.yml@v1
    with:
      docs_extra: docs
```

### Docs (D2')

`docs.yml` does not publish, so a docs job needs no `pages`/`id-token`
permissions and no secret. What it does instead is read `.readthedocs.yaml` and
reproduce that build, which means three things must agree in the repo:

| File | Declares |
|---|---|
| `.readthedocs.yaml` | builder (`sphinx:` or `mkdocs:`), its config path, the interpreter, `fail_on_warning`, and `method: uv` + `command: sync` + `extras: [docs]` (RTD allows exactly one install entry) |
| `pyproject.toml` `[docs]` extra | the docs tooling itself - name the builder (`uv add --optional docs sphinx` or `mkdocs`), because RTD cannot see `versions/tool-versions.txt` |
| `uv.lock` | the resolution both CI and RTD install, so they cannot drift |

`tools/check_rtd_config.py` validates the file and is what `docs.yml` reads its
parameters from; `tools/check_uv_only.py` additionally fails the `policy` job if
documentation exists with no `.readthedocs.yaml`, or if that file installs with
pip/conda/requirements. If the repo's resolved builder major differs from
`versions/tool-versions.txt`, the docs job prints a drift warning - a
reminder, not a failure.

## Composite actions

| Action | Purpose |
|---|---|
| `actions/setup-uv` | installs the pinned uv + configures the uv cache; no project needed |
| `actions/setup-python-env` | uv-only project environment: policy guard → CPython → `uv sync --locked` |
| `actions/setup-r-env` | pandoc + R + `setup-r-dependencies` for the R workflows |

## Pinning & releases

- Reusable workflows are consumed by **tag** (`@v1` moves with minor releases;
  `@v1.2.0` for strict pinning). Never `@main` from package repos.
- What a tag actually pins, because the workflows reach back into this repo at
  run time - three different sources, deliberately:

  | Fetched from | What | Why |
  |---|---|---|
  the caller's tag (`github.action_ref`) | `versions/tool-versions.txt`, via `actions/setup-uv` | tool pins must move with the workflow version a repo opted into |
  `ref: main` checkout (`.recetox-actions`) | `tools/*.py` and `versions/python-versions.json` | the supported-Python list has to track reality monthly without cutting a tag; the tools that read it must match it |
  the calling repo | `pyproject.toml`, `uv.lock`, `.readthedocs.yaml` | the repo owns its own dependency and docs truth |

  Consequence, and it is a real constraint on this repo: **`tools/*.py` must stay
  backwards compatible with every released tag.** A tool change that changes what
  a *passing* repo looks like needs a major tag plus caller migration PRs, not a
  merge to main.
- Release flow: PR → `self-test.yml` green → merge → tag `vX.Y.Z` + `git tag -f
  vX` (only for compatible changes) → batch-PRs bump callers on a schedule.
- `matrix-refresh.yml` PRs the supported-Python list monthly; merging changes
  the org default matrix everywhere `python_versions: auto` is used.

## Updating pins (`versions/tool-versions.txt`)

Open a PR touching only that file; `self-test.yml` plus a sandbox run must be
green. This is the *only* way workflow tooling should change. Package deps are
**not** pinned here - each repo owns its `uv.lock`, refreshed by Dependabot
(`uv lock` commits) or `uv lock --upgrade`.

## Required org configuration (owner)

Nothing in here is a GitHub Actions secret *requirement* - the workflows run with
an empty secret store. Full list of optional secrets, the values that must **not**
exist, scopes, rotation notes and the live baseline of what the org holds today:
**[docs/SECRETS.md](docs/SECRETS.md)**.

| Item | Where |
|---|---|
| Code scanning (CodeQL) default setup | org Settings → Code security |
| **Read the Docs project per Python repo** | readthedocs.org → Add Project → from Git; `.readthedocs.yaml` does the rest. For the two mkdocs repos this *replaces* GitHub Pages: import + verify on RTD first, then retire Pages (see `docs/MIGRATING.md`) |
| `CODECOV_TOKEN` (no token → coverage is measured but not uploaded, with a warning; Codecov rejects tokenless uploads for public repos too) | org secret |
| `PROJECT_AUTOMATION_TOKEN` | org secret (housekeeping). The board itself is hardcoded as `PROJECT_ID` in `housekeeping.yml` — no org variable, no per-run lookup |
| `RHUB_TOKEN` | **repo** secret, only on repos calling `r-rhub.yml` (mzmlr) |
| PyPI trusted publisher per project | PyPI project settings (D3) - no token in GitHub |
