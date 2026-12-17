#!/usr/bin/env python3
"""Validate a repository's Read the Docs config (the org's only Python doc host).

Org rule (policy D2'): every Python repo hosts its documentation on Read the
Docs and nowhere else. RTD builds from `.readthedocs.yaml` in the repo, and
**when that file exists RTD ignores every setting in its web dashboard** - so
the file is the entire configuration, and no GitHub secret, Pages deploy or
dashboard click is part of the publishing path.

CI runs this before building the docs, for two reasons:

1. Fail fast on a config RTD would reject or build differently (a v1 file, a
   second install method, a requirements file - all of which reintroduce a
   hidden source of truth).
2. Read the build parameters *out of the config* (builder, interpreter,
   strictness) so CI mirrors RTD instead of being told them a second time in a
   workflow input.

Writes these GitHub Actions outputs (and prints them for local runs):
`builder` (sphinx|mkdocs), `python`, `config` (the builder's own config file),
`strict` (true|false).

Usage: check_rtd_config.py [repo-root]
Environment: RTD_CONFIG (default `.readthedocs.yaml`), DOCS_EXTRA (default `docs`)
"""
from __future__ import annotations

import os
import pathlib
import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover - CI passes --with pyyaml
    print("::error::check_rtd_config needs PyYAML: uv run --with pyyaml ...", file=sys.stderr)
    raise

# RTD only allows ONE entry under python.install when method: uv is used, and uv
# is the only install method this org uses (D7). Both limits are enforced here so
# the failure shows up on the PR instead of in an RTD build log.
RTD_OS = {"ubuntu-22.04", "ubuntu-24.04", "ubuntu-26.04", "ubuntu-lts-latest"}


def main() -> int:
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    cfg_rel = os.environ.get("RTD_CONFIG", ".readthedocs.yaml")
    docs_extra = os.environ.get("DOCS_EXTRA", "docs")
    cfg = root / cfg_rel
    errs: list[tuple[str, str]] = []
    warns: list[tuple[str, str]] = []
    out: dict[str, str] = {}

    def err(path: str, msg: str) -> None:
        errs.append((path, msg))

    def warn(path: str, msg: str) -> None:
        warns.append((path, msg))

    if not cfg.is_file():
        print(f"::error file={cfg_rel}::no {cfg_rel} - Read the Docs is the only "
              "supported Python doc host and this file is its whole configuration "
              "(copy it from RECETOX/python-package-template)", file=sys.stderr)
        return 1

    try:
        data = yaml.safe_load(cfg.read_text("utf-8")) or {}
    except yaml.YAMLError as exc:
        print(f"::error file={cfg_rel}::unparsable YAML: {exc}", file=sys.stderr)
        return 1
    if not isinstance(data, dict):
        print(f"::error file={cfg_rel}::expected a mapping", file=sys.stderr)
        return 1

    if data.get("version") != 2:
        err(cfg_rel, f"version must be 2 (found {data.get('version')!r}) - with a v1 "
                     "file RTD silently applies its dashboard settings, which is the "
                     "hidden configuration this policy removes")

    builders = [b for b in ("sphinx", "mkdocs") if data.get(b)]
    if len(builders) != 1:
        err(cfg_rel, f"declare exactly one of sphinx: / mkdocs: (found {builders or 'none'}) "
                     "- custom build.commands builds are not supported by the shared CI")
        builder = None
    else:
        builder = builders[0]

    build = data.get("build") or {}
    os_name = build.get("os")
    if os_name not in RTD_OS:
        err(cfg_rel, f"build.os must be one of {sorted(RTD_OS)} (found {os_name!r})")
    tools = build.get("tools") or {}
    python = tools.get("python")
    if not python:
        err(cfg_rel, "build.tools.python is required - CI builds the docs with this "
                     "interpreter so it matches the RTD build instead of a third choice")
    else:
        out["python"] = str(python)

    # the builder's own config file must exist; it also tells CI what to build
    if builder:
        conf = (data.get(builder) or {}).get("configuration")
        if not conf:
            err(cfg_rel, f"{builder}.configuration is required by RTD")
        elif not (root / conf).is_file():
            err(cfg_rel, f"{builder}.configuration points at {conf!r} which does not exist")
        else:
            out["config"] = conf
        strict = bool((data.get(builder) or {}).get("fail_on_warning", False))
        out["strict"] = "true" if strict else "false"
        if not strict:
            warn(cfg_rel, f"{builder}.fail_on_warning is not true - the shared CI builds "
                          "strict anyway, so set it to keep the RTD build identical")
        out["builder"] = builder

    # install method: the RTD config must be uv-only (D7) and a single entry
    installs = ((data.get("python") or {}).get("install")) or []
    if not isinstance(installs, list) or not installs:
        err(cfg_rel, "python.install must list one entry: "
                     "{method: uv, command: sync, extras: [%s]}" % docs_extra)
    else:
        if len(installs) > 1:
            err(cfg_rel, f"python.install has {len(installs)} entries - RTD allows only one "
                         "when method: uv is used, and this org only uses uv")
        for item in installs:
            if not isinstance(item, dict):
                err(cfg_rel, f"python.install entry is not a mapping: {item!r}")
                continue
            if "requirements" in item:
                err(cfg_rel, "requirements file in .readthedocs.yaml - declare docs deps in "
                             f"the [{docs_extra}] extra of pyproject.toml and 'uv lock' (D7)")
            if "path" in item and "method" not in item:
                err(cfg_rel, f"pip-style install of {item.get('path')!r} - use "
                             "{method: uv, command: sync} instead (D7)")
            if item.get("method") != "uv":
                err(cfg_rel, f"python.install method must be 'uv' (found {item.get('method')!r}) "
                             "- CI and RTD must resolve the same uv.lock")
            elif item.get("command") != "sync":
                err(cfg_rel, "method: uv needs command: sync (command: pip would install "
                             "unresolved requirements and skip uv.lock)")
            elif "extras" not in item and "groups" not in item:
                err(cfg_rel, f"uv sync must install the docs deps: extras: [{docs_extra}]")
            else:
                wanted = item.get("extras") or item.get("groups") or []
                if wanted != "all" and docs_extra not in wanted:
                    warn(cfg_rel, f"extras {wanted} does not include {docs_extra!r} - the docs "
                                  "tooling may not be installed the way CI installs it")
    if (data.get("conda")):
        err(cfg_rel, "conda environment in .readthedocs.yaml - Python envs are uv-only (D7)")

    # the advertised URL must match the slug RTD actually serves (underscores are
    # not legal in a slug, which is how a badge silently rots)
    repo = os.environ.get("GITHUB_REPOSITORY", "").rsplit("/", 1)[-1] or root.resolve().name
    slug = re.sub(r"[^a-z0-9-]+", "-", repo.lower()).strip("-")
    readme = root / "README.md"
    if slug and readme.is_file():
        text = readme.read_text("utf-8", "replace")
        if "packagename" not in text:  # unrename template - nothing to compare yet
            for url in set(re.findall(r"https?://([\w.-]+)\.readthedocs\.io", text)):
                if url != slug and url.replace("_", "-") != slug:
                    warn("README.md",
                         f"links to {url}.readthedocs.io but this repo's RTD slug is "
                         f"{slug!r} - advertise https://{slug}.readthedocs.io/")

    for path, msg in errs:
        print(f"::error file={path}::{msg}")
    for path, msg in warns:
        print(f"::warning file={path}::{msg}")

    fh = os.environ.get("GITHUB_OUTPUT")
    lines = [f"{k}={v}" for k, v in out.items()]
    if fh:
        with open(fh, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + ("\n" if lines else ""))
    for line in lines:
        print(line)
    print(f"readthedocs config: {len(errs)} error(s), {len(warns)} warning(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
