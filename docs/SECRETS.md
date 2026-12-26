# Secrets and variables the program needs

Short version: **nothing is required.** Every reusable workflow in this repo runs
green with an empty secret store. That is deliberate - the design removed the
secrets that normally exist in a CI setup:

| Instead of a secret | This design uses |
|---|---|
`PYPI_API_TOKEN` / `TWINE_PASSWORD` | OIDC **trusted publishing** (`uv publish --trusted-publishing always`), configured on the PyPI side, no value stored in GitHub (`python-publish.yml`) |
a docs deploy token / `GH_PAGES_TOKEN` | Read the Docs pulls from GitHub and is configured by `.readthedocs.yaml` in the repo; `docs.yml` builds and never deploys (policy D2') |
per-repo Codecov tokens | one org-level `CODECOV_TOKEN`; Codecov rejects tokenless uploads for public and private repos alike, so without it the coverage job measures coverage and skips the upload with a warning |
`SONAR_TOKEN` | dropped with decision D1 (CodeQL + ruff/mypy) |
conda/Bioconda upload tokens | `conda-smoke.yml` only *installs* published artifacts; recipes are PR'd to bioconda by hand |

What follows is therefore the full list of things you *may* set, what breaks
without them, and what must **not** be created.

## 1. Set these (all at org level; none of them is required for CI to turn green)

The design goal is that a repo migrating here passes without any secret. What a
missing secret costs is a *feature* - coverage uploads, project automation - and
each skip is announced in the run, never silent.

GitHub → org **Settings** → **Secrets and variables** → **Actions** →
*New organization secret* / *New organization variable*.

| Name | Kind | Needed for | If absent |
|---|---|---|---|
| `CODECOV_TOKEN` | secret | **any** coverage upload - Codecov retired tokenless uploads, so this is required for public repos too: `python-package.yml`, `r-package.yml`, and the sandboxes `qa-py-sandbox`, `qa-py-sandbox-b`, `qa-r-sandbox` | CI stays **green** and uploads nothing: the R job prints a warning plus a job-summary note, the Python job skips the upload step. Never read "coverage uploaded" off a green run - check the repository's Codecov page once, then trust it |
| `PROJECT_AUTOMATION_TOKEN` | secret | `housekeeping.yml`'s project-board job (adds issues/PRs to an org Project v2) | the job prints a notice and passes. No existing RECETOX repo does this today (code search for `projectV2`/`addProjectV2ItemById` across the org returns only this repo), so this is new behaviour, not a consolidation - which is also why there is no board to inherit as a default |
| `RHUB_TOKEN` | secret | `r-rhub.yml` only (mzmlr today) - the R-hub API | the R-hub job fails. Set it per repo, not org-wide: only the repos that call `r-rhub.yml` need it |
| `PROJECT_ID` (not a secret) | constant in `housekeeping.yml` | which Project v2 the automation writes to. Hardcoded rather than resolved per issue/PR. Find the number in the board's URL (`github.com/orgs/RECETOX/projects/<number>`), then read its node id: `gh api graphql -f query='{organization(login:"RECETOX"){projectsV2(first:20){nodes{number title id}}}}'`. Note there is more than one board in the org (numbers 7-19 as of 2026-12), so this is a decision, not a lookup | **Filled 2026-12-26: board 15 "SpecDat RI" (`PVT_kwDOBB10BM4AOEvx`)**, chosen from the ten live boards by the org. `self-test.yml` accepts `UNSET` or a real `PVT_...` id, so setting it to something else is allowed and stays checked; leaving the literal `UNSET` in place keeps the job warning and skipping |

Base64/JSON values are not involved anywhere; these are plain strings.

### Scopes and how to create each one

**`CODECOV_TOKEN`** - codecov.io → GitHub App login → the repository (or "All
repositories") → copy the Upload Token. It is an *upload* token: it cannot read
source, so leaking it is a spam risk, not a compromise. Repository access: all
repositories (public ones ignore it).

**`PROJECT_AUTOMATION_TOKEN`** - a fine-grained personal access token owned by a
bot/service account, with:
- organization permission **Projects: Read and write**
- repository access *only the repos that call `housekeeping.yml`*, with
  **Issues: Read** and **Metadata: Read** (it resolves the issue/PR node by URL)

Verify before you rely on it - this is exactly the query the workflow runs, so
success here means the job will work:

```bash
export GH_TOKEN=<the new token>
gh api graphql -f query='query{organization(login:"RECETOX"){projectV2(number:1){id}}}'
```

Set an expiry and calendar it: an expired token here fails *silently* too (the
step is skipped when the token resolves to empty, and a revoked token only shows
up as a job failure nobody watches).

**`RHUB_TOKEN`** - register at the R-hub platform, create a token, store it as a
**repository** secret on the repos that call `r-rhub.yml` (`gh secret set
RHUB_TOKEN --repo RECETOX/mzmlr`). Keep it out of the org store: a token that
grants job submission on your R-hub account has no reason to reach every repo.

### Where NOT to put them

Set these once at org level. A repository-level secret with the same name
**shadows** the org one for that repo, silently and permanently - that is how
"works everywhere except mzmlr" bugs are born. If a repo genuinely needs a
different value (only `RHUB_TOKEN` is a legitimate case), say why in a comment in
that repo's caller file.

## 2. Do not create these

If any of these exist in the org, something drifted away from the decisions and
the right fix is the workflow, not the secret:

| Would-be secret | Why it must not exist |
|---|---|
`PYPI_API_TOKEN`, `TWINE_PASSWORD`, `TEST_PYPI_API_TOKEN` | D3: OIDC trusted publishing. A long-lived PyPI token in CI is the single highest-value secret an org can leak |
`GH_PAGES_TOKEN`, `DOCS_PUBLISH_TOKEN`, `READTHEDOCSTOKEN` | D2': no Python repo deploys docs. The only Pages deploy left is R pkgdown, which uses the built-in `GITHUB_TOKEN` (`r-pkgdown.yml`) |
`SONAR_TOKEN` | D1 dropped SonarCloud |
`CONDA_UPLOAD_TOKEN` / `ANACONDA_API_TOKEN` | the org publishes to bioconda by PR, not from CI |
per-repo duplicates of `CODECOV_TOKEN` | shadows the org value |

## 3. Not secrets, but owned by the same person

These are the things people look for in the secret store and then cannot find.
None of them is a secret; all of them are required for the program to be real.

| What | Where | Needed by |
|---|---|---|
**PyPI trusted publisher** (owner: `RECETOX`, repository: `<repo>`, workflow: `ci.yml`, environment: `pypi`) | pypi.org → your project → Publishing | every `python-publish.yml` caller - without it the publish job builds and then fails at upload |
**TestPyPI trusted publisher** | test.pypi.org, same form | the `test_pypi: true` dry-run path |
**Read the Docs project** per Python repo (import from Git) | readthedocs.org | hosting for all Python docs; `.readthedocs.yaml` is the whole config. 8 to import/confirm + 2 new (epyraw, wtv) |
**Codecov repo activation** | codecov.io → Add repository | coverage reports existing at all |
**Code scanning default setup** | org Settings → Code security | CodeQL without any per-repo workflow or secret |
**Branch protection** + required check names | org ruleset or per repo | the gates actually gating. **Generate the names, do not type them**: `python tools/required_checks.py RECETOX/<repo> main` prints exactly what the branch produces. A job inside a reusable workflow is reported as `<caller job id> / <job name>`, so the real names are `ci / Policy (uv-only + declared range)`, `ci / Test 3.12 / ubuntu-latest`, `docs / Docs build (RTD parity)`, `lint / lint (lintr)` - **not** the bare names from the reusable's YAML. A ruleset accepts a name that never appears, and then protects nothing while looking configured. Re-run the tool after any job rename or matrix change; the set moves with them and nothing warns you |
**`v1` tag** on `github-actions` | git | every caller - `uses:` refs are `@v1`, never `@main`. The two *runtime checkouts* the workflows do (`.recetox-actions` for `tools/*.py`, `.recetox-gh-actions` for the R helper scripts) are on `main` by design; README "Pinning: what `@v1` actually pins" says what each ref pins and the compatibility rule that follows |

## 4. Two behaviours worth knowing before you debug

**Fork pull requests see no secrets at all.** GitHub does not expose
organization or repository secrets to `pull_request` events from forks. For this
org that is harmless by construction: without a token the coverage jobs skip the
upload with a warning (they would do that anyway on a fork), docs need nothing,
and publishing only runs on `release`. If a future workflow needs a secret during
a fork PR, it needs redesigning, not a permission change.

**`workflow_call` does not inherit secrets.** A caller must name them:

```yaml
  ci:
    uses: RECETOX/github-actions/.github/workflows/python-package.yml@v1
    secrets:
      codecov_token: ${{ secrets.CODECOV_TOKEN }}   # omit -> empty -> upload skipped with a warning
```

Both templates and all three sandboxes already pass it this way. `secrets:
inherit` also works but hides which names cross the boundary; prefer the explicit
form so `rg secrets` stays a complete answer.

## 5. Audit what is actually set

```bash
gh api -X GET orgs/RECETOX/actions/secrets --jq '.secrets[].name'
gh api -X GET orgs/RECETOX/actions/variables --jq '.variables[].name'
```

Both need the `admin:org` OAuth scope (a non-admin gets a clean 403, not an empty
list - do not read 403 as "none set"):

```bash
gh auth refresh -h github.com -s admin:org
```

Per-repo shadows (only repos you can administer answer):

```bash
gh repo list RECETOX --limit 200 --json name,isFork \
    --jq '.[] | select(.isFork==false) | .name' | while read -r r; do
  s=$(gh api -X GET "repos/RECETOX/$r/actions/secrets" --jq '.secrets[].name' 2>/dev/null | tr '\n' ' ')
  [ -n "$s" ] && printf '%-26s %s\n' "$r" "$s"
done
```

Whether the workflows even *read* what you set is enforced in CI, not by hand:
`tools/check_secret_decls.py` (run by `self-test.yml`) fails when a workflow uses
`secrets.foo` without declaring `foo` under its own `on.workflow_call.secrets`.
Undeclared names expand to the empty string, and these workflows read empty as
"skip" - so without that check a renamed secret would quietly delete capability
while every run stayed green.

## 6. Live baseline (swept 2026-12-17, 51 non-fork repos, 3 read errors)

What the org actually has today, and what the migration does with it. Repo
secrets are invisible unless you administer the repo, so this list is only
complete for those.

| Repo | Secret | Disposition |
|---|---|---|
**aoptk**, **rcx-tk** | `SONAR_TOKEN` | **delete** in the migration PR that removes `sonarcloud.yml` (batch P-A/P-C, decision D1). A dead credential that still authenticates is an open door nobody walks through |
**fs-irods** | `PYPI_TOKEN` | **delete after** the PyPI trusted publisher is configured (batch P-A). Order matters: configure the publisher, release once through it, then revoke - never the reverse |
aoptk | `CERIT_API_KEY`, `NCBI_API_KEY` | keep - used by the repo's own extra runners (model catalog refresh), which the migration preserves |
specdatri_reporting | `PEPY_X_API_KEY`, `RECEBOT_REPORTING_TOKEN` | keep - download stats and the reporting bot; out of CI scope |
galaxytools | `OPENAI_API_KEY`, `OPENAI_ENDPOINT_URL`, `PAT`, `TS_API_KEY`, `TTS_API_KEY`, `GXY_TOOL_BOT_API_KEY` | out of scope v1 (D5). Flag `PAT`: a generically-named personal access token in a bot repo is the one here most likely to outlive its owner - check its expiry and scope |
workflow-testing | `GALAXY_URL`, `GALAXY_USER_KEY` | keep - keys for a throwaway test instance |
ei_spectra_predictions | `PAT` | review (same naming concern as above) |
data-analysis-tasks | `PROJECT_TOKEN_PRIVATE` | review - unclear owner |
all others | none visible | the org is not secret-heavy; adding `CODECOV_TOKEN` at org level is the only new value this program introduces - and without it no coverage report is ever uploaded, so it is optional only in the sense that CI still passes |

Nothing here blocks the program. Two rows (`SONAR_TOKEN` ×2, `PYPI_TOKEN`) are
cleanup items that belong in the same PR as the workflow they replace, so the
deletion is reviewable against the diff that made the secret dead.

## 7. Per-repo check during migration

Add to the §0 pre-flight in `MIGRATING.md` for each repo:

```bash
gh api -X GET repos/RECETOX/<repo>/actions/secrets --jq '.secrets[].name'
```

If the answer includes `SONAR_TOKEN`, `PYPI_TOKEN`, `TWINE_PASSWORD` or anything
Pages/docs related, the migration PR must retire it in the same change - a secret
left behind after its workflow is deleted is invisible decay.
