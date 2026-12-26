# RECETOX/github-actions

Reusable CI for every RECETOX package repo. Test / lint / typecheck / coverage / docs /
publish **logic** and **tooling pins** live here; package repos only *declare*.

**Status** - `v1` is released (the tag aliases the current patch release; never consume
`@main`) and no package repo is migrated yet. Seven of the ten workflows run on every
push of the two templates and three sandboxes; `codeql.yml`, `housekeeping.yml` and
`r-rhub.yml` are pure libraries, checked only by `self-test.yml`. Runbook and batch
plan: [docs/MIGRATING.md](docs/MIGRATING.md).

## Rules the shared CI enforces

- **uv is the only Python tool** (D7): deps, envs, lockfiles, builds, publishes,
  version bumps. Anything else fails the `policy` job, and `tools/check_uv_only.py`
  names every rejected pattern with its replacement. conda stays only as a *published
  channel*, validated by `conda-smoke.yml`.
- **The default matrix is the policy**: every supported CPython
  (`versions/python-versions.json`, monthly PR) x ubuntu + windows + macOS-latest.
  Skipping a cell takes an `exclude:` with an issue link; `check_declared_range.py`
  keeps the matrix inside `[project] requires-python`.
- **Tests must be CI-safe**: the shared workflow runs plain `pytest` / `R CMD check`.
  Everything else self-skips by marker and gets a repo-owned workflow, listed by
  `tools/validate_migration.py` so it cannot rot unnoticed.
- **CodeQL + ruff + mypy, no SonarCloud** (D1). Coverage is Codecov for Python *and*
  R; with no `CODECOV_TOKEN` the job measures coverage, warns and skips the upload.
- **Read the Docs hosts all Python docs** (D2'): `.readthedocs.yaml` is the entire
  publishing configuration - no token, webhook or deploy job anywhere. `docs.yml`
  rebuilds it exactly as RTD will and fails the PR otherwise; R keeps pkgdown on Pages.
- **PyPI via OIDC trusted publishing** (D3): no API token in GitHub.

## The commands (D7, in practice)

| Task | Command (package root) |
|---|---|
| new package | `RECETOX/python-package-template`, then `python configure.py` |
| add / remove a dependency | `uv add pkg` / `uv remove pkg` (extras: `uv add --optional test pytest`) |
| lock, create the env | `uv lock` (commit `uv.lock`; CI runs `uv sync --locked`), `uv sync --extra test` |
| run inside it | `uv run pytest` / `uv run ruff check .` / `uv run mypy` |
| upgrade | `uv lock --upgrade-package pkg`, then re-run tests |
| release | `uv version --bump patch`, commit, `git tag -a vX.Y.Z && git push --follow-tags`, `gh release create` |

Build and publish are CI's job, in that order: `uv build` -> `uvx twine check dist/*`
-> `uv publish --trusted-publishing always`.

## Workflows to call

All inputs are optional; each row lists every input that workflow declares, so a caller
never has to open the YAML to know what exists. The Inputs column is checked against the
workflow files by a self-test step, because an input that is documented but not declared
fails the whole call with "Unexpected input(s)".

No package in scope for this program sits in a subdirectory — `DESCRIPTION` is at the root
of each R package the audit covers, `pyproject.toml` at the root of the Python ones — so no
workflow takes a package-directory input. That is measured, not remembered: `package_roots`
in `tools/audit.py` reports it per repository, and a scan of all 73 org repositories on
2026-12-26 found six whose manifest is not at the root: `galaxy` (a JS monorepo, out of scope
by D5), `python-template` (a cookiecutter, so its path is a literal
`{{cookiecutter.directory_name}}`), and four stragglers last touched in 2020-2022 — `apLCMS`
and `xMSannotator` (both archived), `xMSanalyzer` (2020, fork, 4 open issues) and
`MFAssignR_recetox` (2022, 7 open issues, superseded by `MFAssignR`, which is root-level and
still maintained). Every repository this program migrates is root-level. The two unarchived
stragglers are a question for the owner rather than for CI: either they are legacy and should
say so, or `MFAssignR_recetox`'s layout has to be reconciled with `MFAssignR` before anyone
migrates it. Adding the package-directory input back would be a decision, not a knob to
discover.

| Workflow | For | Inputs |
|---|---|---|
| `python-package.yml` | the whole Python test suite | `python_versions` `os` `exclude` `extras` `run_lint` `run_typecheck` `coverage` |
| `python-publish.yml` | release -> PyPI; caller grants `id-token: write` | `test_pypi` `python_version` |
| `docs.yml` | prove the RTD build works | `fail_on_warning` `rtd_config` |
| `conda-smoke.yml` | a published conda artifact installs and imports | `package` `module` `channel` `python_version` `smoke_cmd` |
| `codeql.yml` | security scan - prefer org *default setup* over calling this | `language` `build_mode` |
| `housekeeping.yml` | CITATION.cff, link check, board automation | `cff` `link_check` |
| `r-package.yml` | `R CMD check` + coverage | `os` `r_versions` `check_flags` `extra_repos` |
| `r-lint.yml` | lintr | `fail_on_lint` |
| `r-pkgdown.yml` | pkgdown site -> Pages | `deploy` `deploy_branch` `destination_dir` |
| `r-rhub.yml` | external-platform check; needs the **repo** secret `RHUB_TOKEN` | `config` |

Two non-library workflows belong to this repo itself: `self-test.yml` (the merge gate)
and `matrix-refresh.yml` (monthly supported-Python PR).

A caller is a declaration file, nothing else. These two jobs are every Python repo's CI,
taken from `python-package-template`:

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
      # exclude: '["3.11+windows-latest"]'   # needs an issue link
    secrets:
      codecov_token: ${{ secrets.CODECOV_TOKEN }}
  docs:
    needs: ci
    uses: RECETOX/github-actions/.github/workflows/docs.yml@v1
```

Release publishing adds a job calling `python-publish.yml@v1` with job-level
`permissions: { contents: read, id-token: write }`. Copy that block from the template:
job-level permissions *replace* the workflow-level ones, and omitting `contents: read`
makes GitHub reject the whole file before any job runs.

Composite actions, used by the workflows above: `setup-uv` (pinned uv + cache, no
project needed), `setup-python-env` (policy guard -> CPython -> `uv sync --locked`),
`setup-r-env` (pandoc + R + dependencies).

## Pinning: what `@v1` actually pins

Reusable workflows reach back into this repo while they run, from three deliberately
different places:

| Fetched from | What | Why |
|---|---|---|
| the caller's tag (`github.action_ref`) | `versions/tool-versions.txt` via `setup-uv` | tool pins must move with the version a repo opted into |
| `ref: main` checkout | `tools/*.py`, `versions/python-versions.json` | the supported-Python list tracks reality monthly, without a tag |
| the calling repo | `pyproject.toml`, `uv.lock`, `.readthedocs.yaml` | the repo owns its own dependency and docs truth |

So **`tools/*.py` must stay backwards compatible with every released tag** - a change to
what a *passing* repo looks like needs a major tag plus migration PRs, not a merge to
main. Release flow: PR -> `self-test.yml` green -> merge -> tag `vX.Y.Z` and move `vX`
(compatible changes only) -> batch PRs bump callers.

Two rules keep that promise. `self-test.yml` parses every workflow with actionlint and a
pinned shellcheck, insists that a fixture which *should* fail actually fails, checks the
R workflows in a second job, and asserts org constants are filled or explicitly `UNSET`.
And tooling changes arrive only as a PR touching `versions/tool-versions.txt`: *injected*
pins (`uv run --with`, `uvx`) then move the whole org at once, while docs *reference*
pins only warn on drift because RTD installs them from the repo's own `[docs]` extra.
Package runtime deps are never pinned here - each repo owns its `uv.lock`.

## Owner setup (one-time)

Nothing is strictly required: the workflows run against an empty secret store and
degrade with a warning. Org secrets are uppercase and arrive at a reusable workflow
under its lowercase `workflow_call` name, as in the example above. Names, scopes,
rotation and today's live baseline: **[docs/SECRETS.md](docs/SECRETS.md)**.

| Item | Where |
|---|---|
| Code scanning (CodeQL) default setup | org Settings -> Code security |
| Read the Docs project per Python repo | readthedocs.org -> Add Project from Git; `.readthedocs.yaml` does the rest. For the two mkdocs repos this *replaces* Pages - verify on RTD first, then retire Pages |
| `CODECOV_TOKEN` | org secret; without it coverage is measured but not uploaded |
| `PROJECT_AUTOMATION_TOKEN` | org secret for `housekeeping.yml`; its target board is a constant - `PROJECT_ID`, board 15 "SpecDat RI" |
| `RHUB_TOKEN` | **repo** secret, only on repos calling `r-rhub.yml` |
| PyPI / TestPyPI trusted publisher per project | PyPI project settings (D3) |
