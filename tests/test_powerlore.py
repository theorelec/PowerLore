import json
import sys

import pytest

from powerlore import catalog, cli, gap
from powerlore.check import check, normalize
from powerlore.pli import PLI, PLIError, sha256


def test_verify_and_tamper(pli_dir):
    assert PLI(pli_dir).verify() == []
    (pli_dir / "families.json").write_text("{}", encoding="utf-8")
    assert any("hash mismatch" in p for p in PLI(pli_dir).verify())


def test_unsupported_version(pli_dir):
    (pli_dir / "pli.json").write_text(json.dumps({"pli": "2.0"}), encoding="utf-8")
    with pytest.raises(PLIError):
        PLI(pli_dir)


def test_lookup_explain_gap(pli_dir):
    pli = PLI(pli_dir)
    hit = catalog.lookup(pli, "alpha decay").to_dict()
    assert hit["status"] == "ACCEPTED" and hit["data"]["entries"][0]["name"] == "Fixture.eq"
    assert catalog.lookup(pli, "nothing here").to_dict()["status"] == "GAP"
    out = catalog.explain(pli, "Fixture.le").to_dict()
    assert out["level"] == "K" and out["data"]["relation"] == "≤" and out["release"] == "v0.0.0"
    assert catalog.explain(pli, "Fixture.none").to_dict()["status"] == "GAP"


@pytest.mark.parametrize("prop,x,status,criterion", [
    ("p.exact", "1", "ACCEPTED", "exact"),
    ("p.exact", "2", "REFUTED", "exact"),
    ("p.sound", "2", "NOT_ESTABLISHED", "sound"),
])
def test_check_mapping(pli_dir, prop, x, status, criterion):
    out = check(PLI(pli_dir), "Fixture.family", prop, {"x": x}).to_dict()
    assert out["status"] == status and out["level"] == "C"
    assert out["data"]["criterion"] == criterion and out["data"]["input"] == {"x": x}
    assert out["data"]["boundary"] == "fixture boundary"
    assert out["release"] == "v0.0.0" and out["manifest"] == sha256(pli_dir / "pli.json")


def test_values_and_units():
    schema = {"x": {"unit": "Ohm", "type": "rational"}, "A": {"unit": "1/s", "type": "rational_matrix"}}
    values, errors = normalize(schema, {"x": {"value": "0.50", "unit": "Ohm"}, "A": [["1.0", "-2/4"]]})
    assert values == {"x": "1/2", "A": [["1", "-1/2"]]} and errors == []
    for bad in ({"x": "abc", "A": []}, {"x": "1/0", "A": []}, {"x": {"value": "1", "unit": "ohm"}, "A": []},
                {"A": []}, {"x": "1", "A": [], "y": "2"}):
        assert normalize(schema, bad)[1]


def test_check_rejects_and_gaps(pli_dir):
    pli = PLI(pli_dir)
    assert check(pli, "Fixture.family", "p.exact", {"x": "x"}).status.value == "REJECTED"
    assert check(pli, "Fixture.family", "p.plain", {"x": "1"}).status.value == "REJECTED"
    assert check(pli, "Fixture.family", "p.none", {"x": "1"}).status.value == "GAP"
    assert check(pli, "Nope", "p.exact", {}).status.value == "GAP"


def test_check_parameters(pli_dir):
    pli = PLI(pli_dir)
    assert check(pli, "Fixture.family", "p.rate", {"x": "1"}).status.value == "REJECTED"
    out = check(pli, "Fixture.family", "p.rate", {"x": "1"}, {"a": "0.5"}).to_dict()
    assert out["status"] == "ACCEPTED" and out["data"]["parameters"] == {"a": "1/2"}
    assert check(pli, "Fixture.family", "p.rate", {"x": "1"}, {"a": "2"}).status.value == "REFUTED"


def test_checker_hash_enforced(pli_dir):
    program = next((pli_dir / "checkers").rglob("powerlib-check"))
    program.write_text(program.read_text() + "\n# changed\n")
    assert check(PLI(pli_dir), "Fixture.family", "p.exact", {"x": "1"}).status.value == "REJECTED"


def test_lock_releases(pli_dir, tmp_path):
    lock = tmp_path / "powerlib.lock"
    entry = '[[release]]\ntag = "{}"\ncommit = "abc"\nmanifest_sha256 = "{}"\n'
    lock.write_text(entry.format("v0", "00"), encoding="utf-8")
    assert cli.main(["--pli", str(pli_dir), "--lock", str(lock), "verify"]) == 2
    lock.write_text(entry.format("v0", "00") + entry.format("v0.0.0", sha256(pli_dir / "pli.json")),
                    encoding="utf-8")
    assert cli.main(["--pli", str(pli_dir), "--lock", str(lock), "verify"]) == 0


def test_cli(pli_dir, tmp_path, capsys):
    sub = tmp_path / "s.json"
    sub.write_text('{"x": "1"}', encoding="utf-8")
    args = ["--pli", str(pli_dir), "--lock", str(pli_dir.parent / "powerlib.lock"), "check", "Fixture.family", "p.rate", str(sub),
            "--parameters", '{"a": "1/2"}']
    assert cli.main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ACCEPTED"


def test_gap_url():
    url = gap.issue_url("RL with PWM delay?", release="v0.1.1", manifest="ab")
    assert url.startswith("https://github.com/theorelec/powerlib/issues/new?") and "labels=gap" in url


def _replace_fixture_program(root, source):
    program = next((root / "checkers").rglob("powerlib-check"))
    program.write_text(source, encoding="utf-8")
    manifest = json.loads((root / "pli.json").read_text())
    manifest["files"][program.relative_to(root).as_posix()] = sha256(program)
    (root / "pli.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_nonzero_exit_cannot_accept(pli_dir):
    program = next((pli_dir / "checkers").rglob("powerlib-check"))
    _replace_fixture_program(pli_dir, program.read_text() + "\nsys.exit(1)\n")
    result = check(PLI(pli_dir), "Fixture.family", "p.exact", {"x": "1"})
    assert result.status.value == "REJECTED" and result.level is None


def test_missing_canonical_input_cannot_accept(pli_dir):
    _replace_fixture_program(pli_dir, f"#!{sys.executable}\nimport json\n"
                             'print(json.dumps({"verdict": "pass", "diagnostics": []}))\n')
    assert check(PLI(pli_dir), "Fixture.family", "p.exact", {"x": "1"}).status.value == "REJECTED"


def test_different_canonical_input_cannot_accept(pli_dir):
    _replace_fixture_program(pli_dir, f"#!{sys.executable}\nimport json\n"
                             'print(json.dumps({"verdict": "pass", "diagnostics": [], "input": {"x": "2"}}))\n')
    assert check(PLI(pli_dir), "Fixture.family", "p.exact", {"x": "1"}).status.value == "REJECTED"


def test_decimal_submission_preserves_original_value(pli_dir, tmp_path, capsys):
    submission = tmp_path / "decimal.json"
    submission.write_text('{"x": 0.1234567890123456789}', encoding="utf-8")
    assert cli.main(["--pli", str(pli_dir), "--lock", str(pli_dir.parent / "powerlib.lock"),
                     "check", "Fixture.family", "p.exact", str(submission)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["data"]["submission"]["x"] == "1234567890123456789/10000000000000000000"


def test_matrix_rows_cannot_be_strings():
    assert normalize({"A": {"unit": "1/s", "type": "rational_matrix"}}, {"A": ["12", "34"]})[1]


def test_unpinned_pli_cannot_be_used_as_verified_release(pli_dir, tmp_path):
    with pytest.raises(PLIError):
        cli.open_pli(str(pli_dir), str(tmp_path / "missing.lock"))


def test_lock_identity_must_match_manifest(pli_dir, tmp_path):
    lock = tmp_path / "wrong.lock"
    lock.write_text('[[release]]\ntag = "wrong-tag"\ncommit = "wrong-commit"\n'
                    f'manifest_sha256 = "{sha256(pli_dir / "pli.json")}"\n', encoding="utf-8")
    with pytest.raises(PLIError):
        cli.open_pli(str(pli_dir), str(lock))


def test_binary_float_rejected_and_decimal_text_accepted():
    schema = {"x": {"unit": "1", "type": "rational"}}
    assert normalize(schema, {"x": 0.1})[1]
    assert normalize(schema, {"x": "0.1"}) == ({"x": "1/10"}, [])
