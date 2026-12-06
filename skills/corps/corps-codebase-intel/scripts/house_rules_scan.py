#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Find every file that records a decision AI agents must respect in a project, and track their freshness.

Commands:
  scan               list instruction files, rule files, the user's own skills, agents and commands, and
                     tool configs that enforce rules (linters, formatters, commit rules, CI, CODEOWNERS)
  stamp FILE         record the current hash of every source of one set (project or personal) in FILE's
                     frontmatter, with the commit and date
  check FILE         compare FILE's recorded hashes with the files now on disk: changed, added, removed

Project files are searched under --root; personal ones (global instruction files, personal skills) under
--home. CLAUDE.md `@path` imports are followed. Frontmatter that scopes a rule (Cursor `globs`, Copilot
`applyTo`, Claude `paths`) is reported as the rule's scope. Output is JSON on stdout.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import frontmatter


@dataclass(frozen=True)
class Kind:
    tool: str
    kind: str
    pattern: str
    personal: bool = False


# First match wins, so a personal variant is listed before the general pattern it would also match.
PROJECT = (
    Kind("claude", "instructions", "**/CLAUDE.local.md", personal=True),
    Kind("claude", "instructions", "**/CLAUDE.md"),
    Kind("claude", "rules", ".claude/rules/**/*.md"),
    Kind("claude", "settings", ".claude/settings.local.json", personal=True),
    Kind("claude", "settings", ".claude/settings.json"),
    Kind("claude", "skill", ".claude/skills/*/SKILL.md"),
    Kind("claude", "agent", ".claude/agents/**/*.md"),
    Kind("claude", "command", ".claude/commands/**/*.md"),
    Kind("agents-md", "instructions", "**/AGENTS.override.md"),
    Kind("agents-md", "instructions", "**/AGENTS.md"),
    Kind("agents-md", "skill", ".agents/skills/*/SKILL.md"),
    Kind("copilot", "instructions", ".github/copilot-instructions.md"),
    Kind("copilot", "rules", ".github/instructions/**/*.instructions.md"),
    Kind("copilot", "prompt", ".github/prompts/**/*.prompt.md"),
    Kind("copilot", "agent", ".github/agents/**/*.md"),
    Kind("copilot", "skill", ".github/skills/*/SKILL.md"),
    Kind("cursor", "rules", "**/.cursor/rules/**/*.mdc"),
    Kind("cursor", "instructions", ".cursorrules"),
    Kind("cursor", "skill", ".cursor/skills/*/SKILL.md"),
    Kind("gemini", "instructions", "**/GEMINI.md"),
    Kind("antigravity", "rules", ".agents/rules/*.md"),
    Kind("antigravity", "rules", ".agent/rules/*.md"),
    Kind("antigravity", "workflow", ".agents/workflows/*.md"),
    Kind("antigravity", "workflow", ".agent/workflows/*.md"),
    Kind("windsurf", "rules", ".windsurf/rules/**/*.md"),
    Kind("windsurf", "instructions", ".windsurfrules"),
    Kind("cline", "rules", ".clinerules/**/*.md"),
    Kind("cline", "instructions", ".clinerules"),
    Kind("roo", "rules", ".roo/rules/**/*.md"),
    Kind("roo", "instructions", ".roorules"),
    Kind("junie", "instructions", ".junie/guidelines.md"),
    Kind("kiro", "rules", ".kiro/steering/**/*.md"),
    Kind("docs", "conventions", "CONTRIBUTING.md"),
    Kind("docs", "conventions", ".github/CONTRIBUTING.md"),
    Kind("docs", "conventions", "docs/CONTRIBUTING.md"),
    Kind("docs", "conventions", "README.md"),
    *(
        Kind("tooling", "enforced", pattern)
        for pattern in (
            ".editorconfig",
            "**/.eslintrc*",
            "**/eslint.config.*",
            ".prettierrc*",
            "prettier.config.*",
            "biome.json",
            "biome.jsonc",
            ".stylelintrc*",
            "stylelint.config.*",
            "tsconfig.json",
            "tsconfig.*.json",
            "package.json",
            ".lintstagedrc*",
            "pyproject.toml",
            "ruff.toml",
            ".ruff.toml",
            "setup.cfg",
            "tox.ini",
            ".flake8",
            "mypy.ini",
            ".pylintrc",
            ".golangci.yml",
            ".golangci.yaml",
            ".rubocop.yml",
            ".swiftlint.yml",
            "detekt.yml",
            "checkstyle*.xml",
            "config/checkstyle/*.xml",
            ".clang-format",
            ".clang-tidy",
            "rustfmt.toml",
            ".rustfmt.toml",
            "clippy.toml",
            "Directory.Build.props",
            "commitlint.config.*",
            ".commitlintrc*",
            ".pre-commit-config.yaml",
            ".husky/*",
            "lefthook.yml",
            "lefthook.yaml",
            "CODEOWNERS",
            ".github/CODEOWNERS",
            "docs/CODEOWNERS",
            ".github/pull_request_template.md",
            ".github/PULL_REQUEST_TEMPLATE/*.md",
            ".github/ISSUE_TEMPLATE/*",
            ".github/workflows/*.yml",
            ".github/workflows/*.yaml",
            ".gitlab-ci.yml",
            "azure-pipelines.yml",
            "Jenkinsfile",
            ".circleci/config.yml",
            ".coderabbit.yaml",
            ".coderabbit.yml",
            ".markdownlint*",
            ".github/dependabot.yml",
            "renovate.json",
            ".python-version",
            ".nvmrc",
            ".node-version",
            ".tool-versions",
        )
    ),
)

HOME = (
    Kind("claude", "instructions", ".claude/CLAUDE.md", personal=True),
    Kind("claude", "rules", ".claude/rules/**/*.md", personal=True),
    Kind("claude", "skill", ".claude/skills/*/SKILL.md", personal=True),
    Kind("claude", "agent", ".claude/agents/**/*.md", personal=True),
    Kind("claude", "command", ".claude/commands/**/*.md", personal=True),
    Kind("gemini", "instructions", ".gemini/GEMINI.md", personal=True),
    Kind("antigravity", "instructions", ".gemini/AGENTS.md", personal=True),
    Kind("antigravity", "instructions", ".gemini/config/GEMINI.md", personal=True),
    Kind("antigravity", "rules", ".gemini/config/rules/*.md", personal=True),
    Kind("codex", "instructions", ".codex/AGENTS.md", personal=True),
    Kind("agents-md", "skill", ".agents/skills/*/SKILL.md", personal=True),
    Kind("copilot", "skill", ".copilot/skills/*/SKILL.md", personal=True),
    Kind("cursor", "skill", ".cursor/skills/*/SKILL.md", personal=True),
)

PRUNE = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    ".tox",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    "target",
    "out",
    ".next",
    ".nuxt",
    ".svelte-kit",
    "vendor",
    "Pods",
    ".gradle",
    "bin",
    "obj",
    "coverage",
    "graphify-out",
    "_bmad-output",
}
SCOPE_KEYS = ("paths", "globs", "applyTo", "alwaysApply", "trigger", "inclusion", "fileMatchPattern")
NESTABLE = {"CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md", "GEMINI.md"}
IMPORT_FILES = {"CLAUDE.md", "CLAUDE.local.md", "GEMINI.md"}
IMPORT = re.compile(r"(?<![\w`@])@((?:~/|\.{1,2}/|/)?[\w.-]+(?:/[\w.-]+)*\.[A-Za-z0-9]+)")
MAX_IMPORT_DEPTH = 5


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


def walk(base: Path, prune: bool) -> list[str]:
    """Every file under base as a POSIX path relative to it; heavy build and dependency folders skipped."""
    found = []
    for folder, dirs, files in os.walk(base):
        if prune:
            dirs[:] = [d for d in dirs if d not in PRUNE]
        rel = Path(folder).relative_to(base)
        found.extend((rel / name).as_posix() for name in files)
    return found


def fixed_prefix(pattern: str) -> str:
    parts = []
    for part in PurePosixPath(pattern).parts[:-1]:
        if any(c in part for c in "*?["):
            break
        parts.append(part)
    return "/".join(parts)


def home_files(home: Path, kinds: tuple[Kind, ...]) -> list[str]:
    """Walk only the folders the home patterns can match, never the whole home folder."""
    files: set[str] = set()
    for kind in kinds:
        if not any(c in kind.pattern for c in "*?[") and (home / kind.pattern).is_file():
            files.add(kind.pattern)
    for prefix in {fixed_prefix(k.pattern) for k in kinds if any(c in k.pattern for c in "*?[")}:
        base = home / prefix
        if base.is_dir():
            files.update(f"{prefix}/{f}" if prefix else f for f in walk(base, prune=False))
    return sorted(files)


def classify(rel: str, kinds: tuple[tuple[Kind, re.Pattern[str]], ...]) -> Kind | None:
    for kind, rx in kinds:
        if rx.match(rel):
            return kind
    return None


def read_text(path: Path) -> str:
    return path.read_bytes().decode("utf-8", errors="replace")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def describe(path: Path, shown: str, kind: Kind, parent_dir: str) -> dict:
    text = read_text(path)
    entry: dict = {
        "path": shown,
        "tool": kind.tool,
        "kind": kind.kind,
        "personal": kind.personal,
        "sha256": sha(path),
        "lines": text.count("\n") + (0 if text.endswith("\n") or not text else 1),
        "scope": None,
    }
    if path.name in NESTABLE and parent_dir not in ("", "."):
        entry["scope"] = {"applies_to": f"{parent_dir}/**"}
    if text.lstrip("﻿").startswith("---"):
        try:
            fields = frontmatter.load(frontmatter.split(text)[0])
        except ValueError as exc:
            entry["frontmatter_error"] = str(exc).splitlines()[0]
        else:
            scope = {k: fields[k] for k in SCOPE_KEYS if k in fields}
            if scope:
                entry["scope"] = {**(entry["scope"] or {}), **scope}
            for key in ("name", "description"):
                if isinstance(fields.get(key), str):
                    entry[key] = fields[key]
    return entry


def imports_in(text: str) -> list[str]:
    """`@path` imports outside fenced code blocks and inline code."""
    found, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            continue
        if not fenced:
            found.extend(IMPORT.findall(re.sub(r"`[^`]*`", "", line)))
    return found


def scan(root: Path, home: Path | None, extra: list[str]) -> list[dict]:
    project_kinds = tuple((k, glob_regex(k.pattern)) for k in PROJECT) + tuple(
        (Kind("custom", "extra", p), glob_regex(p)) for p in extra
    )
    entries: dict[Path, dict] = {}
    for rel in walk(root, prune=True):
        kind = classify(rel, project_kinds)
        if kind:
            entries[(root / rel).resolve()] = describe(root / rel, rel, kind, str(PurePosixPath(rel).parent))
    if home is not None:
        home_kinds = tuple((k, glob_regex(k.pattern)) for k in HOME)
        for rel in home_files(home, HOME):
            kind = classify(rel, home_kinds)
            path = (home / rel).resolve()
            if kind and path not in entries:
                entries[path] = describe(home / rel, f"~/{rel}", kind, "")
    follow_imports(root, home, entries)
    return sorted(entries.values(), key=lambda e: (e["personal"], e["tool"], e["kind"], e["path"]))


def follow_imports(root: Path, home: Path | None, entries: dict[Path, dict]) -> None:
    queue = [(path, 0) for path in list(entries) if path.name in IMPORT_FILES]
    while queue:
        path, depth = queue.pop(0)
        if depth >= MAX_IMPORT_DEPTH:
            continue
        importer = entries[path]
        for ref in imports_in(read_text(path)):
            if ref.startswith("~/"):
                if home is None:
                    continue
                target = home / ref[2:]
            else:
                target = Path(ref) if ref.startswith("/") else path.parent / ref
            target = target.resolve()
            if not target.is_file():
                continue
            if target in entries:
                entries[target].setdefault("imported_by", [])
                if importer["path"] not in entries[target]["imported_by"]:
                    entries[target]["imported_by"].append(importer["path"])
                continue
            shown, personal = display(target, root, home, importer["personal"])
            kind = Kind(importer["tool"], "import", "", personal)
            entries[target] = {**describe(target, shown, kind, ""), "imported_by": [importer["path"]]}
            queue.append((target, depth + 1))


def display(path: Path, root: Path, home: Path | None, inherited: bool) -> tuple[str, bool]:
    if path.is_relative_to(root):
        return path.relative_to(root).as_posix(), inherited
    if home is not None and path.is_relative_to(home.resolve()):
        return f"~/{path.relative_to(home.resolve()).as_posix()}", True
    return path.as_posix(), True


def current_commit(root: Path) -> str | None:
    proc = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    return proc.stdout.strip() if proc.returncode == 0 else None


def source_set(entries: list[dict], which: str) -> dict[str, str]:
    personal = which == "personal"
    return {e["path"]: e["sha256"] for e in entries if e["personal"] == personal}


def cmd_stamp(file: Path, entries: list[dict], which: str, root: Path) -> dict:
    hashes = source_set(entries, which)
    fields = {
        "source_set": which,
        "scanned": dt.date.today().isoformat(),
        "commit": current_commit(root) or "",
        "sources": hashes,
    }
    text = read_text(file) if file.is_file() else ""
    try:
        yaml_text, body = frontmatter.split(text)
    except ValueError:
        yaml_text, body = "", text if text.startswith("\n") or not text else "\n" + text
    new_yaml = frontmatter.set_fields(yaml_text, fields) if yaml_text.strip() else frontmatter.dump(fields)[4:-4]
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"---\n{new_yaml}---\n{body}", encoding="utf-8")
    return {"file": str(file), "source_set": which, "sources": len(hashes)}


def cmd_check(file: Path, entries: list[dict]) -> dict:
    if not file.is_file():
        return {"file": str(file), "fresh": False, "reason": "missing"}
    try:
        fields = frontmatter.load(frontmatter.split(read_text(file))[0])
    except ValueError as exc:
        return {"file": str(file), "fresh": False, "reason": f"unreadable frontmatter: {exc}"}
    stored = fields.get("sources") if isinstance(fields.get("sources"), dict) else {}
    which = fields.get("source_set", "project")
    now = source_set(entries, which)
    changed = sorted(p for p in stored if p in now and now[p] != stored[p])
    added = sorted(p for p in now if p not in stored)
    removed = sorted(p for p in stored if p not in now)
    return {
        "file": str(file),
        "source_set": which,
        "fresh": not (changed or added or removed),
        "changed": changed,
        "added": added,
        "removed": removed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."), help="project folder (default: current folder)")
    parser.add_argument("--home", type=Path, default=Path.home(), help="folder holding personal global files")
    parser.add_argument("--extra", action="append", default=[], help="extra glob under --root to treat as a source")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("scan", help="list every source")
    stamp = sub.add_parser("stamp", help="record source hashes in FILE's frontmatter")
    stamp.add_argument("file", type=Path)
    stamp.add_argument("--set", dest="which", choices=("project", "personal"), required=True)
    check = sub.add_parser("check", help="compare FILE's recorded hashes with the files on disk")
    check.add_argument("file", type=Path)
    args = parser.parse_args(argv)

    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: {root} is not a folder", file=sys.stderr)
        return 1
    home = args.home if args.home.is_dir() else None
    entries = scan(root, home, args.extra)

    if args.command == "scan":
        counts: dict[str, int] = {}
        for entry in entries:
            counts[entry["tool"]] = counts.get(entry["tool"], 0) + 1
        result = {
            "root": str(root),
            "home": str(home) if home else None,
            "counts": counts,
            "personal": sum(1 for e in entries if e["personal"]),
            "sources": entries,
        }
    elif args.command == "stamp":
        try:
            result = cmd_stamp(args.file, entries, args.which, root)
        except ValueError as exc:
            print(f"error: cannot update frontmatter of {args.file}: {exc}", file=sys.stderr)
            return 1
    else:
        result = cmd_check(args.file, entries)
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
