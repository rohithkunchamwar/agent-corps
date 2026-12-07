"""Tests for profile_status.py: stamping profile files and finding claims whose cited files changed."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-codebase-intel/scripts/profile_status.py"
sys.path.insert(0, str(SCRIPT.parent))  # the script imports its vendored frontmatter.py
_SPEC = importlib.util.spec_from_file_location("corps_profile_status", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
ps = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_profile_status"] = ps
_SPEC.loader.exec_module(ps)


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.email=t@example.com", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def write(base: Path, rel: str, text: str) -> Path:
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


PROFILE = """---
title: Reuse catalog
---

- `format_name` in `src/app/base.py:14` formats names.
- The client lives in [client](src/app/client.ts#L1-L9).
- Settings live in `package.json`; `workflow.x` is a config key, `src/<feature>/` a placeholder.
- Components are under `src/ui/`.
- See https://example.com and `./src/app/base.py`.
- Lines `src/app/base.py:3,6` and `src/app/base.py:L2-L4`; the graph `graphify-out/graph.json` is not a claim.
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    write(root, "src/app/base.py", "def format_name(): ...\n")
    write(root, "src/app/client.ts", "export {}\n")
    write(root, "src/ui/button.tsx", "export {}\n")
    write(root, "package.json", "{}\n")
    write(root, ".gitignore", "profile/\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")
    write(root, "profile/reuse-catalog.md", PROFILE)
    return root


def run(capsys, root: Path, *argv: str) -> dict:
    assert ps.main(["--root", str(root), *argv]) == 0
    return json.loads(capsys.readouterr().out)


def test_citations_keep_paths_and_drop_placeholders(repo):
    body = PROFILE.split("---\n", 2)[2]
    assert ps.citations(body, repo) == ["src/app/base.py", "package.json", "src/ui/", "src/app/client.ts"]


def test_stamp_then_check_fresh(capsys, repo):
    out = run(capsys, repo, "stamp", str(repo / "profile/reuse-catalog.md"))
    head = git(repo, "rev-parse", "HEAD")
    assert out["stamped"][0]["commit"] == head
    text = (repo / "profile/reuse-catalog.md").read_text(encoding="utf-8")
    assert text.startswith(f"---\ntitle: Reuse catalog\ncommit: {head}\nbuilt: ")
    assert text.endswith(PROFILE.split("---\n", 2)[2])
    result = run(capsys, repo, "check", str(repo / "profile"))
    assert result["fresh"] is True
    (entry,) = result["files"]
    assert entry["citations"] == 4 and entry["commits_behind"] == 0 and entry["stale"] is False


def test_check_reports_changed_folder_and_missing_paths(capsys, repo):
    run(capsys, repo, "stamp", str(repo / "profile/reuse-catalog.md"))
    write(repo, "src/app/base.py", "def format_name(user): ...\n")
    write(repo, "src/ui/card.tsx", "export {}\n")
    git(repo, "rm", "-q", "src/app/client.ts")
    git(repo, "commit", "-qam", "change")
    write(repo, "package.json", '{"name": "x"}\n')  # uncommitted edits count too
    (entry,) = run(capsys, repo, "check", str(repo / "profile"))["files"]
    assert entry["commits_behind"] == 1
    assert entry["stale"] is True
    assert entry["changed"] == ["src/app/base.py", "package.json", "src/ui/"]
    assert entry["missing"] == ["src/app/client.ts"]


def test_unstamped_or_unknown_commit_is_stale(capsys, repo):
    write(repo, "profile/patterns.md", "---\ntitle: Patterns\ncommit: deadbeef\n---\nUses `src/app/base.py`.\n")
    files = {f["file"]: f for f in run(capsys, repo, "check", str(repo / "profile"))["files"]}
    assert files["patterns.md"]["commit_known"] is False and files["patterns.md"]["stale"] is True
    assert files["patterns.md"]["changed"] == ["src/app/base.py"]
    assert files["reuse-catalog.md"]["commit"] is None and files["reuse-catalog.md"]["stale"] is True
    assert files["reuse-catalog.md"]["changed"] == ["src/app/base.py", "package.json", "src/ui/", "src/app/client.ts"]


def test_stamp_file_without_frontmatter(capsys, repo):
    path = write(repo, "profile/hotspots.md", "# Hotspots\n")
    run(capsys, repo, "stamp", str(path))
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\ncommit: ") and text.endswith("---\n\n# Hotspots\n")


def test_errors_exit_non_zero(tmp_path, repo):
    assert ps.main(["--root", str(tmp_path), "check", str(tmp_path)]) == 1  # not a git repository
    assert ps.main(["--root", str(repo), "stamp", str(repo / "profile/none.md")]) == 1
    assert ps.main(["--root", str(repo), "check", str(repo / "nowhere")]) == 1
