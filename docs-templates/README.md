# docs-templates

Canonical, shared document templates for RECETOX repositories. Everything
here is the single source of truth: the org's template repositories and the
existing repositories copy from this folder and keep their copies in sync.

## Contents

| File | Audience | Purpose |
| --- | --- | --- |
| README-python.md | repo authors | README skeleton for Python packages (fill-in `{{PLACEHOLDER}}` tokens) |
| README-r.md | repo authors | README skeleton for R packages |
| CONTRIBUTING.md | contributors | org-wide contribution flow (fork + PR, branches, CI, releases) |
| DEVELOPMENT-python.md | developers | local Python setup with uv only (uv, pytest, ruff, mypy, pre-commit, versioning + releases) |
| DEVELOPMENT-r.md | developers | local R setup (devtools, testthat, lintr, pkgdown) |
| SECURITY.md | users / reporters | vulnerability reporting to admin@recetox.org |
| PULL_REQUEST_TEMPLATE.md | contributors | PR checklist |
| ISSUE_TEMPLATE/ | contributors | bug report and feature request templates |
| CITATION.cff.template | repo authors | minimal CFF 1.2 citation skeleton |
| CODEOWNERS.example | maintainers | CODEOWNERS starting point |

## Naming convention

- Shared, language-neutral documents use their final file name
  (`CONTRIBUTING.md`, `SECURITY.md`, `PULL_REQUEST_TEMPLATE.md`, ...).
- Language-specific documents carry a `-python` or `-r` suffix here and land
  as the plain name in repositories (`DEVELOPMENT-python.md` becomes
  `DEVELOPMENT.md`, `README-python.md` becomes `README.md`).
- Fill-in skeletons either end in `.template` / `.example` or use
  `{{PLACEHOLDER}}` tokens inside the markdown.

## How repositories sync from here

Template repositories (`RECETOX/python-package-template`,
`RECETOX/r-package-template`) bundle these documents already renamed to
their final file names; new repositories are created from the templates.
Existing repositories sync manually:

1. Copy the file from this folder, into `.github/` where GitHub expects it
   (`PULL_REQUEST_TEMPLATE.md`, `ISSUE_TEMPLATE/`, `CODEOWNERS`).
2. Keep the first line of every copied file as the sync marker, stating the
   version you synced from:
   `<!-- synced from RECETOX/github-actions/docs-templates v1 - keep changes upstream -->`
   The version refers to the `docs-templates-v1` style git tag of this
   repository.
3. Put repository-specific additions between `<!-- custom:start -->` and
   `<!-- custom:end -->` so the next sync can re-apply them cleanly.

Fixes to shared wording go here first; repositories pick them up on the
next sync. Do not fix them only in one repository.
