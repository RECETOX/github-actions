# Development (R)

Local development setup for RECETOX R packages. How CI is organised and
why: see [CONTRIBUTING.md](CONTRIBUTING.md).

## Requirements

- R >= 4.3
- Packages: devtools, testthat, roxygen2, lintr, pkgdown

```r
install.packages(c("devtools", "testthat", "roxygen2", "lintr", "pkgdown"))
```

## Day to day

```r
devtools::load_all()    # load the package sources without installing
testthat::test_local()  # run the test suite against the loaded sources
devtools::document()    # refresh NAMESPACE and man/ after editing roxygen
```

Never edit `NAMESPACE` or `man/` by hand; regenerate with
`devtools::document()`.

## Before pushing

```r
devtools::check()       # mirrors the shared r-package.yml workflow (R CMD check)
lintr::lint_package()   # mirrors the shared r-lint.yml workflow
pkgdown::build_site()   # preview the reference site (docs/)
covr::codecov()         # coverage; r-package.yml always runs it, CI uploads with the token
```

Fix notes, warnings and errors before opening a pull request; CI will be
red otherwise.

## Tests that cannot run on CI must self-skip

CI runs R CMD check on ubuntu, windows and macOS. Never delete a failing-on-
CI test; let it skip itself with a stated reason:

```r
test_that("needs the lab network share", {
  skip_if(Sys.getenv("CI") != "", "not available on hosted CI runners")
  ...
})
```

`testthat::skip_on_ci()` is the shorthand. Suites meant only for special
environments (nightly, long-running, self-hosted) belong in repo-owned
workflow files, not in the shared reusable workflows.

## Versioning

Development versions follow the `0.0.9000` convention in DESCRIPTION;
releases are cut by maintainers (see [CONTRIBUTING.md](CONTRIBUTING.md)).
