# Migration runbook (one repo at a time)

Executed by migration agents, signed off by a validator agent / human. The
pilots (freqsap, recetox-aplcms) produce the first filled examples; later
batches follow them verbatim.

## 0. Pre-flight

```bash
python tools/validate_migration.py RECETOX/<repo>            # baseline snapshot
python tools/check_uv_only.py <local-checkout> --json        # uv-only gap list (D7)
gh run list -R RECETOX/<repo> --limit 3                       # CI must be green NOW
gh api -X GET repos/RECETOX/<repo>/actions/secrets --jq '.secrets[].name'
```

The last line is not diagnostics: if it lists `SONAR_TOKEN`, `PYPI_TOKEN`,
`TWINE_PASSWORD` or anything docs/Pages related, retiring that credential belongs
**in this migration PR** (see `SECRETS.md` §7, same folder, for the order of operations -
publisher first, revoke second). A secret left behind after its workflow is
deleted is invisible decay.
Check the repo is not mid-release; record the last release tag.

## 1. Convert to uv (Python repos, D7)
<a id="convert-to-uv"></a>

One PR per repo; this is the step that changes files outside `.github/`.
After it, `python tools/check_uv_only.py .` must pass.

| Starting point | Conversion |
|---|---|
| `pyproject.toml` + poetry (`[tool.poetry]`, `poetry.lock`, `poetry-core`) | rewrite metadata as PEP 621 (`[project]` + `[project.optional-dependencies]`), delete `[tool.poetry]` + `poetry.lock`, set `build-system` to `requires = ["uv_build>=0.13,<0.14"]`, `build-backend = "uv_build"` (src layout; keep `setuptools`/`hatchling` only if the build genuinely needs it - still no `setup.py`), then `uv lock` |
| pip / `requirements*.txt` | move every pinned dep into `[project.dependencies]` / extras, delete the file (or keep it as `uv export` output only if a downstream consumer needs it), then `uv lock` |
| `setup.py` / `setup.cfg` metadata | move to `[project]`, delete `setup.py`; `python_requires` → `requires-python` |
| setuptools-scm / `dynamic = ["version"]` | static `version = "X.Y.Z"` (the next tag's number), drop the scm requirement + `[tool.setuptools_scm]`; the tag is checked against it at release time |
| conda `environment.yml` for dev | delete; `uv sync --extra test` replaces it. If the package is *published* on conda, keep the recipe and add a `conda-smoke.yml` caller instead |
| nothing yet (plain scripts repo) | add `[build-system]` + `[project]` + `uv lock`, or agree the repo is not a package and exclude it from this policy in the migration PR |

Then, always:

```bash
uv python pin 3.12          # -> .python-version (dev default; CI matrix still tests all)
uv lock                     # -> commit uv.lock
uv sync --extra test        # must work from a clean checkout
uv run pytest               # suite must pass through uv, not an activated venv
uvx pre-commit autoupdate   # or: pre-commit autoupdate (hook revs stay in .pre-commit-config.yaml)
```

Tooling that CI injects (ruff, mypy) stays **unpinned** in the package - the org
pins it centrally. `pytest`/`pytest-cov` **are** declared by the package
(`uv add --optional test pytest pytest-cov`), and so is the **docs tooling**: RTD
installs the `[docs]` extra and cannot see the org pin file, so name the builder
there (`uv add --optional docs sphinx` or `mkdocs`). See §1b.

## 1b. Move the docs onto Read the Docs (Python repos, D2')
<a id="docs-to-rtd"></a>

Read the Docs is the only Python docs host in this org. It is also the cheapest
migration step - there is no secret to hand over and no deploy job to write -
but it does change the site URL, so do it in the same PR and update the links.

| Starting point | What to do |
|---|---|
| Sphinx + RTD already (aoptk, aoptk_ext, freqsap, fs-irods, MSMetaEnhancer, rcx-tk, RIAssigner, specdatri_reporting) | keep the RTD project **and the file's `version: 2`** - these repos are all v2 already. What changes: the install block becomes exactly one entry `{method: uv, command: sync, extras: [docs]}` (7 of 8 install with pip today, 4 through a requirements file), `fail_on_warning: true` is added (no repo has it), `build.os`/`build.tools.python` are filled in where missing (aoptk_ext has none), docs deps move from `docs/requirements.txt` into `uv add --optional docs ...`, `documentation.yml` is deleted and replaced by the `docs.yml` caller. MSMetaEnhancer already has the uv block - copy it |
| MkDocs on GitHub Pages (epyraw, wtv) | keep MkDocs (RTD builds it natively - do not rewrite the prose); add `.readthedocs.yaml` with the `mkdocs:` key + uv sync, set `site_url:` to the RTD slug, import the RTD project and **verify it before** removing the Pages deploy workflow and the `pages` permissions. Anything linking to `recetox.github.io/<repo>` must be updated in the same PR |
| Docs on both hosts (specdatri_reporting) | RTD is already live; delete the Pages deploy and point everything at RTD. One site, one URL |
| Docs sources but no RTD project (peak_picking, raw2isa, zooma-client, ...) | add `.readthedocs.yaml` + `[docs]` extra and ask the owner to import the project, or record in the PR that this repo stays docs-less for now |
| No docs at all | nothing to do - the policy gate only requires `.readthedocs.yaml` when docs sources exist |

Then:

```bash
uv sync --extra docs
# run exactly what RTD and docs.yml run - a warning here is a red PR there
uv run python -m sphinx -b html -W --keep-going docs docs/_build/html   # or:
uv run mkdocs build --strict
gh api repos/RECETOX/<repo>/pages   # was Pages enabled? plan its retirement in this PR
```

Check the advertised URL matches the RTD slug: underscores become dashes, so a
repo named `aoptk_ext` is served at `aoptk-ext.readthedocs.io`. Fix the README
badge and `[project.urls] Documentation` in the same PR - `tools/check_rtd_config.py`
warns when they disagree, and a badge pointing at a 404 is worse than no badge.

## 2. Migration PR (same PR as §1, scope-locked)

Allowed changes: `.github/workflows/*`, `pyproject.toml`/`uv.lock` per §1,
`requires-python`/`python_requires`/`Depends: R` floor, README
install/development sections, CONTRIBUTING/docs files from templates. Package
source and tests stay untouched (exception: adding skip markers when a test
cannot run on the new matrix - justify in the PR body).

1. Replace bespoke test/lint/publish/docs workflows with ONE `ci.yml` caller
   (see README for the pattern). Declare only genuine `exclude:` entries with
   an issue link as comment. Before pushing, run the two checkers the way CI
   runs them, not the way an editor does:
   `uvx ruff@<pin> format .` - the lint job runs `format --check`, the formatter
   also rewrites fenced Python blocks in Markdown, and `line-length` comes from
   the repo's `[tool.ruff]` (100 in the template), so code hand-wrapped at the
   default 88 is red; and plain `uv run mypy` **with no path** - CI passes none,
   so `[tool.mypy] files` is the scope, while `mypy .` on the command line
   *replaces* `files` and sweeps `docs/conf.py` in with it. Third checker: run the
   pinned actionlint (version and sha256 in `self-test.yml`) over the new `ci.yml` -
   it is the only local tool that parses a workflow the way the runner does. One of its
   rules reads like folklore until it bites: a GitHub expression (dollar sign followed
   by two opening braces) inside a `run:` block is interpolated, **comments in that
   script included**, and type-checked against that job's own context - so a comment
   describing some other job's expression is an error here, not documentation. The
   incident that made every repo's first run fail with zero jobs was one of those.
2. Python: raise floor to `>=3.11` where below; drop EOL versions from any
   literal matrix; align upper caps with what tests actually pass.
3. R: replace r.yml/r-conda/codecov.yml/lintr.yml/pkgdown.yml with callers of
   `r-package.yml` (+`r-lint.yml`, `r-pkgdown.yml`); add `R (>= 4.3)` to
   DESCRIPTION `Depends`; R-hub repos (mzmlr) may keep the bespoke rhub until
   `r-rhub.yml` is proven. R packages keep their own toolchain - D7 is about
   Python; their `environment.yml` dev jobs are replaced by `setup-r-env`
   unless the repo ships a conda recipe (then keep it as an extra job). Do not
   run `check_uv_only.py`, `check_declared_range.py` or `check_rtd_config.py`
   against an R repository: they are the `policy` job of `python-package.yml`
   and nothing else, so on an R package they report "no pyproject.toml", "no
   requires-python", "no .readthedocs.yaml" - correct for Python, meaningless
   for R, and a D7 hit on an R repo's conda file would be a false positive.
   An R repository without a `pyproject.toml` is not a defect.
4. SonarCloud workflows: delete, **delete the `SONAR_TOKEN` secret too**, add
   Codecov badge. (aoptk, rcx-tk - both hold one today)
5. README recommends conda? add a `conda-smoke.yml` caller (aoptk,
   MSMetaEnhancer, RIAssigner, recetox-aplcms, ...). `module:` is the **import**
   name, not the channel name: `package: riassigner` imports as `RIAssigner`,
   and the install assertion passing while the import fails means exactly that
   mismatch, not a broken environment.
6. Housekeeping: replace project_automation/cffconvert/link-check copies with
   one `housekeeping.yml` caller.
7. Docs: do §1b (RTD config, `[docs]` extra, retire Pages, fix the advertised
   URL), then roll in the template README/CONTRIBUTING/DEVELOPMENT structure
   from `docs-templates/`, keeping project-specific content.
   `.github/dependabot.yml`: `package-ecosystem: uv` (it updates
   `pyproject.toml` + `uv.lock` together) - never `pip`/`poetry`.
8. Publishing: switch to `python-publish.yml`; PR body checklist item:
   **"[ ] owner configured PyPI trusted publisher"** (D3), and once one release
   has gone through it, **revoke any `PYPI_TOKEN` the repo still carries**
   (fs-irods does). Replace any
   "bump version in setup.py/\_\_init\_\_.py" release notes with
   `uv version --bump` + tag (see README table).
9. Update badges + branch protection required checks to the new job names
   (`Policy (uv-only + declared range)`, `Test 3.x / os`, ...):
   `gh api -X PUT .../branches/main/protection` (exact commands in pilot runbook).

## 3. Validation (Gate G2 checklist - validator agent)

```bash
python tools/validate_migration.py RECETOX/<repo> --base main --head <migration-branch>
python tools/check_uv_only.py <local-checkout>
RTD_CONFIG=.readthedocs.yaml uv run --no-project --with pyyaml \
  python tools/check_rtd_config.py <local-checkout>
```

- [ ] `check_uv_only.py` exits 0 (no poetry/pipenv/conda-env/setup.py/
      requirements/dynamic-version leftovers, and the D2' docs rules) and
      `uv.lock` is committed
- [ ] `check_rtd_config.py` exits 0: `version: 2`, one builder, uv-sync install
      of the `[docs]` extra, and the builder's config file actually exists
- [ ] every pre-existing check still exists (see "REMOVED" lines in diff)
- [ ] full green run on the PR across the whole matrix (all OS × all py)
- [ ] publish path proven (PyPI: version gate + build + TestPyPI dry-run;
      R: check artifact + pkgdown preview)
- [ ] docs: `docs.yml` job green, the RTD build of the new branch is green, the
      advertised URL answers (`curl -fsI https://<slug>.readthedocs.io/`), and
      any GitHub Pages site was retired **after** RTD was verified, not before
- [ ] policy job passes (uv-only + declared range == matrix)
- [ ] repo-owned extra runners listed by the tool are green and documented in DEVELOPMENT.md
- [ ] PR scope respected (no source/test changes beyond skip markers and §1)

## 4. After merge

- Watch the first scheduled/main run for 48 h.
- Run `python tools/audit.py` for the repo and attach the row to the migration
  tracker (`uv_only: true` and `docs.ok: true` are the convergence markers).
- Remove any leftover secrets (SONAR_TOKEN, PYPI_TOKEN) only after the next
  release cut successfully.

## Rollback

Every migration PR only *adds a caller + deletes copies* - reverting the PR
restores the old workflows from git. Tag the pre-migration commit
`pre-harmonization` on main before merge so restoration is one `git revert`
away even after further changes.

## Known pre-existing defects (audited 2026-12-17)

These are broken **before** any migration PR touches them. Record them in the
tracker when you reach the repo, so nobody blames the new CI for them - and fix
them in the migration PR only if the fix is one line, otherwise open an issue.

| Repo | Defect | What the migration does about it |
|---|---|---|
| epyraw | Pages site returns **404**: `deploy-docs.yml` pushes `gh-pages:/docs` while Pages serves the branch root | D2′ removes the defect by moving to RTD; verify `https://epyraw.readthedocs.io/` before deleting the Pages job |
| aoptk_ext | README badge points at `aoptk_ext.readthedocs.io` (underscores are not legal in a slug) and the RTD project has **never built** | fix the badge to `aoptk-ext.readthedocs.io`, complete the config, trigger a build; `check_rtd_config.py` now warns on the mismatch |
| mzspeclib-r | pkgdown deploy job runs green while Pages is **not enabled** - it publishes nowhere | enable Pages or delete the caller; noted in `r-pkgdown.yml`'s header |
| RIAssigner, MSMetaEnhancer | live RTD sites with **no docs workflow at all** - a broken doc build is invisible | `docs.yml` is a new gate here: expect first-run warnings, fix them in the same PR |
| MFAssignR | `lintr.yml` still runs on the retired `ubuntu-20.04` runner | WP0 quick fix, independent of the rest |
| workflow-testing | pins Python **3.7** (EOL 2023) | WP0 quick fix |
| fs-irods | `documentation.yml` on `actions/checkout@v2` | WP0 quick fix; the workflow itself is replaced in P-A |
