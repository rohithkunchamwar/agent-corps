#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Answer reuse and impact questions from a Graphify graph.json, as JSON on stdout.

Commands:
  stats                      size of the graph, files per language, test files
  communities                clusters of related code, largest first
  callers NAME               who uses NAME (call sites, imports, references), with fan-in
  implementations NAME       subclasses and implementors of NAME, with the methods they override
  affected-tests [PATH...]   tests that reach the changed files or --symbol names, and what no test reaches
  similar NAME               existing symbols whose names resemble NAME (duplicate check before creating)
  hotspots                   highest fan-in symbols and files, and file-level import cycles

NAME is a symbol name (`format_name`), `Class.method`, `path/to/file.py:NAME`, a file path, or a node id.
A NAME that matches nothing returns an empty `matches` list; only an unreadable graph is an error.
Graphify also maps Markdown and config files; they are left out unless --include-docs is given, so a
document that mentions a function never shows up as its caller.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import defaultdict, deque
from pathlib import Path, PurePosixPath

USE = {
    "calls",
    "indirect_call",
    "references",
    "uses",
    "imports",
    "imports_from",
    "dynamic_import",
    "re_exports",
    "requires",
}
NOT_CODE = {".md", ".mdx", ".markdown", ".txt", ".rst", ".adoc", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}
IMPORT = {"imports", "imports_from", "dynamic_import", "re_exports", "requires"}
INHERIT = {"inherits", "extends", "implements", "mixes_in", "embeds"}
MEMBER = {"contains", "method", "defines"}

DEFAULT_TEST_PATTERNS = (
    "**/test_*.py",
    "**/*_test.py",
    "**/conftest.py",
    "**/tests/**",
    "**/test/**",
    "**/__tests__/**",
    "**/spec/**",
    "**/e2e/**",
    "**/*.test.*",
    "**/*.spec.*",
    "**/*_test.go",
    "**/*Test.java",
    "**/*Tests.java",
    "**/*IT.java",
    "**/*Test.kt",
    "**/*Tests.cs",
    "**/*Test.cs",
    "**/*_spec.rb",
    "**/*Tests.swift",
    "**/*Test.php",
)

SYNONYMS = (
    ("get", "fetch", "load", "retrieve", "read", "find", "lookup", "query"),
    ("create", "add", "make", "new", "build", "insert"),
    ("delete", "remove", "destroy", "drop", "erase"),
    ("update", "edit", "modify", "change", "patch", "set"),
    ("format", "render", "display", "print", "stringify", "serialize"),
    ("parse", "decode", "deserialize"),
    ("validate", "check", "verify", "ensure", "assert"),
    ("convert", "transform", "map", "to"),
    ("send", "post", "emit", "publish", "dispatch", "notify"),
    ("user", "account", "member", "customer", "profile"),
    ("util", "utils", "helper", "helpers", "common", "shared"),
    ("btn", "button"),
    ("img", "image"),
)
# Each word maps to the first word of its group, so "fetchUser" and "getAccount" compare equal.
_CANON = {word: group[0] for group in SYNONYMS for word in group}


def glob_regex(pattern: str) -> re.Pattern[str]:
    """Translate a path glob (`**`, `*`, `?`) into a regex matched against a whole POSIX path."""
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def line_of(location: str | None) -> int | None:
    match = re.match(r"L(\d+)", location or "")
    return int(match.group(1)) if match else None


class Graph:
    def __init__(self, data: dict, test_patterns: tuple[str, ...], include_docs: bool = True):
        self.meta = data.get("graph") or {}
        self.nodes: dict[str, dict] = {
            node["id"]: node
            for node in data.get("nodes", [])
            if include_docs or PurePosixPath(node.get("source_file") or "").suffix.lower() not in NOT_CODE
        }
        self.edges: list[dict] = [
            e
            for e in data.get("links", data.get("edges", []))
            if e["source"] in self.nodes and e["target"] in self.nodes
        ]
        self.inbound: dict[str, list[dict]] = defaultdict(list)
        self.outbound: dict[str, list[dict]] = defaultdict(list)
        for edge in self.edges:
            self.inbound[edge["target"]].append(edge)
            self.outbound[edge["source"]].append(edge)
        self.parent: dict[str, str] = {}
        for edge in self.edges:
            if edge["relation"] in MEMBER and not self.is_file(edge["source"]):
                self.parent.setdefault(edge["target"], edge["source"])
        self._tests = [glob_regex(p) for p in test_patterns]

    def file_of(self, node_id: str) -> str:
        """The node's file in the project; empty for a library or module outside it (no source location)."""
        node = self.nodes[node_id]
        return (node.get("source_file") or "") if node.get("source_location") else ""

    def is_file(self, node_id: str) -> bool:
        node = self.nodes[node_id]
        path = node.get("source_file") or ""
        return bool(path) and node.get("label") == PurePosixPath(path).name and not node.get("_callable")

    def is_external(self, node_id: str) -> bool:
        return not self.file_of(node_id)

    def is_test_path(self, path: str) -> bool:
        return bool(path) and any(rx.match(path) for rx in self._tests)

    def kind(self, node_id: str) -> str:
        node = self.nodes[node_id]
        if self.is_external(node_id):
            return "external"
        if self.is_file(node_id):
            return "file"
        if node.get("_callable_class"):
            return "class"
        if node_id in self.parent:
            return "method"
        return "function" if node.get("_callable") else "symbol"

    def short(self, node_id: str) -> str:
        label = self.nodes[node_id].get("label") or node_id
        return label.removesuffix("()").lstrip(".")

    def name(self, node_id: str) -> str:
        if self.is_file(node_id):
            return self.file_of(node_id)
        parent = self.parent.get(node_id)
        return f"{self.short(parent)}.{self.short(node_id)}" if parent else self.short(node_id)

    def describe(self, node_id: str) -> dict:
        node = self.nodes[node_id]
        return {
            "id": node_id,
            "name": self.name(node_id),
            "kind": self.kind(node_id),
            "file": self.file_of(node_id) or None,
            "line": line_of(node.get("source_location")),
        }

    def members(self, node_id: str) -> list[str]:
        """The node and everything it contains: a file's symbols, a class's methods."""
        seen, queue = [node_id], deque([node_id])
        while queue:
            for edge in self.outbound[queue.popleft()]:
                if edge["relation"] in MEMBER and edge["target"] not in seen:
                    seen.append(edge["target"])
                    queue.append(edge["target"])
        return seen

    def resolve(self, query: str) -> list[str]:
        if query in self.nodes:
            return [query]
        path_part, _, symbol = query.rpartition(":") if ":" in query else ("", "", query)
        if not path_part and ("/" in query or PurePosixPath(query).suffix):
            files = [n for n in self.nodes if self.is_file(n) and self._path_matches(self.file_of(n), query)]
            if files:
                return files
        owner, _, member = symbol.rpartition(".") if "." in symbol.strip(".") else ("", "", symbol)
        wanted = member.removesuffix("()").lstrip(".")
        for fold in (False, True):
            found = []
            for node_id in self.nodes:
                if self.is_file(node_id) or self.is_external(node_id):
                    continue
                if not self._same(self.short(node_id), wanted, fold):
                    continue
                if owner and not (node_id in self.parent and self._same(self.short(self.parent[node_id]), owner, fold)):
                    continue
                if path_part and not self._path_matches(self.file_of(node_id), path_part):
                    continue
                found.append(node_id)
            if found:
                return sorted(found)
        return []

    @staticmethod
    def _same(a: str, b: str, fold: bool) -> bool:
        return a.lower() == b.lower() if fold else a == b

    @staticmethod
    def _path_matches(path: str, query: str) -> bool:
        query = query.strip("/")
        return path == query or path.endswith("/" + query)


def walk_back(graph: Graph, starts: list[str], relations: set[str], depth: int) -> list[tuple[str, dict, int]]:
    """Breadth-first over inbound edges: (node reached, edge taken, hops), each node once."""
    seen = set(starts)
    queue = deque((start, 0) for start in starts)
    found = []
    while queue:
        current, hops = queue.popleft()
        if hops >= depth:
            continue
        for edge in graph.inbound[current]:
            if edge["relation"] not in relations or edge["source"] in seen:
                continue
            seen.add(edge["source"])
            found.append((edge["source"], edge, hops + 1))
            queue.append((edge["source"], hops + 1))
    return found


def caller_entry(graph: Graph, source: str, edge: dict, hops: int) -> dict:
    return {
        **graph.describe(source),
        "relation": edge["relation"],
        "uses": graph.name(edge["target"]),
        "at": f"{edge.get('source_file') or graph.file_of(source)}:{line_of(edge.get('source_location')) or ''}".rstrip(
            ":"
        ),
        "confidence": edge.get("confidence"),
        "depth": hops,
        "test": graph.is_test_path(graph.file_of(source)),
    }


def cmd_callers(graph: Graph, args: argparse.Namespace) -> dict:
    matches = []
    for target in graph.resolve(args.name):
        scope = graph.members(target)
        # Every direct use is listed, so a caller of a class and of its method shows both; deeper hops once each.
        direct_edges = {
            (e["source"], e["target"]): e
            for member in scope
            for e in graph.inbound[member]
            if e["relation"] in USE and e["source"] not in scope
        }
        callers = [caller_entry(graph, source, edge, 1) for (source, _), edge in direct_edges.items()]
        sources = list(dict.fromkeys(source for source, _ in direct_edges))
        if args.depth > 1:
            deeper = walk_back(graph, scope + sources, USE, args.depth - 1)
            callers += [caller_entry(graph, source, edge, hops + 1) for source, edge, hops in deeper]
        own = graph.file_of(target)
        matches.append(
            {
                **graph.describe(target),
                "fan_in": len(sources),
                "fan_in_files": len({graph.file_of(s) for s in sources} - {own, ""}),
                "callers": callers,
            }
        )
    return {"query": args.name, "matches": matches}


def cmd_implementations(graph: Graph, args: argparse.Namespace) -> dict:
    matches = []
    for base in graph.resolve(args.name):
        base_methods = {graph.short(m) for m in graph.members(base) if m != base and graph.kind(m) == "method"}
        found = walk_back(graph, [base], INHERIT, args.depth)
        implementors = []
        for source, edge, hops in found:
            own_methods = {graph.short(m) for m in graph.members(source) if m != source}
            implementors.append(
                {
                    **graph.describe(source),
                    "relation": edge["relation"],
                    "via": graph.name(edge["target"]),
                    "depth": hops,
                    "overrides": sorted(own_methods & base_methods),
                }
            )
        matches.append({**graph.describe(base), "methods": sorted(base_methods), "implementations": implementors})
    return {"query": args.name, "matches": matches}


def cmd_affected_tests(graph: Graph, args: argparse.Namespace) -> dict:
    seeds: dict[str, str] = {}
    unknown = []
    for path in args.paths:
        posix = PurePosixPath(path).as_posix().removeprefix("./")
        in_file = [n for n in graph.nodes if graph.file_of(n) == posix or graph.file_of(n).endswith("/" + posix)]
        if not in_file:
            unknown.append(path)
        for node_id in in_file:
            seeds.setdefault(node_id, graph.name(node_id))
    for name in args.symbol:
        resolved = graph.resolve(name)
        if not resolved:
            unknown.append(name)
        for node_id in resolved:
            for member in graph.members(node_id):
                seeds.setdefault(member, graph.name(member))

    tests: dict[str, dict] = {}
    untested = []
    for seed in seeds:
        seed_file = graph.file_of(seed)
        if graph.is_test_path(seed_file):
            entry = tests.setdefault(seed_file, {"file": seed_file, "tests": set(), "reaches": set(), "hops": 0})
            entry["reaches"].add("(changed test file)")
            continue
        reached = False
        for source, _edge, hops in walk_back(graph, [seed], USE | INHERIT, args.depth):
            source_file = graph.file_of(source)
            if not graph.is_test_path(source_file):
                continue
            reached = True
            entry = tests.setdefault(source_file, {"file": source_file, "tests": set(), "reaches": set(), "hops": hops})
            entry["hops"] = min(entry["hops"], hops)
            entry["reaches"].add(graph.name(seed))
            if not graph.is_file(source):
                entry["tests"].add(graph.name(source))
        if not reached and graph.kind(seed) in {"function", "method", "class"}:
            untested.append(graph.describe(seed))

    ordered = sorted(tests.values(), key=lambda t: (t["hops"], t["file"]))
    return {
        "inputs": {"paths": args.paths, "symbols": args.symbol, "not_in_graph": unknown},
        "depth": args.depth,
        "tests": [{**t, "tests": sorted(t["tests"]), "reaches": sorted(t["reaches"])} for t in ordered],
        "untested": untested,
    }


def tokens(name: str) -> list[str]:
    name = name.removesuffix("()").lstrip(".")
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    name = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", name)
    words = [w.lower() for w in re.split(r"[^A-Za-z0-9]+", name) if w]
    return [_CANON.get(w, _CANON.get(w.rstrip("s"), w.rstrip("s") if len(w) > 3 else w)) for w in words]


def similarity(query: str, name: str) -> float:
    """How alike two names are: shared words (synonyms folded) weigh more than spelling."""
    tq, tn = tokens(query), tokens(name)
    if not tq or not tn:
        return 0.0
    shared = set(tq) & set(tn)
    covered = len(shared) / len(set(tq))
    jaccard = len(shared) / len(set(tq) | set(tn))
    spelling = difflib.SequenceMatcher(None, " ".join(tq), " ".join(tn)).ratio()
    return round(0.4 * covered + 0.3 * jaccard + 0.3 * spelling, 3)


def fan_in(graph: Graph, node_id: str) -> int:
    return len({e["source"] for m in graph.members(node_id) for e in graph.inbound[m] if e["relation"] in USE})


def cmd_similar(graph: Graph, args: argparse.Namespace) -> dict:
    scored = []
    for node_id in graph.nodes:
        if graph.kind(node_id) not in {"class", "function", "method"} or graph.is_test_path(graph.file_of(node_id)):
            continue
        score = similarity(args.name, graph.short(node_id))
        if score >= args.min_score:
            scored.append({**graph.describe(node_id), "score": score, "fan_in": fan_in(graph, node_id)})
    scored.sort(key=lambda s: (-s["score"], -s["fan_in"], s["name"]))
    return {"query": args.name, "tokens": tokens(args.name), "matches": scored[: args.top]}


def file_import_graph(graph: Graph) -> dict[str, set[str]]:
    links: dict[str, set[str]] = defaultdict(set)
    for edge in graph.edges:
        if edge["relation"] not in IMPORT:
            continue
        a, b = graph.file_of(edge["source"]), graph.file_of(edge["target"])
        if a and b and a != b:
            links[a].add(b)
    return links


def strongly_connected(links: dict[str, set[str]]) -> list[list[str]]:
    """Tarjan's algorithm, iterative so deep import chains cannot exhaust the stack."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    on_stack: set[str] = set()
    stack: list[str] = []
    groups: list[list[str]] = []
    counter = 0
    nodes = sorted(set(links) | {b for targets in links.values() for b in targets})
    for root in nodes:
        if root in index:
            continue
        work = [(root, iter(sorted(links.get(root, ()))))]
        index[root] = low[root] = counter
        counter += 1
        stack.append(root)
        on_stack.add(root)
        while work:
            node, children = work[-1]
            advanced = False
            for child in children:
                if child not in index:
                    index[child] = low[child] = counter
                    counter += 1
                    stack.append(child)
                    on_stack.add(child)
                    work.append((child, iter(sorted(links.get(child, ())))))
                    advanced = True
                    break
                if child in on_stack:
                    low[node] = min(low[node], index[child])
            if advanced:
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                group = []
                while True:
                    member = stack.pop()
                    on_stack.discard(member)
                    group.append(member)
                    if member == node:
                        break
                if len(group) > 1:
                    groups.append(sorted(group))
    return sorted(groups, key=lambda g: (-len(g), g))


def cmd_hotspots(graph: Graph, args: argparse.Namespace) -> dict:
    symbols = []
    for node_id in graph.nodes:
        if graph.kind(node_id) not in {"class", "function", "method"} or graph.is_test_path(graph.file_of(node_id)):
            continue
        own = graph.file_of(node_id)
        users = [e for m in graph.members(node_id) for e in graph.inbound[m] if e["relation"] in USE | INHERIT]
        files = {graph.file_of(e["source"]) for e in users} - {own, ""}
        if files:
            symbols.append(
                {
                    **graph.describe(node_id),
                    "fan_in_files": len(files),
                    "fan_in": len({e["source"] for e in users}),
                    "subclassed": sum(1 for e in graph.inbound[node_id] if e["relation"] in INHERIT),
                }
            )
    symbols.sort(key=lambda s: (-s["fan_in_files"], -s["fan_in"], s["name"]))
    links = file_import_graph(graph)
    importers: dict[str, set[str]] = defaultdict(set)
    for a, targets in links.items():
        for b in targets:
            importers[b].add(a)
    files = sorted(
        ({"file": f, "imported_by": len(srcs)} for f, srcs in importers.items() if not graph.is_test_path(f)),
        key=lambda f: (-f["imported_by"], f["file"]),
    )
    return {
        "symbols": symbols[: args.top],
        "files": files[: args.top],
        "cycles": strongly_connected(links)[: args.top],
    }


def cmd_stats(graph: Graph, args: argparse.Namespace) -> dict:
    files = sorted({graph.file_of(n) for n in graph.nodes if graph.file_of(n)})
    languages: dict[str, int] = defaultdict(int)
    for path in files:
        languages[PurePosixPath(path).suffix or PurePosixPath(path).name] += 1
    kinds: dict[str, int] = defaultdict(int)
    for node_id in graph.nodes:
        kinds[graph.kind(node_id)] += 1
    relations: dict[str, int] = defaultdict(int)
    for edge in graph.edges:
        relations[edge["relation"]] += 1
    tests = [f for f in files if graph.is_test_path(f)]
    return {
        "graphify_version": graph.meta.get("graphify_version"),
        "nodes": len(graph.nodes),
        "edges": len(graph.edges),
        "files": len(files),
        "test_files": len(tests),
        "languages": dict(sorted(languages.items(), key=lambda kv: (-kv[1], kv[0]))),
        "kinds": dict(sorted(kinds.items())),
        "relations": dict(sorted(relations.items(), key=lambda kv: (-kv[1], kv[0]))),
        "top_folders": top_folders(files, args.top),
    }


def top_folders(files: list[str], top: int) -> list[dict]:
    counts: dict[str, int] = defaultdict(int)
    for path in files:
        parts = PurePosixPath(path).parts[:-1]
        counts["/".join(parts[:2]) or "."] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"folder": folder, "files": n} for folder, n in ranked[:top]]


def cmd_communities(graph: Graph, args: argparse.Namespace) -> dict:
    groups: dict[object, list[str]] = defaultdict(list)
    for node_id, node in graph.nodes.items():
        if "community" in node and not graph.is_external(node_id):
            groups[node["community"]].append(node_id)
    out = []
    for community, members in groups.items():
        files = sorted({graph.file_of(m) for m in members})
        symbols = [m for m in members if graph.kind(m) in {"class", "function", "method"}]
        symbols.sort(key=lambda m: (-len(graph.inbound[m]) - len(graph.outbound[m]), graph.name(m)))
        out.append(
            {
                "community": community,
                "name": graph.nodes[members[0]].get("community_name"),
                "size": len(members),
                "files": files[: args.per],
                "file_count": len(files),
                "test_files": sum(1 for f in files if graph.is_test_path(f)),
                "central": [graph.name(m) for m in symbols[: args.per]],
            }
        )
    out.sort(key=lambda c: (-c["size"], str(c["community"])))
    return {"total": len(out), "communities": out[: args.top]}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--graph", type=Path, default=Path("graphify-out/graph.json"), help="path to graph.json")
    parser.add_argument(
        "--test-pattern",
        action="append",
        default=[],
        help="extra glob marking test files (repeatable), added to the built-in patterns",
    )
    parser.add_argument(
        "--include-docs",
        action="store_true",
        help="keep Markdown and config files Graphify mapped (left out by default)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name: str, func, help_text: str) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help_text)
        p.set_defaults(func=func)
        return p

    p = add("stats", cmd_stats, "graph size, languages, test files")
    p.add_argument("--top", type=int, default=15)
    p = add("communities", cmd_communities, "clusters of related code, largest first")
    p.add_argument("--top", type=int, default=25, help="clusters listed")
    p.add_argument("--per", type=int, default=8, help="files and central symbols listed per cluster")
    p = add("callers", cmd_callers, "who uses NAME")
    p.add_argument("name")
    p.add_argument("--depth", type=int, default=1, help="also callers of callers, up to this many hops")
    p = add("implementations", cmd_implementations, "subclasses and implementors of NAME")
    p.add_argument("name")
    p.add_argument("--depth", type=int, default=5)
    p = add("affected-tests", cmd_affected_tests, "tests reaching changed files or symbols")
    p.add_argument("paths", nargs="*", help="changed files, relative to the graph's root")
    p.add_argument("--symbol", action="append", default=[], help="changed symbol (repeatable)")
    p.add_argument("--depth", type=int, default=4)
    p = add("similar", cmd_similar, "existing symbols resembling NAME")
    p.add_argument("name")
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--min-score", type=float, default=0.5)
    p = add("hotspots", cmd_hotspots, "high fan-in code and import cycles")
    p.add_argument("--top", type=int, default=20)
    return parser


def load_graph(path: Path, extra_patterns: list[str], include_docs: bool = False) -> Graph:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"error: no graph at {path}; build it with graph_build.py first") from None
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"error: cannot read {path}: {exc}") from None
    if not isinstance(data, dict) or "nodes" not in data:
        raise SystemExit(f"error: {path} is not a Graphify graph (no nodes)")
    return Graph(data, DEFAULT_TEST_PATTERNS + tuple(extra_patterns), include_docs)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "affected-tests" and not args.paths and not args.symbol:
        print("error: give changed paths, --symbol names, or both", file=sys.stderr)
        return 2
    graph = load_graph(args.graph, args.test_pattern, args.include_docs)
    result = {"command": args.command, "graph": str(args.graph), **args.func(graph, args)}
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
