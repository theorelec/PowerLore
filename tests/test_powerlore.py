import json

import pytest

from powerlore import catalog, cli, gap
from powerlore.check import check
from powerlore.pli import PLI, PLIError, sha256


def test_verify_and_tamper(pli_dir):
    assert PLI(pli_dir).verify() == []
    (pli_dir / "families.json").write_text("{}", encoding="utf-8")
    assert any("hash mismatch" in p for p in PLI(pli_dir).verify())


def test_unsupported_version(pli_dir):
    (pli_dir / "pli.json").write_text(json.dumps({"pli": "2.0"}), encoding="utf-8")
    with pytest.raises(PLIError):
        PLI(pli_dir)


def test_lookup_and_gap(pli_dir):
    pli = PLI(pli_dir)
    hit = catalog.lookup(pli, "alpha decay").to_dict()
    assert hit["status"] == "ACCEPTED" and hit["data"]["entries"][0]["id"] == "fixture.alpha_decay"
    assert catalog.lookup(pli, "nothing here").to_dict()["status"] == "GAP"


def test_explain_alias(pli_dir):
    out = catalog.explain(PLI(pli_dir), "fixture.alpha").to_dict()
    assert out["data"]["id"] == "fixture.alpha_decay" and out["data"]["alias_of"] == "fixture.alpha"
    assert out["level"] == "K"


@pytest.mark.parametrize("prop,x,status", [
    ("exact_p", "1", "ACCEPTED"),
    ("exact_p", "2", "REFUTED"),
    ("sound_p", "2", "NOT_ESTABLISHED"),
])
def test_check_mapping(pli_dir, prop, x, status):
    out = check(PLI(pli_dir), "Fixture.F", prop, {"x": x}).to_dict()
    assert out["status"] == status and out["level"] == "C"
    assert out["data"]["boundary"] == "fixture boundary"
    assert out["manifest"] == sha256(pli_dir / "pli.json")


@pytest.mark.parametrize("submission", [
    {"x": "0.5"}, {"x": {"value": "1", "unit": "V"}}, {}, {"x": "1", "y": "2"},
])
def test_check_rejects(pli_dir, submission):
    assert check(PLI(pli_dir), "Fixture.F", "exact_p", submission).to_dict()["status"] == "REJECTED"


def test_check_units_and_gap(pli_dir):
    pli = PLI(pli_dir)
    assert check(pli, "Fixture.F", "exact_p", {"x": {"value": "1", "unit": "1"}}).status.value == "ACCEPTED"
    assert check(pli, "Nope", "p", {}).status.value == "GAP"
    assert check(pli, "Fixture.F", "nope", {"x": "1"}).status.value == "GAP"


def test_checker_hash_enforced(pli_dir):
    program = next((pli_dir / "checkers").rglob("fixture-check"))
    program.write_text(program.read_text() + "\n# changed\n")
    assert check(PLI(pli_dir), "Fixture.F", "exact_p", {"x": "1"}).status.value == "REJECTED"


def test_lock_mismatch(pli_dir, tmp_path, capsys):
    lock = tmp_path / "powerlib.lock"
    lock.write_text('[powerlib]\nmanifest_sha256 = "00"\n', encoding="utf-8")
    assert cli.main(["--pli", str(pli_dir), "--lock", str(lock), "verify"]) == 2


def test_cli(pli_dir, tmp_path, capsys):
    sub = tmp_path / "s.json"
    sub.write_text('{"x": "1"}', encoding="utf-8")
    nolock = str(tmp_path / "none.lock")
    assert cli.main(["--pli", str(pli_dir), "--lock", nolock, "check", "Fixture.F", "exact_p", str(sub)]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ACCEPTED"
    assert cli.main(["--pli", str(pli_dir), "--lock", nolock, "verify"]) == 0


def test_gap_url():
    url = gap.issue_url("RL with PWM delay?", pli="1.0", manifest="ab")
    assert url.startswith("https://github.com/theorelec/powerlib/issues/new?") and "labels=gap" in url
