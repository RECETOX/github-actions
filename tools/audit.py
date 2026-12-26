#!/usr/bin/env python3
"""RECETOX org CI/packaging audit - regenerates the support matrix.

Usage:  python tools/audit.py [ORG] [--out DIR]     (requires `gh` auth)

Fetches each repo's default tree, downloads packaging + CI files, prints a
per-repo summary and writes JSON. Used to measure convergence after migration
(the same script produced the 2026-12 baseline audit).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path, PurePosixPath
from urllib.parse import quote

PY_REL = re.compile(r"Programming Language :: Python :: (3(?:\.\d+)?)")
INTEREST = re.compile(
    r"(^|/)(pyproject\.toml|setup\.py|setup\.cfg|tox\.ini|DESCRIPTION|environment\.ya?ml|"
    r"meta\.yaml|uv\.lock|poetry\.lock|Pipfile|requirements[\w.-]*\.txt|\.python-version|"
    r"\.readthedocs\.ya?ml|mkdocs\.yml|conf\.py|"
    r"\.travis\.yml|appveyor\.yml)$")


PKG_MANIFEST = re.compile(r"(^|/)(DESCRIPTION|pyproject\.toml)$")


def package_roots(paths: list[str]) -> list[str]:
    """Directories holding a package manifest; "." means the repository root.

    The shared reusable workflows take no package-directory input (v1.0.7 removed the last
    of them), so a repository whose DESCRIPTION or pyproject.toml sits in a subdirectory
    cannot be migrated as-is - it needs either the input back or the package moved.

    This exists because "every package in this org lives at the root of its repository" was
    asserted from memory, repeated in a release note, and is false for a repository in the
    org: xMSannotator keeps DESCRIPTION under `xmsannotator/`. Out of scope (last pushed
    2021), but the claim was still wrong, and a claim that decides whether an input gets
    deleted should come from a scan, not from recall.
    """
    roots = {str(PurePosixPath(p).parent) for p in paths if PKG_MANIFEST.search(p)}
    return sorted({"." if r in ("", ".") else r for r in roots})


def gh_api(path: str, raw: bool = False) -> bytes | None:
    cmd = ["gh", "api", path]
    if raw:
        cmd += ["-H", "Accept: application/vnd.github.raw+json"]
    r = subprocess.run(cmd, capture_output=True)
    return None if r.returncode else r.stdout


VENDORED = re.compile(r"(^|/)(node_modules|site-packages|\.venv|venv|vendor|testdata)/")


def interesting(p: str) -> bool:
    if p.startswith(".github/workflows/") and p.endswith((".yml", ".yaml")):
        return True
    # vendored trees are skipped because broadening the match below would otherwise turn
    # the audit into a download of every third-party requirements file in the org
    if VENDORED.search(p):
        return False
    # search, not match. Both patterns are written (^|/)NAME$, and re.match() only ever
    # tries position 0 - so before this was fixed, a nested marker was invisible to the
    # audit no matter what it was: `xmsannotator/DESCRIPTION`, `sub/pyproject.toml`,
    # `conda/environment.yml` all failed to appear. Every "no repository in this org does
    # X" that was read off the audit output was read off a scan that could not see
    # subdirectories, which is how that mistake got made and repeated.
    return bool(INTEREST.search(p) or re.search(r"(^|/)conda[^/]*/meta\.yaml$", p))


def audit_repo(org: str, name: str, out: Path) -> dict:
    info: dict = {"repo": name}
    tree = gh_api(f"repos/{org}/{name}/git/trees/HEAD?recursive=1")
    if tree is None:
        info["error"] = "empty/unreadable"
        return info
    paths = [e["path"] for e in json.loads(tree)["tree"] if e["type"] == "blob"]
    files: dict[str, str] = {}
    for p in paths:
        if not interesting(p):
            continue
        raw = gh_api(f"repos/{org}/{name}/contents/{quote(p)}?ref=HEAD", raw=True)
        if raw is not None:
            files[p] = raw.decode("utf-8", "replace")
    (out / name).mkdir(parents=True, exist_ok=True)
    for p, txt in files.items():
        f = out / name / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(txt, "utf-8")

    pys, backends, wfs = set(), set(), []
    managers, violations = set(), []
    if "pyproject.toml" in files:
        managers.add("pyproject")
    for p, txt in files.items():
        if p.endswith("uv.lock"):
            managers.add("uv")
        elif p.endswith("poetry.lock"):
            managers.add("poetry")
            violations.append(f"{p}: poetry lockfile")
        elif p.endswith("Pipfile"):
            managers.add("pipenv")
            violations.append(f"{p}: pipenv")
        elif p.endswith("setup.py"):
            violations.append(f"{p}: setup.py (must be declarative PEP 621)")
        elif p.endswith(("environment.yml", "environment.yaml")) and re.search(
                r"^\s*-\s*python\b", txt, re.M):
            managers.add("conda-env")
            violations.append(f"{p}: conda environment for Python")
        elif re.search(r"(^|/)requirements[\w.-]*\.txt$", p) and not txt.lstrip().startswith(
                "# This file was autogenerated by uv"):
            managers.add("requirements.txt")
            violations.append(f"{p}: hand-maintained requirements file")
        if p.endswith("pyproject.toml"):
            try:
                d = tomllib.loads(txt)
            except Exception:
                continue
            if rp := d.get("project", {}).get("requires-python"):
                pys.add(f"requires-python {rp}")
            for c in d.get("project", {}).get("classifiers", []):
                if m := PY_REL.match(c):
                    pys.add(f"classifier {m.group(1)}")
            if b := d.get("build-system", {}).get("build-backend"):
                backends.add(b)
            else:
                violations.append(f"{p}: no [build-system]")
            if "version" in [str(x) for x in d.get("project", {}).get("dynamic", [])]:
                violations.append(f"{p}: dynamic version (use 'uv version --bump')")
            reqs = " ".join(str(r).lower() for r in d.get("build-system", {}).get("requires", []))
            if "scm" in reqs or "hatch-vcs" in reqs or "versioningit" in reqs:
                violations.append(f"{p}: VCS-derived version")
            if py := d.get("tool", {}).get("poetry", {}).get("dependencies", {}).get("python"):
                pys.add(f"poetry {py}")
                violations.append(f"{p}: [tool.poetry] metadata")
        elif p.endswith("setup.cfg"):
            if m := re.search(r"python_requires\s*=\s*[\"']?([^\"'\n]+)", txt):
                pys.add(f"python_requires {m.group(1).strip()}")
        elif p.startswith(".github/workflows/"):
            oses = {o.lower() for o in re.findall(r"runs-on:\s*([\w.-]+)", txt)}
            os_lbl = sorted({k for k in ("ubuntu", "windows", "macos")
                             for o in oses if o.startswith(k)} | (
                                {"self-hosted"} if any("self-hosted" in o for o in oses) else set()))
            tested = sorted(set(re.findall(r"[\"'](3\.\d+)[\"']", txt)))
            reusable = sorted(set(re.findall(r"uses:\s*RECETOX/github-actions/([\w./-]+)", txt)))
            wfs.append({"file": p.split("/")[-1], "os": os_lbl, "py": tested, "reusable": reusable})
    python_repo = any(p.endswith("pyproject.toml") for p in files)
    docs = audit_docs(org, name, files, python_repo, paths=paths)
    info.update(declared=sorted(pys), backends=sorted(backends), workflows=wfs,
                managers=sorted(managers), uv_only=(python_repo and not violations),
                policy_violations=violations, docs=docs, n_files=len(paths),
                package_roots=package_roots(paths))
    return info


def audit_docs(org: str, name: str, files: dict[str, str], python_repo: bool,
               paths: list[str] | None = None) -> dict:
    """Docs hosting state (policy D2'): Read the Docs is the only Python host.

    `docs_ok` is the convergence marker next to `uv_only`: an RTD config file
    that installs with uv from the repo's own lock, the builder it declares, and
    no GitHub Pages deploy left over.
    """
    info: dict = {"rtd_cfg": False, "rtd_uv": False, "builder": None, "docs_src": False,
                  "pages": False, "pages_deploy": False, "ci_docs": False, "problems": []}
    cfg = next((v for k, v in files.items()
                if k.split("/")[-1] in (".readthedocs.yaml", ".readthedocs.yml")), None)
    # docs presence comes from the tree, not from the fetched subset: a Sphinx conf
    # may live anywhere (docs/conf.py, docs/source/conf.py, docs/sphinx-source/conf.py)
    allpaths = list(paths) if paths is not None else list(files)
    src = next((k for k in files if k.endswith("conf.py") or k.endswith("mkdocs.yml")), None)
    if src is None:
        src = next((k for k in allpaths if re.search(
            r"(^|/)(docs|doc)(/.*)?/conf\.py$|(^|/)mkdocs\.ya?ml$", k)), None)
    info["docs_src"] = src is not None
    if python_repo and any(k.startswith(".github/workflows/") and "workflows/docs.yml@" in v
                           for k, v in files.items()):
        info["ci_docs"] = True
    for k, v in files.items():
        if k.startswith(".github/workflows/") and re.search(
                r"deploy-pages|upload-pages-artifact|peaceiris|gh-pages|gh-deploy", v):
            info["pages_deploy"] = True
    if src is not None:
        info["builder"] = "mkdocs" if src.endswith("mkdocs.yml") else "sphinx"
    if cfg is None:
        if python_repo and info["docs_src"]:
            info["problems"].append("docs sources but no .readthedocs.yaml (D2')")
        info["ok"] = None if (not python_repo or not info["docs_src"]) else False
        return info
    info["rtd_cfg"] = True
    if "method: uv" in cfg:
        info["rtd_uv"] = True
    if "mkdocs:" in cfg:
        info["builder"] = "mkdocs"
    elif "sphinx:" in cfg:
        info["builder"] = "sphinx"
    if python_repo:
        if "method: uv" not in cfg:
            info["problems"].append(".readthedocs.yaml does not install with uv (D7)")
        if re.search(r"requirements:", cfg):
            info["problems"].append(".readthedocs.yaml installs a requirements file (D7)")
        if "version: 2" not in cfg:
            info["problems"].append(".readthedocs.yaml is not a v2 file (dashboard wins)")
        if info["pages_deploy"]:
            info["problems"].append("docs are also deployed to GitHub Pages (RTD only, D2')")
    info["pages"] = gh_api(f"repos/{org}/{name}/pages") is not None
    if not python_repo or not info["docs_src"]:
        info["ok"] = None            # no Python docs to harmonise
    else:
        info["ok"] = bool(info["rtd_cfg"] and info["rtd_uv"] and not info["pages_deploy"]
                          and not info["problems"])
    return info


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("org", nargs="?", default="RECETOX")
    ap.add_argument("--out", default="audit-data")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    repos_raw = subprocess.run(
        ["gh", "repo", "list", args.org, "--limit", "300", "--json",
         "name,isArchived,primaryLanguage"], capture_output=True, check=True).stdout
    repos = json.loads(repos_raw)
    result = []
    for repo in repos:
        print(f"  auditing {repo['name']} ...", flush=True)
        entry = audit_repo(args.org, repo["name"], out)
        entry["archived"] = repo["isArchived"]
        entry["language"] = (repo.get("primaryLanguage") or {}).get("name")
        result.append(entry)
    (out / "audit.json").write_text(json.dumps(result, indent=1), "utf-8")
    print(f"\nwrote {out/'audit.json'} ({len(result)} repos)")
    print("convergence summary:")
    with_re = sum(1 for r in result if any(w["reusable"] for w in r.get("workflows", [])))
    py_repos = [r for r in result if r.get("managers")]
    uv_only = [r["repo"] for r in py_repos if r.get("uv_only")]
    print(f"  repos on RECETOX/github-actions: {with_re}/{len(result)}")
    print(f"  Python repos passing uv-only (D7): {len(uv_only)}/{len(py_repos)}")
    for r in py_repos:
        if not r.get("uv_only"):
            print(f"    - {r['repo']}: {r['policy_violations'] or 'no uv.lock'}")
    with_docs = [r for r in result if (r.get("docs") or {}).get("docs_src")]
    on_rtd = [r["repo"] for r in with_docs if (r.get("docs") or {}).get("ok")]
    print(f"  repos with docs passing RTD-only (D2'): {len(on_rtd)}/{len(with_docs)}")
    for r in with_docs:
        d = r["docs"]
        if not d.get("ok"):
            print(f"    - {r['repo']}: builder={d.get('builder')} rtd_cfg={d.get('rtd_cfg')} "
                  f"rtd_uv={d.get('rtd_uv')} pages_deploy={d.get('pages_deploy')} "
                  f"{d.get('problems')}")
    off_root = [r for r in result if any(x != "." for x in (r.get("package_roots") or []))]
    print(f"  repos whose package manifest is NOT at the repository root: {len(off_root)}"
          f" (the reusable workflows take no package-directory input)")
    for r in off_root:
        print(f"    - {r['repo']}: {r['package_roots']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
