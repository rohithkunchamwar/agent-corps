#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Stamp project-profile files with the commit they describe, and find the claims that went stale since.

Commands:
  stamp FILE...      set `commit` (HEAD) and `built` (today) in each file's frontmatter
  check DIR          for each Markdown file in DIR: its commit, how many commits HEAD is ahead, and which of
                     the paths it cites (in backticks or Markdown links) changed or disappeared since that
                     commit, uncommitted edits included; a file with no known commit lists every cited path

A cited path counts when it holds a slash or names a file at the root; placeholders holding `<`, `{` or
`*`, and paths into `graphify-out/` (rebuilt every run), are skipped. Output is JSON on stdout; a folder that is not a git repository is an error.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

import frontmatter

CODE_SPAN = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"\]\(([^)\s]+)\)")
LOCATION = re.compile(r"(?::L?\d+(?:-L?\d+)?(?:,\s*L?\d+(?:-L?\d+)?)*|#L\d+(?:-L\d+)?)$")
GENERATED = ("graphify-out/", "_bmad", "/", "~", "-")


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")


def citations(body: str, root: Path) -> list[str]:
    found: list[str] = []
    for raw in CODE_SPAN.findall(body) + LINK.findall(body):
        candidate = LOCATION.sub("", raw.strip()).removeprefix("./")
        if not candidate or any(c in candidate for c in "<>{}*? ") or "://" in candidate:
            continue
        if "/" not in candidate and not (root / candidate).is_file():
            continue
        if candidate.startswith(GENERATED):
            continue
        if candidate not in found:
            found.append(candidate)
    return found


def changed_since(root: Path, commit: str) -> set[str] | None:
    diff = git(root, "diff", "--name-only", "--no-renames", commit)
    if diff.returncode != 0:
        return None
    untracked = git(root, "ls-files", "--others", "--exclude-standard")
    return {line for line in (diff.stdout + untracked.stdout).splitlines() if line}


def touched(path: str, changed: set[str]) -> bool:
    folder = path.rstrip("/") + "/"
    return path in changed or any(c.startswith(folder) for c in changed)


def check_file(file: Path, root: Path) -> dict:
    text = file.read_text(encoding="utf-8", errors="replace")
    try:
        yaml_text, body = frontmatter.split(text)
        fields = frontmatter.load(yaml_text)
    except ValueError:
        fields, body = {}, text
    commit = fields.get("commit") or ""
    cited = citations(body, root)
    result = {"file": file.name, "commit": commit or None, "citations": len(cited)}
    changed = changed_since(root, commit) if commit else None
    missing = [c for c in cited if not (root / c).exists()]
    if changed is None:
        # Without a known commit nothing can be compared, so every cited path needs re-reading.
        existing = [c for c in cited if c not in missing]
        result |= {"commit_known": False, "stale": True, "changed": existing, "missing": missing}
        return result
    behind = git(root, "rev-list", "--count", f"{commit}..HEAD")
    stale_cites = [c for c in cited if c not in missing and touched(c, changed)]
    result |= {
        "commit_known": True,
        "commits_behind": int(behind.stdout.strip() or 0),
        "stale": bool(stale_cites or missing),
        "changed": stale_cites,
        "missing": missing,
    }
    return result


def stamp(file: Path, commit: str) -> dict:
    fields = {"commit": commit, "built": dt.date.today().isoformat()}
    text = file.read_text(encoding="utf-8") if file.is_file() else ""
    try:
        yaml_text, body = frontmatter.split(text)
    except ValueError:
        yaml_text, body = "", text if text.startswith("\n") or not text else "\n" + text
    new_yaml = frontmatter.set_fields(yaml_text, fields) if yaml_text.strip() else frontmatter.dump(fields)[4:-4]
    file.write_text(f"---\n{new_yaml}---\n{body}", encoding="utf-8")
    return {"file": str(file), "commit": commit}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."), help="project folder (default: current folder)")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("stamp", help="record HEAD in each file's frontmatter")
    p.add_argument("files", type=Path, nargs="+")
    p = sub.add_parser("check", help="find stale claims in a profile folder")
    p.add_argument("folder", type=Path)
    args = parser.parse_args(argv)

    root = args.root.resolve()
    head = git(root, "rev-parse", "HEAD")
    if head.returncode != 0:
        print(f"error: {root} is not a git repository with a commit; cannot stamp or check", file=sys.stderr)
        return 1

    if args.command == "stamp":
        missing = [str(f) for f in args.files if not f.is_file()]
        if missing:
            print(f"error: no such file: {', '.join(missing)}", file=sys.stderr)
            return 1
        try:
            result: dict = {"stamped": [stamp(f, head.stdout.strip()) for f in args.files]}
        except ValueError as exc:
            print(f"error: cannot update frontmatter: {exc}", file=sys.stderr)
            return 1
    else:
        if not args.folder.is_dir():
            print(f"error: {args.folder} is not a folder", file=sys.stderr)
            return 1
        files = [check_file(f, root) for f in sorted(args.folder.glob("*.md"))]
        result = {
            "head": head.stdout.strip(),
            "folder": str(args.folder),
            "fresh": not any(f["stale"] for f in files),
            "files": files,
        }
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
