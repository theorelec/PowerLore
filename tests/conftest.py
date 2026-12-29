"""A generated test-only PLI. Its entries and checker are fixtures, not PowerLib content."""

import hashlib
import json
import stat
import sys
from pathlib import Path

import pytest

from powerlore.check import platform_key

CHECKER = f"""#!{sys.executable}
import json, sys
req = json.load(sys.stdin)
x = req["submission"].get("x")
verdict = "pass" if x == "1" else "fail"
print(json.dumps({{"verdict": verdict, "diagnostics": [{{"condition": "fixture", "value": x}}]}}))
"""


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def build(root: Path) -> Path:
    catalog = {"entries": [
        {"id": "fixture.alpha_decay", "module": "Fixture.A", "kind": "TM", "class": "domain",
         "statement": "alpha decays", "scope": "fixture scope", "axioms": ["propext"]},
        {"id": "fixture.beta", "module": "Fixture.B", "kind": "T", "class": "foundation",
         "statement": "beta holds", "scope": "", "axioms": []},
    ]}
    program = f"checkers/{platform_key()}/fixture-check"
    families = {"families": [{
        "id": "Fixture.F",
        "properties": ["exact_p", "sound_p"],
        "submission": {"x": {"unit": "1", "type": "rational"}},
        "boundary": "fixture boundary",
        "checkers": [
            {"id": "f.exact", "property": "exact_p", "criterion": "exact",
             "soundness": "fixture.alpha_decay", "programs": {platform_key(): program}},
            {"id": "f.sound", "property": "sound_p", "criterion": "sound",
             "soundness": "fixture.beta", "programs": {platform_key(): program}},
        ],
    }]}
    _write(root, "catalog/Fixture.json", json.dumps(catalog))
    _write(root, "families.json", json.dumps(families))
    _write(root, "aliases.json", json.dumps({"aliases": {"fixture.alpha": "fixture.alpha_decay"}}))
    _write(root, program, CHECKER)
    (root / program).chmod((root / program).stat().st_mode | stat.S_IEXEC)
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            files[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = {"pli": "1.0", "powerlib": {"version": "fixture"}, "files": files}
    _write(root, "pli.json", json.dumps(manifest))
    return root


@pytest.fixture
def pli_dir(tmp_path):
    return build(tmp_path / "pli")
