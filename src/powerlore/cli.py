"""Command line: powerlore [--pli PATH] <command> ..."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from . import __version__, catalog, gap, lock
from .check import check
from .pli import PLI, PLIError


def _print(obj: Any) -> None:
    json.dump(obj, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")


def open_pli(path: str | None, lock_path: str) -> PLI:
    path = path or os.environ.get("POWERLORE_PLI")
    if not path:
        raise PLIError("no PLI: pass --pli or set POWERLORE_PLI")
    pli = PLI(path)
    pinned = lock.read(lock_path)
    if pinned and pinned.manifest_sha256 and pinned.manifest_sha256 != pli.manifest_hash:
        raise PLIError(f"PLI manifest {pli.manifest_hash} does not match {lock_path}")
    return pli


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="powerlore")
    ap.add_argument("--pli", help="PLI directory (or POWERLORE_PLI)")
    ap.add_argument("--lock", default="powerlib.lock", help="pin file (default: powerlib.lock)")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verify")
    p = sub.add_parser("lookup")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=10)
    p = sub.add_parser("explain")
    p.add_argument("id")
    p = sub.add_parser("check")
    p.add_argument("family")
    p.add_argument("property")
    p.add_argument("submission", help="JSON file, or - for stdin")
    p.add_argument("--budget", type=float, default=10.0, help="seconds")
    p = sub.add_parser("gap")
    p.add_argument("question")
    p.add_argument("--context", default="")
    sub.add_parser("mcp")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "gap":
            print(gap.issue_url(args.question, args.context))
            return 0
        pli = open_pli(args.pli, args.lock)
        if args.cmd == "verify":
            problems = pli.verify()
            _print({"pli": pli.version, "manifest": pli.manifest_hash,
                    "powerlib": pli.manifest.get("powerlib", {}), "problems": problems})
            return 1 if problems else 0
        if args.cmd == "lookup":
            _print(catalog.lookup(pli, args.query, args.limit).to_dict())
            return 0
        if args.cmd == "explain":
            _print(catalog.explain(pli, args.id).to_dict())
            return 0
        if args.cmd == "check":
            text = sys.stdin.read() if args.submission == "-" else open(args.submission, encoding="utf-8").read()
            _print(check(pli, args.family, args.property, json.loads(text), args.budget).to_dict())
            return 0
        if args.cmd == "mcp":
            from .mcp_server import serve
            serve(pli)
            return 0
    except (PLIError, OSError, json.JSONDecodeError) as e:
        print(f"powerlore: {e}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
