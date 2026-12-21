"""Tests for requirements registry and test traceability."""

import subprocess
from pathlib import Path

import pytest

from c64devk import requirements
from c64devk.requirements import RequirementError
from c64devk.test_runner import TestCase, TestResult, print_results

CLI = [str(Path(__file__).resolve().parent.parent / "bin" / "c64devk")]


def _run(*argv: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(CLI + list(argv), capture_output=True, text=True,
                          cwd=str(cwd) if cwd else None)


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


REQ_YAML = """requirements:
  - id: R1
    text: Player moves.
    scenarios:
      - id: S1
        text: Left moves left.
      - id: S2
        text: Right moves right.
  - id: R2
    text: Score increases.
"""


def test_ref_list_normalizes_values():
    assert requirements.ref_list(None) == []
    assert requirements.ref_list("R1") == ["R1"]
    assert requirements.ref_list("R1, S1") == ["R1", "S1"]
    assert requirements.ref_list(["R1", " ", "S1"]) == ["R1", "S1"]
    assert requirements.ref_list(["R1", "R1"]) == ["R1", "R1"]


def test_load_requirements_absent_is_empty(tmp_path):
    assert requirements.load_requirements(tmp_path / "none.yaml") == []


def test_load_requirements_valid(tmp_path):
    path = _write(tmp_path / "requirements.yaml", REQ_YAML)
    reqs = requirements.load_requirements(path)
    assert [r.id for r in reqs] == ["R1", "R2"]
    assert reqs[0].text == "Player moves."
    assert [s.id for s in reqs[0].scenarios] == ["S1", "S2"]
    assert reqs[0].scenarios[1].text == "Right moves right."
    assert reqs[1].scenarios == []


def test_load_requirements_comment_only(tmp_path):
    path = _write(tmp_path / "requirements.yaml", "# nothing here\n")
    assert requirements.load_requirements(path) == []


@pytest.mark.parametrize("text,match", [
    ("[not: valid", "invalid YAML"),
    ("just a string", "mapping at top level"),
    ("requirements: nope", "must be a list"),
    ("requirements:\n  - nope\n", "must be a mapping"),
    ("requirements:\n  - text: no id\n", "non-empty string 'id'"),
    ("requirements:\n  - id: R1\n    text: 42\n", "'text' must be a string"),
    ("requirements:\n  - id: R1\n    scenarios: nope\n", "'scenarios' must be a list"),
    ("requirements:\n  - id: R1\n    scenarios:\n      - text: no id\n",
     "non-empty string 'id'"),
    ("requirements:\n  - id: R1\n  - id: R1\n", "duplicate id 'R1'"),
    ("requirements:\n  - id: R1\n    scenarios:\n      - id: S1\n"
     "  - id: S2\n    scenarios:\n      - id: S1\n", "duplicate id 'S1'"),
])
def test_load_requirements_rejects_malformed(tmp_path, text, match):
    path = _write(tmp_path / "requirements.yaml", text)
    with pytest.raises(RequirementError, match=match):
        requirements.load_requirements(path)


def test_validate_links_fully_covered(tmp_path):
    reqs = requirements.load_requirements(
        _write(tmp_path / "requirements.yaml", REQ_YAML))
    tests_path = _write(tmp_path / "tests.yaml", """tests:
  - name: move_left
    requirement: R1
    scenario: S1
  - name: move_right
    covers: [S2]
  - name: score
    covers: [R2]
""")
    errors, warnings = requirements.validate_links(reqs, tests_path)
    assert errors == []
    assert warnings == []


def test_validate_links_unknown_refs(tmp_path):
    reqs = requirements.load_requirements(
        _write(tmp_path / "requirements.yaml", REQ_YAML))
    tests_path = _write(tmp_path / "tests.yaml", """tests:
  - name: a
    requirement: R9
  - name: b
    scenario: S9
  - name: c
    covers: [ZZ]
""")
    errors, warnings = requirements.validate_links(reqs, tests_path)
    joined = "\n".join(errors)
    assert "unknown requirement 'R9'" in joined
    assert "unknown scenario 'S9'" in joined
    assert "unknown requirement/scenario 'ZZ'" in joined
    assert len(errors) == 3


def test_validate_links_requires_registry_when_links_exist(tmp_path):
    tests_path = _write(tmp_path / "tests.yaml", """tests:
  - name: a
    requirement: R1
""")
    errors, warnings = requirements.validate_links([], tests_path)
    joined = "\n".join(errors)
    assert "spec/requirements.yaml is missing or empty" in joined


def test_validate_links_uncovered_requirement_and_scenarios(tmp_path):
    reqs = requirements.load_requirements(
        _write(tmp_path / "requirements.yaml", REQ_YAML))
    tests_path = _write(tmp_path / "tests.yaml", """tests:
  - name: move_left
    scenario: S1
""")
    errors, warnings = requirements.validate_links(reqs, tests_path)
    assert errors == []
    joined = "\n".join(warnings)
    assert "scenario 'S2' (R1) has no linked test" in joined
    assert "requirement 'R2' has no linked test" in joined
    assert "requirement 'R1' has no linked test" not in joined


def test_validate_links_direct_requirement_cover_still_warns_scenarios(tmp_path):
    reqs = requirements.load_requirements(
        _write(tmp_path / "requirements.yaml", REQ_YAML))
    tests_path = _write(tmp_path / "tests.yaml", """tests:
  - name: move
    requirement: R1
  - name: score
    requirement: R2
""")
    _, warnings = requirements.validate_links(reqs, tests_path)
    assert set(warnings) == {
        "scenario 'S1' (R1) has no linked test",
        "scenario 'S2' (R1) has no linked test",
    }


def test_validate_links_missing_tests_marks_all_uncovered(tmp_path):
    reqs = requirements.load_requirements(
        _write(tmp_path / "requirements.yaml", REQ_YAML))
    errors, warnings = requirements.validate_links(reqs, tmp_path / "tests.yaml")
    assert errors == []
    joined = "\n".join(warnings)
    assert "requirement 'R1' has no linked test" in joined
    assert "requirement 'R2' has no linked test" in joined


def test_validate_links_invalid_tests_yaml(tmp_path):
    reqs = requirements.load_requirements(
        _write(tmp_path / "requirements.yaml", REQ_YAML))
    tests_path = _write(tmp_path / "tests.yaml", "[bad")
    errors, warnings = requirements.validate_links(reqs, tests_path)
    assert any("tests.yaml: invalid YAML" in e for e in errors)
    assert warnings == []


def test_testcase_parses_traceability_tags():
    test = TestCase.from_dict({
        "name": "demo",
        "requirement": "R1",
        "scenario": ["S1", "S2"],
        "covers": "R2, S1",
    })
    assert test.requirement_ids == ["R1"]
    assert test.scenario_ids == ["S1", "S2"]
    assert test.covers == ["R2", "S1"]
    assert test.refs() == ["R1", "S1", "S2", "R2"]


def test_print_results_shows_refs(capsys):
    print_results([TestResult("live:demo", True, ["ok"], ["R1", "S1"])])
    out = capsys.readouterr().out
    assert "live:demo [R1, S1]" in out


def _write_check_project(tmp_path: Path, tests_text: str, req_text: str) -> None:
    _write(tmp_path / "c64devk.yaml",
           "project:\n  name: ReqCheck\n  output: req.prg\n")
    _write(tmp_path / "spec" / "sprites.yaml",
           "sprites:\n  - name: player\n    index: 0\n")
    _write(tmp_path / "spec" / "behaviors.yaml", "behaviors: []\n")
    _write(tmp_path / "spec" / "tests.yaml", tests_text)
    _write(tmp_path / "spec" / "requirements.yaml", req_text)


def test_cli_check_requirements_covered_passes(tmp_path):
    _write_check_project(
        tmp_path,
        "tests:\n  - name: demo\n    requirement: R1\n    scenario: S1\n",
        "requirements:\n  - id: R1\n    text: Demo.\n"
        "    scenarios:\n      - id: S1\n        text: Case.\n",
    )
    out = _run("check", "-p", str(tmp_path))
    assert out.returncode == 0, out.stdout + out.stderr
    assert "Requirements: 1 defined, 1 scenario(s)" in out.stdout


def test_cli_check_reports_uncovered_and_unknown_refs(tmp_path):
    _write_check_project(
        tmp_path,
        "tests:\n  - name: demo\n    requirement: R9\n",
        "requirements:\n  - id: R1\n    text: Demo.\n",
    )
    out = _run("check", "-p", str(tmp_path))
    assert out.returncode == 1
    assert "unknown requirement 'R9'" in out.stdout
    assert "requirement 'R1' has no linked test" in out.stdout

    _write_check_project(
        tmp_path,
        "tests:\n  - name: demo\n",
        "requirements:\n  - id: R1\n    text: Demo.\n",
    )
    out = _run("check", "-p", str(tmp_path))
    assert out.returncode == 0
    assert "requirement 'R1' has no linked test" in out.stdout
