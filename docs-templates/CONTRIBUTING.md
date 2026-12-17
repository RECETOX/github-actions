# Contributing

Thanks for helping. This document describes the org-wide flow used by
RECETOX Python and R repositories.

## Getting set up

1. Fork the repository and clone your fork.
2. Create a branch off `main`. See [Branch naming](#branch-naming).
3. Install the development environment for your language
   ([Python](DEVELOPMENT.md) or [R](DEVELOPMENT.md)).
4. Install pre-commit hooks where the repository provides them:
   `pre-commit install`.

## Making a change

- Keep changes focused. One pull request should do one thing.
- Add or update tests for behaviour you change.
- Update documentation that lives with the code (docstrings, README,
  reference pages, vignettes) so it matches the change.
- Update `CITATION.cff` when authorship or citation guidance changes.

## Branch naming

Use a short, lower-case, hyphen-separated prefix:

- `feat/` new features
- `fix/` bug fixes
- `docs/` documentation only
- `refactor/` no behaviour change
- `chore/` tooling, CI, dependency bumps
- `release/` release preparation

Optionally append the issue number, e.g. `fix/123-empty-locale`.

## Commit and pull request expectations

- Write imperative, concise commit messages ("Add CSV writer", not
  "added stuff").
- Pull requests are squash-merged to `main`; the PR title becomes the
  commit message, so phrase it like a commit.
- Fill in the pull request template, including the test and documentation
  checkboxes.

## How CI works here

All CI logic lives in the shared workflows in
[`RECETOX/github-actions`](https://github.com/RECETOX/github-actions). A
repository only declares a thin caller workflow that passes inputs to a
reusable workflow (for example
`RECETOX/github-actions/.github/workflows/python-package.yml@v1`).

- Defaults are the maximum: tests run across all officially supported
  Python versions and on ubuntu, windows and macOS. Do not shrink the
  default matrix.
- If a combination genuinely cannot run, declare an `exclude` in the caller
  and explain why in a comment.
- Python dependency management is **uv only**: `pyproject.toml` + a committed
  `uv.lock`, `uv sync --locked` in CI. Poetry, pipenv, `setup.py`,
  hand-written `requirements.txt` and conda dev environments fail the `policy`
  job. (Conda remains only as a *published channel*, checked by a separate
  smoke job.)
- Coverage is uploaded to Codecov for both Python and R. There is no
  SonarCloud.
- PyPI publishing uses OIDC trusted publishing; R packages are built and
  documented with pkgdown.

If you need CI behaviour that the shared workflow does not expose, open an
issue or PR against `RECETOX/github-actions` rather than copying workflow
logic into the repository.

## Tests that cannot run on CI

Tests that cannot run on hosted runners (long runs, paid services, real
network) must **self-skip**, so the default matrix stays green:

- Python: guard with `pytest.mark.skipif(os.getenv("CI"), ...)` or a
  registered marker such as `requires_external_service`.
- R: guard with `testthat::skip_on_ci()` or `skip_if(Sys.getenv("CI") != "")`.

Suites that are meant to run only in a special environment (nightly,
self-hosted) belong in a repo-owned workflow file, not in the shared
reusable workflow. Never delete or comment out a test to make CI pass.

## Reporting bugs and requesting features

Open an issue using the repository templates. Include the version, platform
and a minimal reproducer. For security issues, see [SECURITY.md](SECURITY.md)
instead of opening a public issue.

## Release process

Releases are cut by maintainers. See the org release runbook and
[DEVELOPMENT.md](DEVELOPMENT.md); Python tags are published to PyPI via
trusted publishing, and R versions follow the `0.0.9000` development-version
convention.
