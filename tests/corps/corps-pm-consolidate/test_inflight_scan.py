"""Tests for inflight_scan.py: overlap with other features, unmerged branches, and the PR lookup."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-pm-consolidate/scripts/inflight_scan.py"
sys.path.insert(0, str(SCRIPT.parent))  # the script imports its vendored frontmatter.py
_SPEC = importlib.util.spec_from_file_location("corps_inflight_scan", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
fs = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_inflight_scan"] = fs
_SPEC.loader.exec_module(fs)


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), "-c", "user.email=t@example.com", "-c", "user.name=Tess", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def write(base: Path, rel: str, text: str) -> None:
    path = base / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def impact(features: Path, slug: str, touchpoints: list[str], names: list[str], extra: str = "") -> None:
    def flow(items: list[str]) -> str:
        return "[" + ", ".join(f'"{i}"' for i in items) + "]"

    fm = f"---\ntitle: x\ntouchpoints: {flow(touchpoints)}\nfeatures: {flow(names)}\n{extra}---\nbody\n"
    write(features, f"{slug}/pm/product-impact.md", fm)


@pytest.mark.parametrize(
    ("path", "touchpoint", "hit"),
    [
        ("src/cart/total.py", "src/cart", True),
        ("src/cart", "src/cart/total.py", True),
        ("src/cart/total.py", "src/cart/total.py", True),
        ("src/carts/x.py", "src/cart", False),
        ("src/cart/total.py", "**/*.py", True),
        ("src/cart/total.ts", "src/**/*.py", False),
        ("./src/cart/", "src/cart", True),
        ("", "src", False),
    ],
)
def test_touches(path, touchpoint, hit):
    assert fs.touches(path, touchpoint) is hit


def test_features_overlap_by_path_or_name(tmp_path):
    features = tmp_path / "features"
    impact(features, "checkout", ["src/cart/total.py", "src/pay"], ["Payments"])
    impact(features, "search", ["src/search"], ["Search"])
    impact(features, "promo", ["docs"], ["Cart"])
    write(features, "promo/pm/approval.md", "---\nstate: approved\n---\n")
    write(features, "empty-one/intake/notes/a.md", "x")
    impact(features, "mine", ["src/cart"], ["Cart"])
    found = {f["feature"]: f for f in fs.scan_features(features, "mine", ["src/cart"], ["cart"])}
    assert "mine" not in found
    assert found["checkout"]["overlaps"] and found["checkout"]["shared_touchpoints"] == [
        "src/cart",
        "src/cart/total.py",
    ]
    assert found["promo"]["overlaps"] and found["promo"]["shared_features"] == ["Cart"]
    assert found["promo"]["approval"] == "approved"
    assert not found["search"]["overlaps"]
    assert found["empty-one"]["has_impact"] is False and found["empty-one"]["overlaps"] is None


def test_unreadable_impact_is_reported(tmp_path):
    features = tmp_path / "features"
    write(features, "bad/pm/product-impact.md", "---\ntouchpoints: [unclosed\n---\n")
    (entry,) = fs.scan_features(features, "mine", ["src"], [])
    assert "unreadable frontmatter" in entry["error"] and entry["overlaps"] is None


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    write(root, "src/cart/total.py", "x = 1\n")
    write(root, "src/search/index.py", "y = 1\n")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "init")
    git(root, "checkout", "-qb", "feature/discounts")
    write(root, "src/cart/total.py", "x = 2\n")
    git(root, "commit", "-qam", "discounts")
    git(root, "checkout", "-q", "main")
    git(root, "checkout", "-qb", "feature/search")
    write(root, "src/search/index.py", "y = 2\n")
    git(root, "commit", "-qam", "search")
    git(root, "checkout", "-q", "main")
    git(root, "checkout", "-qb", "merged")
    git(root, "checkout", "-q", "main")
    return root


def run(capsys, *argv: str) -> dict:
    assert fs.main(list(argv)) == 0
    return json.loads(capsys.readouterr().out)


def test_branches_overlap_and_merged_ones_are_skipped(capsys, repo, tmp_path):
    out = run(
        capsys,
        "--root",
        str(repo),
        "--features",
        str(tmp_path / "none"),
        "--feature",
        "mine",
        "--touch",
        "src/cart",
        "--no-prs",
    )
    assert out["base"] == "main"
    branches = {b["branch"]: b for b in out["branches"]}
    assert set(branches) == {"feature/discounts", "feature/search"}
    assert branches["feature/discounts"]["overlap"] == ["src/cart/total.py"]
    assert branches["feature/discounts"]["author"] == "Tess"
    assert branches["feature/search"]["overlap"] == []
    assert out["overlapping"] == {
        "features": [],
        "unknown": [],
        "branches": ["feature/discounts"],
        "working_tree": [],
        "prs": [],
    }
    assert out["prs"] is None and out["prs_reason"] == "skipped"


def test_uncommitted_changes_are_compared(capsys, repo, tmp_path):
    write(repo, "src/cart/total.py", "x = 3\n")
    write(repo, "src/cart/new_helper.py", "z = 1\n")
    write(repo, "README.md", "hi\n")
    out = run(
        capsys, "--root", str(repo), "--features", str(tmp_path), "--feature", "x", "--touch", "src/cart", "--no-prs"
    )
    assert out["working_tree"] == {"changed_files": 3, "overlap": ["src/cart/new_helper.py", "src/cart/total.py"]}
    assert out["overlapping"]["working_tree"] == ["src/cart/new_helper.py", "src/cart/total.py"]


def test_since_days_drops_idle_branches(capsys, repo, tmp_path):
    out = run(
        capsys, "--root", str(repo), "--features", str(tmp_path), "--feature", "x", "--since-days", "-1", "--no-prs"
    )
    assert out["branches"] == []


def test_not_a_repository_and_missing_base(capsys, repo, tmp_path):
    plain = tmp_path / "plain"
    plain.mkdir()
    out = run(capsys, "--root", str(plain), "--features", str(tmp_path / "f"), "--feature", "x", "--no-prs")
    assert out["branches"] is None and out["branches_reason"] == "not a git repository"
    out = run(capsys, "--root", str(repo), "--features", str(tmp_path), "--feature", "x", "--base", "nope", "--no-prs")
    assert out["branches"] is None and "nope" in out["branches_reason"]


def test_pr_lookup_without_gh(monkeypatch, tmp_path):
    monkeypatch.setattr(fs.shutil, "which", lambda _: None)
    assert fs.scan_prs(tmp_path, ["src"]) == (None, "GitHub CLI (gh) is not installed")


def test_pr_lookup_parses_gh_output(monkeypatch, tmp_path):
    payload = [
        {
            "number": 7,
            "title": "Discounts",
            "headRefName": "feat/discounts",
            "author": {"login": "sam"},
            "url": "u",
            "files": [{"path": "src/cart/total.py"}],
        },
        {"number": 3, "title": "Docs", "headRefName": "docs", "author": None, "url": "v", "files": None},
    ]
    monkeypatch.setattr(fs.shutil, "which", lambda _: "/usr/bin/gh")
    monkeypatch.setattr(
        fs.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=json.dumps(payload), stderr=""),
    )
    prs, reason = fs.scan_prs(tmp_path, ["src/cart"])
    assert reason is None
    assert [p["number"] for p in prs] == [7, 3]
    assert prs[0]["overlap"] == ["src/cart/total.py"] and prs[0]["author"] == "sam"
    assert prs[1]["overlap"] == [] and prs[1]["author"] is None


def test_pr_lookup_failure_reason(monkeypatch, tmp_path):
    monkeypatch.setattr(fs.shutil, "which", lambda _: "/usr/bin/gh")
    monkeypatch.setattr(
        fs.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 1, stdout="", stderr="not logged in\nmore"),
    )
    assert fs.scan_prs(tmp_path, []) == (None, "not logged in")


def test_bad_root(tmp_path):
    assert fs.main(["--root", str(tmp_path / "missing"), "--features", str(tmp_path), "--feature", "x"]) == 1
