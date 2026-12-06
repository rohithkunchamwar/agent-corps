"""Tests for house_rules_scan.py: which files count as house rules, their scope, imports, stamp and check."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-codebase-intel/scripts/house_rules_scan.py"
sys.path.insert(0, str(SCRIPT.parent))  # the script imports its vendored frontmatter.py
_SPEC = importlib.util.spec_from_file_location("corps_house_rules_scan", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
hr = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_house_rules_scan"] = hr
_SPEC.loader.exec_module(hr)


def write(base: Path, rel: str, text: str) -> None:
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def project(tmp_path: Path) -> tuple[Path, Path]:
    root, home = tmp_path / "proj", tmp_path / "home"
    write(
        root,
        "CLAUDE.md",
        "# Rules\nUse Vitest.\nSee @docs/testing.md, not `@docs/inline.md`.\n```\n@docs/fenced.md\n```\n",
    )
    write(root, "docs/testing.md", "Use factories. Also @nested.md\n")
    write(root, "docs/nested.md", "Back to @../CLAUDE.md\n")
    write(root, "docs/inline.md", "never imported\n")
    write(root, "docs/fenced.md", "never imported\n")
    write(root, "CLAUDE.local.md", "My local note.\n")
    write(root, ".claude/rules/api.md", "---\npaths:\n  - src/api/**\n---\nNo DB calls in handlers.\n")
    write(root, ".claude/settings.json", "{}\n")
    write(root, ".claude/skills/my-review/SKILL.md", "---\nname: my-review\ndescription: Reviews code.\n---\n")
    write(root, ".claude/agents/tester.md", "---\nname: tester\ndescription: Writes tests.\n---\n")
    write(root, ".github/copilot-instructions.md", "Use Jest.\n")
    write(root, ".github/instructions/react.instructions.md", '---\napplyTo: "src/**/*.tsx"\n---\nHooks only.\n')
    write(root, ".github/workflows/ci.yml", "on: push\n")
    write(
        root, ".cursor/rules/api.mdc", "---\ndescription: API\nglobs: src/api/**/*.ts\nalwaysApply: false\n---\nzod\n"
    )
    write(root, ".cursor/rules/broken.mdc", "---\nglobs: *.ts\n---\nx\n")
    write(root, "packages/web/.cursor/rules/ui.mdc", "---\nalwaysApply: true\n---\nTailwind only.\n")
    write(root, "src/api/AGENTS.md", "API layer rules.\n")
    write(root, "GEMINI.md", "Gemini rules.\n")
    write(root, ".agents/rules/style.md", "Antigravity style.\n")
    write(root, ".agent/workflows/release.md", "Release steps.\n")
    write(root, ".windsurfrules", "w\n")
    write(root, ".clinerules/a.md", "c\n")
    write(root, ".junie/guidelines.md", "j\n")
    write(root, ".kiro/steering/tech.md", "---\ninclusion: always\n---\nk\n")
    write(root, ".editorconfig", "root = true\n")
    write(root, "pyproject.toml", "[tool.ruff]\n")
    write(root, "docs/adr/0001.md", "Use Postgres.\n")
    write(root, "_bmad/custom/corps-intake.toml", "[workflow]\n")
    write(root, "node_modules/pkg/CLAUDE.md", "vendored\n")
    write(root, "build/AGENTS.md", "generated\n")
    write(root, "src/app.py", "print()\n")
    write(home, ".claude/CLAUDE.md", "Global: no --no-verify.\n")
    write(home, ".claude/skills/foo/SKILL.md", "---\nname: foo\ndescription: Foo.\n---\n")
    write(home, ".claude/projects/x/CLAUDE.md", "transcript folder, not a rule\n")
    write(home, ".gemini/GEMINI.md", "Gemini global.\n")
    write(home, ".codex/AGENTS.md", "Codex global.\n")
    return root, home


def by_path(entries: list[dict]) -> dict[str, dict]:
    return {e["path"]: e for e in entries}


def test_scan_finds_every_tool_and_skips_build_and_dependency_folders(project):
    root, home = project
    found = by_path(hr.scan(root, home, []))
    expected = {
        "CLAUDE.md": ("claude", "instructions", False),
        "CLAUDE.local.md": ("claude", "instructions", True),
        ".claude/rules/api.md": ("claude", "rules", False),
        ".claude/settings.json": ("claude", "settings", False),
        ".claude/skills/my-review/SKILL.md": ("claude", "skill", False),
        ".claude/agents/tester.md": ("claude", "agent", False),
        ".github/copilot-instructions.md": ("copilot", "instructions", False),
        ".github/instructions/react.instructions.md": ("copilot", "rules", False),
        ".github/workflows/ci.yml": ("tooling", "enforced", False),
        ".cursor/rules/api.mdc": ("cursor", "rules", False),
        "packages/web/.cursor/rules/ui.mdc": ("cursor", "rules", False),
        "src/api/AGENTS.md": ("agents-md", "instructions", False),
        "GEMINI.md": ("gemini", "instructions", False),
        ".agents/rules/style.md": ("antigravity", "rules", False),
        ".agent/workflows/release.md": ("antigravity", "workflow", False),
        ".windsurfrules": ("windsurf", "instructions", False),
        ".clinerules/a.md": ("cline", "rules", False),
        ".junie/guidelines.md": ("junie", "instructions", False),
        ".kiro/steering/tech.md": ("kiro", "rules", False),
        ".editorconfig": ("tooling", "enforced", False),
        "pyproject.toml": ("tooling", "enforced", False),
        "~/.claude/CLAUDE.md": ("claude", "instructions", True),
        "~/.claude/skills/foo/SKILL.md": ("claude", "skill", True),
        "~/.gemini/GEMINI.md": ("gemini", "instructions", True),
        "~/.codex/AGENTS.md": ("codex", "instructions", True),
    }
    for path, (tool, kind, personal) in expected.items():
        assert path in found, path
        assert (found[path]["tool"], found[path]["kind"], found[path]["personal"]) == (tool, kind, personal), path
    for absent in (
        "node_modules/pkg/CLAUDE.md",
        "build/AGENTS.md",
        "src/app.py",
        "docs/adr/0001.md",
        "_bmad/custom/corps-intake.toml",
        "~/.claude/projects/x/CLAUDE.md",
    ):
        assert absent not in found, absent


def test_scopes_from_nesting_and_frontmatter(project):
    root, home = project
    found = by_path(hr.scan(root, home, []))
    assert found["src/api/AGENTS.md"]["scope"] == {"applies_to": "src/api/**"}
    assert found["CLAUDE.md"]["scope"] is None
    assert found[".claude/rules/api.md"]["scope"] == {"paths": ["src/api/**"]}
    assert found[".github/instructions/react.instructions.md"]["scope"] == {"applyTo": "src/**/*.tsx"}
    assert found[".cursor/rules/api.mdc"]["scope"] == {"globs": "src/api/**/*.ts", "alwaysApply": "false"}
    assert found[".cursor/rules/api.mdc"]["description"] == "API"
    assert found["packages/web/.cursor/rules/ui.mdc"]["scope"] == {"alwaysApply": "true"}
    assert found[".kiro/steering/tech.md"]["scope"] == {"inclusion": "always"}
    assert found[".claude/skills/my-review/SKILL.md"]["name"] == "my-review"
    assert found[".claude/skills/my-review/SKILL.md"]["description"] == "Reviews code."


def test_unparseable_frontmatter_is_reported_not_fatal(project):
    root, home = project
    broken = by_path(hr.scan(root, home, []))[".cursor/rules/broken.mdc"]
    assert broken["scope"] is None and "frontmatter_error" in broken


def test_claude_imports_are_followed_once_outside_code(project):
    root, home = project
    found = by_path(hr.scan(root, home, []))
    assert found["docs/testing.md"]["kind"] == "import"
    assert found["docs/testing.md"]["imported_by"] == ["CLAUDE.md"]
    assert found["docs/nested.md"]["imported_by"] == ["docs/testing.md"]
    assert found["CLAUDE.md"]["imported_by"] == ["docs/nested.md"]
    assert "docs/inline.md" not in found and "docs/fenced.md" not in found


def test_import_of_home_file_is_personal(tmp_path):
    root, home = tmp_path / "p", tmp_path / "h"
    write(root, "CLAUDE.md", "Shared rules live in @~/team/rules.md\n")
    write(home, "team/rules.md", "personal copy\n")
    found = by_path(hr.scan(root, home, []))
    assert found["~/team/rules.md"]["personal"] is True
    assert found["~/team/rules.md"]["imported_by"] == ["CLAUDE.md"]


def test_extra_globs(project):
    root, home = project
    found = by_path(hr.scan(root, home, ["docs/adr/*.md"]))
    assert found["docs/adr/0001.md"]["tool"] == "custom"


def test_no_home(project):
    root, _ = project
    assert not any(e["path"].startswith("~/") for e in hr.scan(root, None, []))


def test_imports_in_ignores_code_and_emails():
    text = "Read @a/b.md and @./c.txt.\nMail me at me@example.com.\n`@x.md` inline\n```\n@y.md\n```\n@~/z.md"
    assert hr.imports_in(text) == ["a/b.md", "./c.txt", "~/z.md"]


def run(capsys, argv: list[str]) -> dict:
    assert hr.main(argv) == 0
    return json.loads(capsys.readouterr().out)


def test_scan_command_counts(capsys, project):
    root, home = project
    out = run(capsys, ["--root", str(root), "--home", str(home), "scan"])
    assert out["counts"]["claude"] >= 6
    assert out["personal"] == 5  # CLAUDE.local.md and four home files


def test_stamp_then_check_tracks_changes(capsys, project, tmp_path):
    root, home = project
    rules = tmp_path / "profile/house-rules.md"
    write(rules.parent, rules.name, "---\ntitle: House rules\n---\n\n# House rules\n")
    base = ["--root", str(root), "--home", str(home)]
    stamped = run(capsys, [*base, "stamp", str(rules), "--set", "project"])
    assert stamped["sources"] == sum(1 for e in hr.scan(root, home, []) if not e["personal"])
    text = rules.read_text(encoding="utf-8")
    assert text.startswith("---\ntitle: House rules\nsource_set: project\n")
    assert text.endswith("---\n\n# House rules\n")
    assert run(capsys, [*base, "check", str(rules)])["fresh"] is True

    write(root, "CLAUDE.md", "changed\n")
    (root / ".editorconfig").unlink()
    write(root, ".roorules", "new\n")
    write(home, ".claude/CLAUDE.md", "personal change is not in the project set\n")
    out = run(capsys, [*base, "check", str(rules)])
    assert out["fresh"] is False
    assert out["changed"] == ["CLAUDE.md"]
    # The rewritten CLAUDE.md no longer imports docs/testing.md, so its import chain drops out too.
    assert out["removed"] == [".editorconfig", "docs/nested.md", "docs/testing.md"]
    assert ".roorules" in out["added"]


def test_personal_set_and_file_without_frontmatter(capsys, project, tmp_path):
    root, home = project
    personal = tmp_path / "profile/house-rules.personal.md"
    write(personal.parent, personal.name, "# Mine\n")
    base = ["--root", str(root), "--home", str(home)]
    assert run(capsys, [*base, "stamp", str(personal), "--set", "personal"])["sources"] == 5
    text = personal.read_text(encoding="utf-8")
    assert text.startswith("---\nsource_set: personal\n") and text.endswith("---\n\n# Mine\n")
    write(home, ".claude/CLAUDE.md", "edited\n")
    assert run(capsys, [*base, "check", str(personal)])["changed"] == ["~/.claude/CLAUDE.md"]


def test_check_missing_file(capsys, project, tmp_path):
    root, home = project
    out = run(capsys, ["--root", str(root), "--home", str(home), "check", str(tmp_path / "none.md")])
    assert out == {"file": str(tmp_path / "none.md"), "fresh": False, "reason": "missing"}


def test_bad_root(tmp_path):
    assert hr.main(["--root", str(tmp_path / "missing"), "scan"]) == 1
