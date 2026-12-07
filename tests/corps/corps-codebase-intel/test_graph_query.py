"""Tests for graph_query.py over a hand-built graph in Graphify's node-link format."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-codebase-intel/scripts/graph_query.py"
_SPEC = importlib.util.spec_from_file_location("corps_graph_query", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
gq = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_graph_query"] = gq
_SPEC.loader.exec_module(gq)


def node(node_id: str, label: str, file: str, line: int = 1, **extra) -> dict:
    return {"id": node_id, "label": label, "source_file": file, "source_location": f"L{line}", **extra}


def edge(source: str, target: str, relation: str, line: int = 1, **extra) -> dict:
    return {"source": source, "target": target, "relation": relation, "source_location": f"L{line}", **extra}


def fn(node_id: str, label: str, file: str, line: int = 1, **extra) -> dict:
    return node(node_id, f"{label}()", file, line, _callable=True, **extra)


def sample() -> dict:
    """base.py: Repository <- UserRepo (both with get), format_name; service.py: greet uses them;
    test_service.py tests greet; a.py and b.py import each other; client.ts is used by nobody's tests."""
    nodes = [
        node("base", "base.py", "src/app/base.py", community=0, community_name="Users"),
        node("repo", "Repository", "src/app/base.py", 4, _callable=True, _callable_class=True, community=0),
        fn("repo_get", ".get", "src/app/base.py", 6, community=0),
        node("user_repo", "UserRepo", "src/app/base.py", 9, _callable=True, _callable_class=True, community=0),
        fn("user_repo_get", ".get", "src/app/base.py", 10, community=0),
        fn("user_repo_save", ".save", "src/app/base.py", 12, community=0),
        fn("format_name", "format_name", "src/app/base.py", 14, community=0),
        node("service", "service.py", "src/app/service.py", community=0),
        fn("greet", "greet", "src/app/service.py", 4, community=0),
        node("test_file", "test_service.py", "tests/test_service.py", community=0),
        fn("test_greet", "test_greet", "tests/test_service.py", 4, community=0),
        node("client", "client.ts", "src/app/client.ts", community=1, community_name="Client"),
        fn("fetch_user", "fetchUser", "src/app/client.ts", 1, community=1),
        node("a", "a.py", "src/cyc/a.py", community=2),
        node("b", "b.py", "src/cyc/b.py", community=2),
        node("abc", "ABC", ""),
        {"id": "node_fs", "label": "node:fs", "source_file": "node:fs", "type": "module"},
    ]
    links = [
        edge("base", "repo", "contains", 4),
        edge("base", "user_repo", "contains", 9),
        edge("base", "format_name", "contains", 14),
        edge("repo", "repo_get", "method", 6),
        edge("user_repo", "user_repo_get", "method", 10),
        edge("user_repo", "user_repo_save", "method", 12),
        edge("repo", "abc", "inherits", 4),
        edge("user_repo", "repo", "inherits", 9),
        edge("service", "greet", "contains", 4),
        edge("service", "base", "imports_from", 1),
        edge("service", "format_name", "imports", 1),
        edge("greet", "user_repo", "calls", 5, confidence="EXTRACTED"),
        edge("greet", "format_name", "calls", 6, confidence="EXTRACTED"),
        edge("greet", "user_repo_get", "calls", 6, confidence="INFERRED"),
        edge("test_file", "test_greet", "contains", 4),
        edge("test_file", "service", "imports_from", 1),
        edge("test_greet", "greet", "calls", 5),
        edge("client", "fetch_user", "contains", 1),
        edge("a", "b", "imports_from", 1),
        edge("b", "a", "imports_from", 1),
        edge("greet", "ghost", "calls", 7),
        edge("client", "node_fs", "imports_from", 1),
    ]
    return {"directed": False, "graph": {"graphify_version": "0.9.127"}, "nodes": nodes, "links": links}


@pytest.fixture
def graph_file(tmp_path: Path) -> Path:
    path = tmp_path / "graph.json"
    path.write_text(json.dumps(sample()), encoding="utf-8")
    return path


def run(capsys, graph_file: Path, *argv: str) -> dict:
    assert gq.main(["--graph", str(graph_file), *argv]) == 0
    return json.loads(capsys.readouterr().out)


@pytest.fixture
def graph() -> gq.Graph:
    return gq.Graph(sample(), gq.DEFAULT_TEST_PATTERNS)


def test_graph_drops_edges_to_unknown_nodes(graph):
    assert all(e["target"] != "ghost" for e in graph.edges)


def test_kinds_and_qualified_names(graph):
    assert graph.kind("base") == "file"
    assert graph.kind("repo") == "class"
    assert graph.kind("repo_get") == "method"
    assert graph.kind("format_name") == "function"
    assert graph.kind("abc") == "external"
    assert graph.kind("node_fs") == "external" and graph.file_of("node_fs") == ""
    assert graph.name("user_repo_get") == "UserRepo.get"
    assert graph.name("base") == "src/app/base.py"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("format_name", ["format_name"]),
        ("format_name()", ["format_name"]),
        ("get", ["repo_get", "user_repo_get"]),
        ("UserRepo.get", ["user_repo_get"]),
        ("src/app/base.py:get", ["repo_get", "user_repo_get"]),
        ("base.py:UserRepo", ["user_repo"]),
        ("src/app/base.py", ["base"]),
        ("app/base.py", ["base"]),
        ("FORMAT_NAME", ["format_name"]),
        ("user_repo", ["user_repo"]),
        ("nothing_here", []),
        ("ABC", []),
    ],
)
def test_resolve(graph, query, expected):
    assert graph.resolve(query) == expected


def test_case_sensitive_match_wins_over_folded():
    data = sample()
    data["nodes"].append(fn("upper", "Format_Name", "src/app/other.py"))
    g = gq.Graph(data, gq.DEFAULT_TEST_PATTERNS)
    assert g.resolve("format_name") == ["format_name"]


def test_callers_lists_call_sites_and_fan_in(capsys, graph_file):
    out = run(capsys, graph_file, "callers", "format_name")
    (match,) = out["matches"]
    assert match["name"] == "format_name" and match["file"] == "src/app/base.py" and match["line"] == 14
    by_name = {c["name"]: c for c in match["callers"]}
    assert set(by_name) == {"greet", "src/app/service.py"}
    assert by_name["greet"]["at"] == "src/app/service.py:6"
    assert by_name["greet"]["relation"] == "calls" and by_name["greet"]["depth"] == 1
    assert match["fan_in"] == 2 and match["fan_in_files"] == 1


def test_callers_of_a_class_include_its_methods_and_deeper_hops(capsys, graph_file):
    shallow = run(capsys, graph_file, "callers", "UserRepo")["matches"][0]
    assert {c["uses"] for c in shallow["callers"]} == {"UserRepo", "UserRepo.get"}
    deep = run(capsys, graph_file, "callers", "UserRepo", "--depth", "2")["matches"][0]
    test_caller = next(c for c in deep["callers"] if c["name"] == "test_greet")
    assert test_caller["depth"] == 2 and test_caller["test"] is True


def test_callers_of_unknown_name_is_empty_not_an_error(capsys, graph_file):
    assert run(capsys, graph_file, "callers", "missing")["matches"] == []


def test_implementations_with_overrides(capsys, graph_file):
    (match,) = run(capsys, graph_file, "implementations", "Repository")["matches"]
    assert match["methods"] == ["get"]
    (impl,) = match["implementations"]
    assert impl["name"] == "UserRepo" and impl["overrides"] == ["get"] and impl["depth"] == 1


def test_affected_tests_reach_through_callers(capsys, graph_file):
    out = run(capsys, graph_file, "affected-tests", "src/app/base.py")
    (hit,) = out["tests"]
    assert hit["file"] == "tests/test_service.py"
    assert hit["tests"] == ["test_greet"]
    assert "format_name" in hit["reaches"] and "UserRepo.get" in hit["reaches"]
    assert {u["name"] for u in out["untested"]} == {"Repository.get", "UserRepo.save"}
    assert out["inputs"]["not_in_graph"] == []


def test_affected_tests_by_symbol_and_unknown_inputs(capsys, graph_file):
    out = run(capsys, graph_file, "affected-tests", "src/nope.py", "--symbol", "greet", "--symbol", "zzz")
    assert [t["file"] for t in out["tests"]] == ["tests/test_service.py"]
    assert out["tests"][0]["hops"] == 1
    assert out["inputs"]["not_in_graph"] == ["src/nope.py", "zzz"]


def test_affected_tests_depth_limits_reach(capsys, graph_file):
    out = run(capsys, graph_file, "affected-tests", "--symbol", "format_name", "--depth", "1")
    assert out["tests"] == []
    assert [u["name"] for u in out["untested"]] == ["format_name"]


def test_changed_test_file_is_listed(capsys, graph_file):
    out = run(capsys, graph_file, "affected-tests", "tests/test_service.py")
    assert out["tests"][0]["reaches"] == ["(changed test file)"]


def test_affected_tests_needs_input(capsys, graph_file):
    assert gq.main(["--graph", str(graph_file), "affected-tests"]) == 2


def test_extra_test_pattern(capsys, tmp_path):
    data = sample()
    data["nodes"].append(fn("qa_check", "check_greeting", "qa/checks.py"))
    data["links"].append(edge("qa_check", "greet", "calls"))
    path = tmp_path / "g.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    plain = run(capsys, path, "affected-tests", "--symbol", "greet")
    assert [t["file"] for t in plain["tests"]] == ["tests/test_service.py"]
    extra = run(capsys, path, "--test-pattern", "qa/**", "affected-tests", "--symbol", "greet")
    assert [t["file"] for t in extra["tests"]] == ["qa/checks.py", "tests/test_service.py"]


@pytest.mark.parametrize(
    ("name", "tokens"),
    [
        ("fetchUserName", ["get", "user", "name"]),
        ("get_account", ["get", "user"]),
        ("HTMLParser", ["html", "parser"]),
        ("format_name()", ["format", "name"]),
        (".loadItems", ["get", "item"]),
    ],
)
def test_tokens_split_and_normalize(name, tokens):
    assert gq.tokens(name) == tokens


def test_similar_finds_synonym_named_helper(capsys, graph_file):
    out = run(capsys, graph_file, "similar", "getUser")
    assert out["matches"][0]["name"] == "fetchUser"
    assert out["matches"][0]["score"] == 1.0
    assert all(m["kind"] in {"class", "function", "method"} for m in out["matches"])


def test_similar_skips_tests_and_respects_min_score(capsys, graph_file):
    names = {m["name"] for m in run(capsys, graph_file, "similar", "test_greet", "--min-score", "0.1")["matches"]}
    assert "test_greet" not in names
    assert run(capsys, graph_file, "similar", "zzzz", "--min-score", "0.9")["matches"] == []


def test_hotspots_rank_fan_in_and_find_cycles(capsys, graph_file):
    out = run(capsys, graph_file, "hotspots")
    top = {s["name"]: s for s in out["symbols"]}
    assert top["UserRepo"]["fan_in_files"] == 1
    assert "Repository" not in top  # subclassed only within its own file
    assert out["cycles"] == [["src/cyc/a.py", "src/cyc/b.py"]]
    assert {"file": "src/app/base.py", "imported_by": 1} in out["files"]


def test_strongly_connected_handles_long_chains_and_multiple_cycles():
    chain = {f"f{i}": {f"f{i + 1}"} for i in range(5000)}
    assert gq.strongly_connected(chain) == []
    links = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "x": {"y"}, "y": {"x"}, "z": {"a"}}
    assert gq.strongly_connected(links) == [["a", "b", "c"], ["x", "y"]]


def test_communities_limits(capsys, graph_file):
    out = run(capsys, graph_file, "communities", "--top", "1", "--per", "1")
    assert out["total"] == 3 and len(out["communities"]) == 1
    assert len(out["communities"][0]["files"]) == 1 and len(out["communities"][0]["central"]) == 1


def test_similarity_prefers_names_covering_every_query_word():
    assert gq.similarity("load_config", "_load_config_utils") > gq.similarity("load_config", "delta_configs")
    assert gq.similarity("getUser", "fetchUser") == 1.0


def test_stats(capsys, graph_file):
    out = run(capsys, graph_file, "stats")
    assert out["graphify_version"] == "0.9.127"
    assert out["files"] == 6 and out["test_files"] == 1
    assert out["languages"] == {".py": 5, ".ts": 1}
    assert out["kinds"]["external"] == 2


def test_communities(capsys, graph_file):
    out = run(capsys, graph_file, "communities")
    assert out["total"] == 3
    first = out["communities"][0]
    assert first["community"] == 0 and first["name"] == "Users"
    assert first["test_files"] == 1
    assert "src/app/base.py" in first["files"]


def test_docs_are_left_out_unless_asked(capsys, tmp_path):
    data = sample()
    data["nodes"].append(node("fm", "Promotions", "_bmad-output/corps/profile/feature-map.md", 5))
    data["links"].append(edge("fm", "format_name", "references", 5))
    path = tmp_path / "g.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    plain = run(capsys, path, "callers", "format_name")["matches"][0]
    assert all(not c["file"] or not c["file"].endswith(".md") for c in plain["callers"])
    docs = run(capsys, path, "--include-docs", "callers", "format_name")["matches"][0]
    assert any(c["file"] == "_bmad-output/corps/profile/feature-map.md" for c in docs["callers"])


def test_missing_and_invalid_graph_exit_non_zero(tmp_path):
    with pytest.raises(SystemExit) as missing:
        gq.main(["--graph", str(tmp_path / "none.json"), "stats"])
    assert "graph_build.py" in str(missing.value.code)
    bad = tmp_path / "bad.json"
    bad.write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit) as invalid:
        gq.main(["--graph", str(bad), "stats"])
    assert "not a Graphify graph" in str(invalid.value.code)


@pytest.mark.parametrize(
    ("pattern", "path", "hit"),
    [
        ("**/test_*.py", "test_a.py", True),
        ("**/test_*.py", "pkg/sub/test_a.py", True),
        ("**/tests/**", "tests/unit/a.py", True),
        ("**/tests/**", "src/contests/a.py", False),
        ("**/*.test.*", "src/a.test.tsx", True),
        ("qa/*", "qa/sub/a.py", False),
    ],
)
def test_glob_regex(pattern, path, hit):
    assert bool(gq.glob_regex(pattern).match(path)) is hit
