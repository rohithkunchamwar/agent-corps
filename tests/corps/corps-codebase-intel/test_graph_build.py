"""Tests for graph_build.py, and an end-to-end check that graph_query.py reads what real Graphify writes.

The end-to-end tests run both scripts with `uv run`, so graph_build.py's PEP 723 dependency (Graphify)
is installed into uv's cache on first use. They skip when `uv` is absent or offline. They pin the
contract graph_query.py depends on: node ids, labels, `source_file`, `source_location`, and edges with
`relation` pointing from the user to the used.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "skills/corps/corps-codebase-intel/scripts"
_SPEC = importlib.util.spec_from_file_location("corps_graph_build", SCRIPTS / "graph_build.py")
assert _SPEC is not None and _SPEC.loader is not None
gb = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_graph_build"] = gb
_SPEC.loader.exec_module(gb)

OFFLINE = re.compile(r"Failed to (?:fetch|download|resolve)|No solution found|network|dns error|offline", re.I)

SAMPLE = {
    "src/app/base.py": (
        "from abc import ABC, abstractmethod\n\n\n"
        "class Repository(ABC):\n    @abstractmethod\n    def get(self, key): ...\n\n\n"
        "class UserRepo(Repository):\n    def get(self, key):\n        return {'id': key}\n\n\n"
        "def format_name(user):\n    return user['id'].title()\n"
    ),
    "src/app/service.py": (
        "from app.base import UserRepo, format_name\n\n\n"
        "def greet(key):\n    repo = UserRepo()\n    return 'Hi ' + format_name(repo.get(key))\n"
    ),
    "src/app/web.ts": 'import { greetUser } from "./client";\nexport function Page() { return greetUser("a"); }\n',
    "src/app/client.ts": "export function greetUser(k: string) { return k; }\n",
    "tests/test_service.py": "from app.service import greet\n\n\ndef test_greet():\n    assert greet('bo') == 'Hi Bo'\n",
}


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.email=t@example.com", "-c", "user.name=t", *args],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def sample(tmp_path: Path) -> Path:
    root = tmp_path / "sample"
    for rel, text in SAMPLE.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")
    return root


def test_git_state_outside_a_repository(tmp_path):
    assert gb.git_state(tmp_path, tmp_path / "graphify-out") == {
        "commit": None,
        "uncommitted_changes": None,
        "gitignored": None,
    }


def test_git_state_ignores_the_graph_folder_itself(sample):
    out = sample / "graphify-out"
    out.mkdir()
    (out / "graph.json").write_text("{}", encoding="utf-8")
    state = gb.git_state(sample, out)
    assert state["commit"] and state["uncommitted_changes"] is False and state["gitignored"] is False
    (sample / ".gitignore").write_text("graphify-out/\n", encoding="utf-8")
    assert gb.git_state(sample, out)["gitignored"] is True


def test_summarize(tmp_path):
    graph = tmp_path / "graph.json"
    graph.write_text(
        json.dumps(
            {
                "graph": {"graphify_version": "9.9"},
                "nodes": [
                    {"id": "a", "source_file": "x.py", "source_location": "L1"},
                    {"id": "b", "source_file": "x.py", "source_location": "L2"},
                    {"id": "d", "source_file": "CLAUDE.md", "source_location": "L1"},
                    {"id": "e", "source_file": "node:fs"},
                    {"id": "c"},
                ],
                "links": [{"source": "a", "target": "b"}],
            }
        ),
        encoding="utf-8",
    )
    assert gb.summarize(graph) == {"graphify_version": "9.9", "nodes": 5, "edges": 1, "files": 2, "code_files": 1}


def test_bad_root(tmp_path):
    assert gb.main(["--root", str(tmp_path / "missing")]) == 1


def _uv(*args: str) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        ["uv", "run", "-q", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONUTF8": "1", "GRAPHIFY_NO_TIPS": "1"},
    )
    if proc.returncode != 0 and not proc.stdout and OFFLINE.search(proc.stderr):
        pytest.skip(f"uv could not install script dependencies: {proc.stderr.strip()[:200]}")
    return proc


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is not installed")
def test_build_and_query_a_real_graph(sample):
    built = _uv(str(SCRIPTS / "graph_build.py"), "--root", str(sample))
    assert built.returncode == 0, built.stderr
    info = json.loads(built.stdout)
    assert info["files"] == 5 and info["code_files"] == 5 and info["nodes"] > 5
    assert info["commit"] and info["gitignored"] is False and info["uncommitted_changes"] is False
    assert Path(info["graph"]).is_file()

    def query(*argv: str) -> dict:
        proc = _uv(str(SCRIPTS / "graph_query.py"), "--graph", info["graph"], *argv)
        assert proc.returncode == 0, proc.stderr
        return json.loads(proc.stdout)

    (match,) = query("callers", "format_name")["matches"]
    assert match["file"] == "src/app/base.py" and match["line"] == 14
    assert any(c["name"] == "greet" and c["at"] == "src/app/service.py:6" for c in match["callers"])

    (base,) = query("implementations", "Repository")["matches"]
    assert [i["name"] for i in base["implementations"]] == ["UserRepo"]

    tests = query("affected-tests", "src/app/base.py")
    assert [t["file"] for t in tests["tests"]] == ["tests/test_service.py"]
    assert "test_greet" in tests["tests"][0]["tests"]

    assert query("stats")["test_files"] == 1

    again = _uv(str(SCRIPTS / "graph_build.py"), "--root", str(sample))
    assert again.returncode == 0 and json.loads(again.stdout)["unchanged"] is True
