#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["graphifyy>=0.9.127,<0.10"]
# ///
"""Build or incrementally update the Graphify code graph for a folder, locally and without an LLM.

Runs `graphify update <root>`, which parses code with tree-sitter and reuses its cache for unchanged
files, so a rebuild after small changes takes seconds. The graph lands in `<root>/graphify-out/graph.json`.

Prints JSON: graph path, node, edge and file counts (`code_files` leaves out docs and config), Graphify version, the git commit and whether the
working tree had uncommitted changes when it was built, and whether `graphify-out/` is git-ignored.
Exits non-zero when Graphify fails or writes no graph.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path, PurePosixPath

# Graphify maps these too, but a folder holding only them has no code yet.
NOT_CODE = {".md", ".mdx", ".markdown", ".txt", ".rst", ".adoc", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg"}


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")


def git_state(root: Path, out_dir: Path) -> dict:
    head = git(root, "rev-parse", "HEAD")
    if head.returncode != 0:
        return {"commit": None, "uncommitted_changes": None, "gitignored": None}
    status = git(root, "status", "--porcelain", "--", ".", f":(exclude){out_dir.name}")
    ignored = git(root, "check-ignore", "-q", str(out_dir))
    return {
        "commit": head.stdout.strip(),
        "uncommitted_changes": bool(status.stdout.strip()),
        "gitignored": ignored.returncode == 0,
    }


def summarize(graph_file: Path) -> dict:
    data = json.loads(graph_file.read_text(encoding="utf-8"))
    nodes = data.get("nodes", [])
    files = {n["source_file"] for n in nodes if n.get("source_file") and n.get("source_location")}
    return {
        "graphify_version": (data.get("graph") or {}).get("graphify_version"),
        "nodes": len(nodes),
        "edges": len(data.get("links", data.get("edges", []))),
        "files": len(files),
        "code_files": sum(1 for f in files if PurePosixPath(f).suffix.lower() not in NOT_CODE),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."), help="folder to map (default: current folder)")
    parser.add_argument(
        "--force",
        action="store_true",
        help="write the graph even when it shrank, as after a refactor that deleted code",
    )
    args = parser.parse_args(argv)

    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: {root} is not a folder", file=sys.stderr)
        return 1
    out_dir = root / "graphify-out"
    command = [sys.executable, "-m", "graphify", "update", str(root)]
    if args.force:
        command.append("--force")
    proc = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8")
    graph_file = out_dir / "graph.json"
    if proc.returncode != 0 or not graph_file.is_file():
        detail = (proc.stderr or proc.stdout).strip().splitlines()[-15:]
        print(f"error: graphify update failed (exit {proc.returncode}):\n" + "\n".join(detail), file=sys.stderr)
        return 1

    log = proc.stdout + proc.stderr
    result = {
        "root": str(root),
        "graph": str(graph_file),
        "report": str(out_dir / "GRAPH_REPORT.md"),
        "unchanged": "No relevant changes" in log,
        "shrink_refused": "Refusing to overwrite" in log,
        **summarize(graph_file),
        **git_state(root, out_dir),
    }
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
