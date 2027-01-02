"""Build a PLI from a PowerLib tag, used as is: python builder/build.py <tag> <new dir>."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from powerlore.check import platform_key
from powerlore.pli import sha256

HERE = Path(__file__).resolve().parent
POWERLIB = "https://github.com/theorelec/powerlib"
PROGRAM = "powerlib-check"


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def assemble(out: Path, powerlib: dict[str, str], toolchain: str, dependencies: dict[str, str],
             export: dict[str, Any], program: Path) -> str:
    """Write the PLI directory from the Lean export and the checker program; return its manifest hash."""
    out.mkdir(parents=True)
    rel = f"checkers/{platform_key()}/{PROGRAM}"
    for family in export["families"]:
        for c in family["checks"]:
            c["programs"] = {platform_key(): rel}
    _write(out / "catalog.json", {"entries": export["catalog"]})
    _write(out / "families.json", {"families": export["families"]})
    (out / rel).parent.mkdir(parents=True)
    shutil.copy2(program, out / rel)
    files = {p.relative_to(out).as_posix(): sha256(p) for p in sorted(out.rglob("*")) if p.is_file()}
    _write(out / "pli.json", {"pli": "1.0", "powerlib": powerlib, "toolchain": toolchain,
                              "dependencies": dependencies, "files": files})
    return sha256(out / "pli.json")


def _run(*cmd: str, capture: bool = False, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(cmd, cwd=HERE, check=True, text=True,
                            env={**os.environ, **(env or {})},
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout.strip() if capture else ""


def checkout(tag: str) -> tuple[Path, str]:
    """Reuse a clean tagged checkout without deleting its incremental outputs."""
    _run("git", "check-ref-format", f"refs/tags/{tag}")
    src = HERE / "powerlib"
    if src.is_symlink():
        raise ValueError("The builder checkout must not be a symbolic link")
    if not src.exists():
        _run("git", "clone", "--quiet", "--depth", "1", "--branch", tag, POWERLIB, str(src))
    origin = _run("git", "-C", str(src), "remote", "get-url", "origin", capture=True)
    if origin.rstrip("/").removesuffix(".git").lower() != POWERLIB.lower():
        raise ValueError("The existing checkout is not from the configured PowerLib repository")
    if _run("git", "-C", str(src), "status", "--porcelain", capture=True):
        raise ValueError("The PowerLib checkout has local changes; preserving it unchanged")
    ref = f"refs/tags/{tag}^{{commit}}"
    exists = subprocess.run(["git", "-C", str(src), "rev-parse", "--verify", "--quiet", ref],
                            cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if exists.returncode:
        _run("git", "-C", str(src), "fetch", "--depth", "1", "origin",
             f"refs/tags/{tag}:refs/tags/{tag}")
    commit = _run("git", "-C", str(src), "rev-parse", "--verify", ref, capture=True)
    head = _run("git", "-C", str(src), "rev-parse", "HEAD", capture=True)
    if head != commit:
        _run("git", "-C", str(src), "checkout", "--detach", commit)
    return src, commit


def dependencies_match(packages: list[dict[str, Any]]) -> bool:
    """Check resolved package identities before reusing local dependency preparation."""
    manifest = HERE / "lake-manifest.json"
    if not manifest.is_file():
        return False
    resolved = json.loads(manifest.read_text(encoding="utf-8"))
    actual = {p["name"]: p for p in resolved["packages"]}
    for p in packages:
        q = actual.get(p["name"], {})
        if p.get("type") != "git" or any(q.get(k) != p.get(k) for k in ("type", "url", "rev", "subDir")):
            return False
        path = HERE / resolved["packagesDir"] / p["name"]
        if not (path / ".git").exists():
            return False
        if _run("git", "-C", str(path), "rev-parse", "HEAD", capture=True) != p["rev"]:
            return False
        if _run("git", "-C", str(path), "status", "--porcelain", capture=True):
            raise ValueError(f"Dependency {p['name']} has local changes")
    mathlib = HERE / resolved["packagesDir"] / "mathlib/.lake/build/lib/lean/Mathlib.olean"
    return mathlib.is_file()


def build(tag: str, out: Path | None, stage: str = "all", refresh_dependencies: bool = False) -> None:
    if stage not in {"prepare", "checker", "catalog", "all"}:
        raise ValueError(f"Unknown build stage: {stage}")
    if stage == "all" and (out is None or out.exists()):
        raise ValueError("A new output directory is required before starting a full PLI build")
    src, commit = checkout(tag)
    toolchain = (src / "lean-toolchain").read_text(encoding="utf-8").strip()
    pin = HERE / "lean-toolchain"
    same_toolchain = pin.is_file() and pin.read_text(encoding="utf-8").strip() == toolchain
    if not same_toolchain:
        pin.write_text(toolchain + "\n", encoding="utf-8")
    packages = json.loads((src / "lake-manifest.json").read_text(encoding="utf-8"))["packages"]
    identity = {"toolchain": toolchain, "packages": [
        {k: p.get(k) for k in ("name", "type", "url", "rev", "subDir")}
        for p in sorted(packages, key=lambda p: p["name"])]}
    receipt = HERE / ".lake/powerlore-prepared.json"
    prepared = receipt.is_file() and json.loads(receipt.read_text(encoding="utf-8")) == identity
    if refresh_dependencies or not prepared or not same_toolchain or not dependencies_match(packages):
        print("Preparing the release's pinned dependencies and Mathlib cache", flush=True)
        _run("lake", "update", env={"MATHLIB_NO_CACHE_ON_UPDATE": "1"})
        _run("lake", "exe", "cache", "get")
        if not dependencies_match(packages):
            raise ValueError("Resolved dependencies do not match the PowerLib release")
        _write(receipt, identity)
    else:
        print("Reusing matching pinned dependencies and precompiled Mathlib cache", flush=True)
    if stage == "prepare":
        return
    # Lean work runs first and back to back, so the page cache keeps the oleans it shares; the
    # checker's native objects, compiled by the C compiler alone, come last.
    if stage in ("checker", "all"):
        print("Typechecking checker contracts", flush=True)
        _run("lake", "build", "+PowerLoreBuilder:olean")
    if stage in ("catalog", "all"):
        print("Building the full public catalog environment", flush=True)
        _run("lake", "build", "+PowerLib:olean", "+PowerLoreBuilder:olean")
        _run("lake", "env", "lean", "Export.lean")
    if stage in ("checker", "all"):
        print("Compiling and linking the checker", flush=True)
        _run("lake", "build", "powerlib-check")
    if stage != "all":
        return
    powerlib = {"tag": tag, "commit": commit}
    export = json.loads((HERE / "export.json").read_text(encoding="utf-8"))
    manifest = assemble(out, powerlib, toolchain, {p["name"]: p["rev"] for p in packages},
                        export, HERE / ".lake" / "build" / "bin" / PROGRAM)
    print(f'[[release]]\ntag = "{tag}"\ncommit = "{powerlib["commit"]}"\nmanifest_sha256 = "{manifest}"')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("out", nargs="?", type=Path)
    parser.add_argument("--stage", choices=("prepare", "checker", "catalog", "all"), default="all")
    parser.add_argument("--refresh-dependencies", action="store_true")
    args = parser.parse_args()
    if args.stage == "all" and args.out is None:
        parser.error("the full build requires a new output directory")
    if args.stage != "all" and args.out is not None:
        parser.error("an output directory is only used by --stage all")
    build(args.tag, args.out.resolve() if args.out else None, args.stage, args.refresh_dependencies)
