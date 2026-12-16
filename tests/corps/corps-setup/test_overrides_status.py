"""Tests for overrides_status.py: which Agent Corps overrides a project's `_bmad/custom/` holds."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-setup/scripts/overrides_status.py"
_SPEC = importlib.util.spec_from_file_location("corps_overrides_status", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
ov = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_overrides_status"] = ov
_SPEC.loader.exec_module(ov)

BUILD = ov.OVERRIDES[0]


def _project(tmp_path: Path) -> Path:
    (tmp_path / "_bmad" / "custom").mkdir(parents=True)
    return tmp_path


def _write(project: Path, name: str, facts: list[str]) -> Path:
    path = project / "_bmad" / "custom" / name
    path.write_text("[workflow]\npersistent_facts = " + json.dumps(facts) + "\n", encoding="utf-8")
    return path


def test_every_override_is_marked_with_its_id():
    ids = [o["id"] for o in ov.OVERRIDES]
    assert len(ids) == len(set(ids))
    assert all(o["value"].startswith(f"Agent Corps ({o['id']}):") for o in ov.OVERRIDES)


def test_missing_when_no_override_file(tmp_path):
    result = ov.cmd_check(_project(tmp_path))
    assert result["ready"] is False
    assert result["overrides"][0] == {
        "id": "uncommitted",
        "skill": "bmad-build",
        "key": "workflow.persistent_facts",
        "status": "missing",
        "scope": None,
        "file": None,
    }


def test_present_in_the_team_file_beside_other_facts(tmp_path):
    project = _project(tmp_path)
    path = _write(project, "bmad-build.toml", ["Use pnpm.", BUILD["value"]])
    result = ov.cmd_check(project)
    assert result["ready"] is True
    assert result["overrides"][0] == {
        "id": "uncommitted",
        "skill": "bmad-build",
        "key": "workflow.persistent_facts",
        "status": "present",
        "scope": "team",
        "file": str(path),
    }


def test_present_in_the_personal_file(tmp_path):
    project = _project(tmp_path)
    _write(project, "bmad-build.toml", ["Use pnpm."])
    _write(project, "bmad-build.user.toml", [BUILD["value"]])
    row = ov.cmd_check(project)["overrides"][0]
    assert row["status"] == "present" and row["scope"] == "personal"


def test_an_older_corps_entry_is_changed_not_present(tmp_path):
    project = _project(tmp_path)
    _write(project, "bmad-build.toml", ["Agent Corps (uncommitted): never commit."])
    result = ov.cmd_check(project)
    assert result["ready"] is False
    assert result["overrides"][0]["status"] == "changed" and result["overrides"][0]["scope"] == "team"


def test_another_skill_file_does_not_count(tmp_path):
    project = _project(tmp_path)
    _write(project, "bmad-build-auto.toml", [BUILD["value"]])
    assert ov.cmd_check(project)["overrides"][0]["status"] == "missing"


def test_no_bmad_folder_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="no _bmad/"):
        ov.cmd_check(tmp_path)


def test_show_gives_toml_that_parses_to_the_expected_entry():
    shown = ov.cmd_show()["overrides"][0]
    assert shown["file"] == "_bmad/custom/bmad-build.toml" and shown["why"]
    assert tomllib.loads(shown["toml"]) == {"workflow": {"persistent_facts": [BUILD["value"]]}}


def test_cli_exit_codes_and_json(tmp_path):
    project = _project(tmp_path)
    ok = subprocess.run(
        [sys.executable, str(SCRIPT), "check", "--project-root", str(project)], capture_output=True, text=True
    )
    assert ok.returncode == 0 and json.loads(ok.stdout)["ready"] is False
    (project / "_bmad" / "custom" / "bmad-build.toml").write_text("[workflow\n", encoding="utf-8")
    bad = subprocess.run(
        [sys.executable, str(SCRIPT), "check", "--project-root", str(project)], capture_output=True, text=True
    )
    assert bad.returncode == 1 and "not valid TOML" in json.loads(bad.stdout)["error"]
