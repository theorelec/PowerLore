"""A test-only PLI, assembled by builder/build.py. Its entries and checker are fixtures, not PowerLib content."""

import importlib.util
import stat
import sys
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location("build", Path(__file__).parents[1] / "builder" / "build.py")
build = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build)

CHECKER = f"""#!{sys.executable}
import json, sys
req = json.load(sys.stdin)
x = req["submission"]["x"]
ok = x == "1" and req["parameters"].get("a", "1/2") == "1/2"
print(json.dumps({{"verdict": "pass" if ok else "fail", "diagnostics": [], "input": {{"x": x}}}}))
"""

EXPORT = {
    "catalog": [
        {"name": "Fixture.eq", "kind": "T-M", "module": "Fixture.A", "type": "alpha decays",
         "axioms": ["propext"], "relation": "="},
        {"name": "Fixture.le", "kind": "T-M", "module": "Fixture.A", "type": "beta bounds",
         "axioms": [], "relation": "≤"},
        {"name": "Fixture.plain", "kind": "T", "module": "Fixture.B", "type": "gamma holds", "axioms": []},
    ],
    "families": [{
        "name": "Fixture.family",
        "submission": {"x": {"unit": "Ohm", "type": "rational"}},
        "boundary": "fixture boundary",
        "checks": [
            {"name": "Fixture.exact", "connection": "Fixture.eq",
             "properties": {"p.exact": {}, "p.rate": {"a": {"unit": "1/s", "type": "rational"}}}},
            {"name": "Fixture.sound", "connection": "Fixture.le", "properties": {"p.sound": {}}},
            {"name": "Fixture.plain", "connection": "Fixture.plain", "properties": {"p.plain": {}}},
        ],
    }],
}


@pytest.fixture
def pli_dir(tmp_path):
    program = tmp_path / "fixture-check"
    program.write_text(CHECKER, encoding="utf-8")
    program.chmod(program.stat().st_mode | stat.S_IEXEC)
    out = tmp_path / "pli"
    build.assemble(out, {"tag": "v0.0.0", "commit": "abc"}, "leanprover/lean4:v0",
                   {"mathlib": "def"}, EXPORT, program)
    from powerlore.pli import sha256
    (tmp_path / "powerlib.lock").write_text(
        '[[release]]\ntag = "v0.0.0"\ncommit = "abc"\n'
        f'manifest_sha256 = "{sha256(out / "pli.json")}"\n', encoding="utf-8")
    return out
