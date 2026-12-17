<!--
Canonical RECETOX README template for R packages. Copy to README.md, replace
every {{PLACEHOLDER}} ({{PACKAGE_NAME}}, {{REPO}}, {{SUMMARY}}) or run the
template repository's configure.py, and keep the section order below - it is
the org standard. Remove badges that do not apply (e.g. bioconda).
-->

# {{PACKAGE_NAME}}

{{SUMMARY}}

[![R-CMD-check](https://github.com/RECETOX/{{REPO}}/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/RECETOX/{{REPO}}/actions/workflows/ci.yml)
[![CRAN status](https://www.r-pkg.org/badges/version/{{PACKAGE_NAME}})](https://CRAN.R-project.org/package={{PACKAGE_NAME}})
[![bioconda](https://img.shields.io/conda/vn/bioconda/{{PACKAGE_NAME}})](https://anaconda.org/bioconda/{{PACKAGE_NAME}})
[![Docs](https://img.shields.io/badge/docs-pkgdown-blue)](https://RECETOX.github.io/{{REPO}}/)
[![codecov](https://codecov.io/gh/RECETOX/{{REPO}}/graph/badge.svg?branch=main)](https://codecov.io/gh/RECETOX/{{REPO}})
[![CodeQL](https://github.com/RECETOX/{{REPO}}/actions/workflows/codeql.yml/badge.svg)](https://github.com/RECETOX/{{REPO}}/security/code-scanning)

## Installation

```r
# Stable release (once on CRAN)
install.packages("{{PACKAGE_NAME}}")

# Development version
pak::pak("RECETOX/{{REPO}}")
```

If {{PACKAGE_NAME}} is distributed via conda (pick the channel that
provides it):

```sh
conda install -c conda-forge r-{{PACKAGE_NAME}}   # or: -c bioconda
```

## Quickstart

```r
library({{PACKAGE_NAME}})
hello("RECETOX")
```

## Documentation

The function reference and vignettes live at
[https://RECETOX.github.io/{{REPO}}/](https://RECETOX.github.io/{{REPO}}/).

## Development

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
contribution flow and [DEVELOPMENT.md](DEVELOPMENT.md) for the local setup.

## Citation

If you use {{PACKAGE_NAME}} in your research, please cite it as described in
[CITATION.cff](CITATION.cff).

## License

This project is licensed under the MIT License - see [LICENSE](LICENSE).
