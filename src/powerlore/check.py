"""check: validate a submission and run the PLI checker for it."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
from fractions import Fraction
from decimal import Decimal
from typing import Any

from .pli import PLI, PLIError
from .protocol import Answer, Level, Status, answer

_NUMBER = re.compile(r"^-?\d+(\.\d+|/\d+)?$")
_MACHINE = {"amd64": "x86_64", "x64": "x86_64", "aarch64": "arm64"}
_CRITERION = {"=": "exact", "≤": "sound"}


def platform_key() -> str:
    system = platform.system().lower()
    machine = platform.machine().lower()
    return f"{system}-{_MACHINE.get(machine, machine)}"


def _rational(raw: Any) -> str:
    if isinstance(raw, float):
        raise ValueError("send decimals as strings; binary floats cannot preserve the original value")
    if isinstance(raw, Decimal):
        if not raw.is_finite():
            raise ValueError("not a finite decimal")
        return str(Fraction(raw))
    text = str(raw).strip()
    if not _NUMBER.match(text):
        raise ValueError(f"not a rational: {text!r}")
    try:
        return str(Fraction(text))
    except ZeroDivisionError:
        raise ValueError(f"zero denominator: {text!r}") from None


def normalize(schema: dict[str, Any], given: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Reduce values to exact rationals `p` or `p/q` in the UCUM units the schema declares."""
    if not isinstance(given, dict):
        return {}, ["expected an object of submitted fields"]
    out, errors = {}, [f"unknown field {name}" for name in given if name not in schema]
    for name, spec in schema.items():
        if name not in given:
            errors.append(f"missing field {name}")
            continue
        raw = given[name]
        if isinstance(raw, dict):
            if raw.get("unit") != spec.get("unit"):
                errors.append(f"{name}: unit {raw.get('unit')!r}, expected UCUM {spec.get('unit')!r}")
                continue
            raw = raw.get("value")
        try:
            if spec.get("type") == "rational_matrix":
                if not isinstance(raw, list) or not all(isinstance(row, list) for row in raw):
                    raise ValueError("expected an array of matrix row arrays")
                if raw and any(len(row) != len(raw[0]) for row in raw):
                    raise ValueError("matrix rows have different lengths")
                out[name] = [[_rational(v) for v in row] for row in raw]
            elif spec.get("type") == "rational":
                out[name] = _rational(raw)
            else:
                raise ValueError(f"unsupported value type {spec.get('type')!r}")
        except (ValueError, TypeError) as e:
            errors.append(f"{name}: {e}")
    return out, errors


def check(pli: PLI, family_id: str, prop: str, submission: dict[str, Any],
          parameters: dict[str, Any] | None = None, budget: float = 10.0) -> Answer:
    family = pli.families.get(family_id, {})
    checker = next((c for c in family.get("checks", []) if prop in c.get("properties", {})), None)
    if checker is None:
        return answer(pli, Status.GAP, data={"family": family_id, "property": prop})

    def reject(reason: str) -> Answer:
        return answer(pli, Status.REJECTED, data={"checker": checker["name"]},
                      diagnostics=[{"reason": reason}])

    connection = checker.get("connection")
    criterion = _CRITERION.get(pli.entries.get(connection, {}).get("relation"))
    if criterion is None:
        return reject(f"{connection} is not an = or ≤ connection theorem of the catalog")

    values, errors = normalize(family.get("submission", {}), submission)
    params, perrors = normalize(checker["properties"][prop], {} if parameters is None else parameters)
    if errors or perrors:
        return reject("; ".join(errors + perrors))

    rel = checker.get("programs", {}).get(platform_key())
    if rel is None:
        return reject(f"no checker program for {platform_key()}")
    try:
        program = pli.checked(rel)
    except PLIError as e:
        return reject(str(e))
    if not os.access(program, os.X_OK):
        return reject(f"not executable: {rel}")

    request = json.dumps({"checker": checker["name"], "property": prop,
                          "submission": values, "parameters": params})
    try:
        run = subprocess.run([str(program)], input=request, capture_output=True,
                             text=True, timeout=budget)
        if run.returncode != 0:
            return reject(f"checker exited with code {run.returncode}: {run.stderr[-1000:]}")
        reply = json.loads(run.stdout)
    except subprocess.TimeoutExpired:
        return answer(pli, Status.UNPROVED, data={"checker": checker["name"]},
                      diagnostics=[{"reason": f"budget {budget}s exceeded"}])
    except (json.JSONDecodeError, OSError) as e:
        return reject(f"checker output unreadable: {e}")

    if not isinstance(reply, dict):
        return reject("checker reply must be an object")
    diagnostics = reply.get("diagnostics", [])
    if not isinstance(diagnostics, list) or not all(isinstance(d, dict) for d in diagnostics):
        return reject("checker diagnostics must be an array of objects")
    verdict = reply.get("verdict")
    if not isinstance(verdict, str) or verdict not in {"pass", "fail", "invalid"}:
        return reject("checker verdict must be pass, fail or invalid")
    if verdict in {"pass", "fail"} and not isinstance(reply.get("input"), dict):
        return reject("checker reply lacks a canonical input object")
    if verdict in {"pass", "fail"} and reply["input"] != values:
        return reject("checker canonical input does not match the submitted model")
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
        "parameters": params,
        "checker": checker["name"],
        "connection": connection,
        "criterion": criterion,
        "boundary": family.get("boundary"),
        "input": reply.get("input"),
    }
    level = None if status is Status.REJECTED else Level.C
    return answer(pli, status, level, data, diagnostics)
