"""check: validate a submission and run the PLI checker for it."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
from typing import Any

from .pli import PLI, PLIError
from .protocol import Answer, Level, Status

_RATIONAL = re.compile(r"^-?\d+(/[1-9]\d*)?$")
_MACHINE = {"amd64": "x86_64", "x64": "x86_64", "aarch64": "arm64"}


def platform_key() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    return f"{system}-{_MACHINE.get(machine, machine)}"


def _reject(pli: PLI, reason: str, **data: Any) -> Answer:
    return Answer(Status.REJECTED, None, pli.version, pli.manifest_hash, data,
                  [{"reason": reason}])


def normalize(schema: dict[str, Any], submission: dict[str, Any]) -> tuple[dict[str, str], list[str]]:
    """Reduce a submission to rational strings in the units the family declares."""
    out, errors = {}, []
    for name in submission:
        if name not in schema:
            errors.append(f"unknown field {name}")
    for name, spec in schema.items():
        if name not in submission:
            errors.append(f"missing field {name}")
            continue
        raw = submission[name]
        if isinstance(raw, dict):
            unit = raw.get("unit")
            if unit != spec.get("unit"):
                errors.append(f"{name}: unit {unit!r}, expected {spec.get('unit')!r}")
                continue
            raw = raw.get("value")
        value = str(raw).strip()
        if not _RATIONAL.match(value):
            errors.append(f"{name}: not a rational: {value!r}")
            continue
        out[name] = value
    return out, errors


def check(pli: PLI, family_id: str, prop: str, submission: dict[str, Any],
          budget: float = 10.0) -> Answer:
    family = pli.families.get(family_id)
    if family is None:
        return Answer(Status.GAP, None, pli.version, pli.manifest_hash,
                      {"family": family_id, "property": prop})
    checkers = [c for c in family.get("checkers", []) if c.get("property") == prop]
    if not checkers:
        return Answer(Status.GAP, None, pli.version, pli.manifest_hash,
                      {"family": family_id, "property": prop})
    checker = sorted(checkers, key=lambda c: c.get("criterion") != "exact")[0]

    values, errors = normalize(family.get("submission", {}), submission)
    if errors:
        return _reject(pli, "; ".join(errors), family=family_id, property=prop)

    rel = checker.get("programs", {}).get(platform_key())
    if rel is None:
        return _reject(pli, f"no checker program for {platform_key()}", checker=checker["id"])
    try:
        program = pli.checked(rel)
    except PLIError as e:
        return _reject(pli, str(e), checker=checker["id"])
    if not os.access(program, os.X_OK):
        return _reject(pli, f"not executable: {rel}", checker=checker["id"])

    request = json.dumps({"checker": checker["id"], "submission": values})
    try:
        run = subprocess.run([str(program)], input=request, capture_output=True,
                             text=True, timeout=budget)
        reply = json.loads(run.stdout)
    except subprocess.TimeoutExpired:
        return Answer(Status.UNPROVED, None, pli.version, pli.manifest_hash,
                      {"checker": checker["id"]}, [{"reason": f"budget {budget}s exceeded"}])
    except (json.JSONDecodeError, OSError) as e:
        return _reject(pli, f"checker output unreadable: {e}", checker=checker["id"])

    verdict = reply.get("verdict")
    criterion = checker.get("criterion")
    if verdict == "pass":
        status = Status.ACCEPTED
    elif verdict == "fail":
        status = Status.REFUTED if criterion == "exact" else Status.NOT_ESTABLISHED
    else:
        status = Status.REJECTED
    data = {
        "family": family_id,
        "property": prop,
        "submission": values,
        "checker": checker["id"],
        "criterion": criterion,
        "soundness": checker.get("soundness"),
        "boundary": family.get("boundary"),
    }
    level = None if status is Status.REJECTED else Level.C
    return Answer(status, level, pli.version, pli.manifest_hash, data,
                  list(reply.get("diagnostics", [])))
