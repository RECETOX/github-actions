<!--
Canonical RECETOX README template for Python packages. Copy to README.md,
replace every {{PLACEHOLDER}} ({{PACKAGE_NAME}}, {{REPO}}, {{SUMMARY}},
{{DOCS_URL}}, {{DOCS_SLUG}} - the last is the Read the Docs slug: the repository
name lowercased with underscores written as dashes) or run the template
repository's configure.py, and keep the section order below - it is the org
standard.
-->

# {{PACKAGE_NAME}}

{{SUMMARY}}

[![CI](https://github.com/RECETOX/{{REPO}}/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/RECETOX/{{REPO}}/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/{{PACKAGE_NAME}})](https://pypi.org/project/{{PACKAGE_NAME}}/)
[![Docs](https://readthedocs.org/projects/{{DOCS_SLUG}}/badge/?version=latest)]({{DOCS_URL}})
[![codecov](https://codecov.io/gh/RECETOX/{{REPO}}/graph/badge.svg?branch=main)](https://codecov.io/gh/RECETOX/{{REPO}})
[![CodeQL](https://github.com/RECETOX/{{REPO}}/actions/workflows/codeql.yml/badge.svg)](https://github.com/RECETOX/{{REPO}}/security/code-scanning)

## Installation

```bash
uv add {{PACKAGE_NAME}}    # recommended
pip install {{PACKAGE_NAME}}
```

## Quickstart

```python
from {{PACKAGE_NAME}} import hello

hello("RECETOX")
```

## Documentation

The documentation is built and hosted by **Read the Docs** at
[{{DOCS_URL}}]({{DOCS_URL}}) from `.readthedocs.yaml`. Nothing publishes it from
CI: the `docs` job only proves the RTD build works, so a broken page fails a
pull request instead of the site. Preview locally with `uv sync --extra docs`
and `uv run mkdocs serve` (or the Sphinx equivalent).

## Development

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
contribution flow and [DEVELOPMENT.md](DEVELOPMENT.md) for the local setup.

## Citation

If you use {{PACKAGE_NAME}} in your research, please cite it as described in
[CITATION.cff](CITATION.cff).

## License

This project is licensed under the MIT License - see [LICENSE](LICENSE).
