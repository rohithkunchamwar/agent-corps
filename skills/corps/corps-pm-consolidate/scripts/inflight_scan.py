#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Find work in progress that touches the same places as a feature: other feature folders, unmerged
branches and open pull requests.

Touchpoints (--touch, repeatable) are files, folders (prefix match) or globs, relative to --root. Other
features overlap when the `touchpoints` or `features` in their `pm/product-impact.md` frontmatter meet
this feature's; a feature with no such file yet has `overlaps: null`, since only its notes can tell.
Uncommitted changes in the working tree (`git status`) are compared too, as `working_tree`. Branches are local and remote branches not merged into the base branch, with a commit in
the last --since-days days; their changed files are compared with the touchpoints. Open pull requests come
from `gh pr list` when the GitHub CLI is installed and signed in; otherwise `prs` is null with a reason.

Prints JSON. Exits non-zero only when --root or --features is unusable.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath

import frontmatter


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


def normalize(path: str) -> str:
    return PurePosixPath(path.strip()).as_posix().removeprefix("./").rstrip("/") if path.strip() else ""


def touches(path: str, touchpoint: str) -> bool:
    """A changed path meets a touchpoint when they are equal, one is inside the other, or the glob matches."""
    path, touchpoint = normalize(path), normalize(touchpoint)
    if not path or not touchpoint:
        return False
    if any(c in touchpoint for c in "*?"):
        return bool(glob_regex(touchpoint).match(path))
    return path == touchpoint or path.startswith(touchpoint + "/") or touchpoint.startswith(path + "/")


def overlap(paths: list[str], touchpoints: list[str]) -> list[str]:
    return sorted({p for p in paths if any(touches(p, t) for t in touchpoints)})


def git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8")


def as_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value]
    return []


def scan_features(features: Path, current: str, touchpoints: list[str], names: list[str]) -> list[dict]:
    found = []
    wanted = {n.lower() for n in names}
    for folder in sorted(p for p in features.iterdir() if p.is_dir() and p.name != current):
        impact = folder / "pm" / "product-impact.md"
        entry: dict = {"feature": folder.name, "path": str(folder), "has_impact": impact.is_file()}
        their_touch: list[str] = []
        their_names: list[str] = []
        if impact.is_file():
            try:
                fields = frontmatter.load(frontmatter.split(impact.read_text(encoding="utf-8"))[0])
            except ValueError as exc:
                entry["error"] = f"unreadable frontmatter: {str(exc).splitlines()[0]}"
            else:
                their_touch = as_list(fields.get("touchpoints"))
                their_names = as_list(fields.get("features"))
        approval = folder / "pm" / "approval.md"
        if approval.is_file():
            try:
                entry["approval"] = frontmatter.load(frontmatter.split(approval.read_text(encoding="utf-8"))[0]).get(
                    "state"
                )
            except ValueError:
                entry["approval"] = "unreadable"
        shared_paths = sorted(
            {t for t in their_touch if any(touches(t, mine) for mine in touchpoints)}
            | {m for m in touchpoints if any(touches(m, t) for t in their_touch)}
        )
        shared_names = sorted({n for n in their_names if n.lower() in wanted})
        entry |= {"shared_touchpoints": shared_paths, "shared_features": shared_names}
        entry["overlaps"] = bool(shared_paths or shared_names) if impact.is_file() and "error" not in entry else None
        found.append(entry)
    return sorted(found, key=lambda e: ({True: 0, None: 1, False: 2}[e["overlaps"]], e["feature"]))


def default_base(root: Path) -> str | None:
    head = git(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if head.returncode == 0 and head.stdout.strip():
        return head.stdout.strip()
    for name in ("main", "master", "trunk", "develop"):
        if git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}").returncode == 0:
            return name
    current = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    return current.stdout.strip() if current.returncode == 0 else None


def scan_branches(root: Path, base: str, touchpoints: list[str], since_days: int) -> list[dict]:
    refs = git(
        root,
        "for-each-ref",
        "--format=%(refname)%09%(refname:short)%09%(committerdate:unix)%09%(authorname)",
        "refs/heads",
        "refs/remotes",
    )
    cutoff = time.time() - since_days * 86400
    base_sha = git(root, "rev-parse", base).stdout.strip()
    found = []
    seen_tips: set[str] = set()
    for line in refs.stdout.splitlines():
        full, short, stamp, author = (line.split("\t") + ["", "", "", ""])[:4]
        if full.endswith("/HEAD") or short in (base, f"origin/{base}") or not stamp:
            continue
        if int(stamp) < cutoff:
            continue
        tip = git(root, "rev-parse", full).stdout.strip()
        if not tip or tip == base_sha or tip in seen_tips:
            continue
        if git(root, "merge-base", "--is-ancestor", tip, base_sha).returncode == 0:
            continue  # already merged
        seen_tips.add(tip)
        changed = git(root, "diff", "--name-only", f"{base_sha}...{tip}").stdout.splitlines()
        hits = overlap(changed, touchpoints)
        found.append(
            {
                "branch": short,
                "author": author,
                "last_commit": time.strftime("%Y-%m-%d", time.gmtime(int(stamp))),
                "changed_files": len(changed),
                "overlap": hits,
            }
        )
    return sorted(found, key=lambda b: (not b["overlap"], b["branch"]))


def scan_working_tree(root: Path, touchpoints: list[str]) -> dict:
    """Uncommitted and untracked files in this checkout that meet the touchpoints."""
    status = git(root, "status", "--porcelain", "--untracked-files=all")
    changed = [line[3:].split(" -> ")[-1].strip('"') for line in status.stdout.splitlines() if len(line) > 3]
    return {"changed_files": len(changed), "overlap": overlap(changed, touchpoints)}


def scan_prs(root: Path, touchpoints: list[str]) -> tuple[list[dict] | None, str | None]:
    if shutil.which("gh") is None:
        return None, "GitHub CLI (gh) is not installed"
    proc = subprocess.run(
        [
            "gh",
            "pr",
            "list",
            "--state",
            "open",
            "--limit",
            "100",
            "--json",
            "number,title,headRefName,author,url,files",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        return None, (proc.stderr.strip().splitlines() or ["gh pr list failed"])[0]
    prs = []
    for pr in json.loads(proc.stdout or "[]"):
        files = [f.get("path", "") for f in pr.get("files") or []]
        prs.append(
            {
                "number": pr.get("number"),
                "title": pr.get("title"),
                "branch": pr.get("headRefName"),
                "author": (pr.get("author") or {}).get("login"),
                "url": pr.get("url"),
                "overlap": overlap(files, touchpoints),
            }
        )
    return sorted(prs, key=lambda p: (not p["overlap"], p["number"] or 0)), None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."), help="the project's git folder")
    parser.add_argument("--features", type=Path, required=True, help="the folder holding every feature folder")
    parser.add_argument("--feature", required=True, help="this feature's slug, left out of the comparison")
    parser.add_argument("--touch", action="append", default=[], help="file, folder or glob this feature touches")
    parser.add_argument("--name", action="append", default=[], help="existing feature (feature-map name) it affects")
    parser.add_argument("--base", help="branch work merges into (default: origin's HEAD, else main or master)")
    parser.add_argument("--since-days", type=int, default=120, help="ignore branches idle longer than this")
    parser.add_argument("--no-prs", action="store_true", help="skip the GitHub pull request lookup")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: {root} is not a folder", file=sys.stderr)
        return 1
    if args.features.exists() and not args.features.is_dir():
        print(f"error: {args.features} is not a folder", file=sys.stderr)
        return 1
    touchpoints = [normalize(t) for t in args.touch if normalize(t)]
    result: dict = {"feature": args.feature, "touchpoints": touchpoints, "names": args.name}
    result["features"] = (
        scan_features(args.features, args.feature, touchpoints, args.name) if args.features.is_dir() else []
    )

    if git(root, "rev-parse", "--git-dir").returncode != 0:
        result |= {"base": None, "branches": None, "branches_reason": "not a git repository"}
    else:
        base = args.base or default_base(root)
        if not base or git(root, "rev-parse", "--verify", "--quiet", base).returncode != 0:
            result |= {"base": base, "branches": None, "branches_reason": f"base branch {base!r} not found"}
        else:
            result |= {"base": base, "branches": scan_branches(root, base, touchpoints, args.since_days)}
        result["working_tree"] = scan_working_tree(root, touchpoints)
    if args.no_prs:
        result |= {"prs": None, "prs_reason": "skipped"}
    else:
        prs, reason = scan_prs(root, touchpoints)
        result["prs"] = prs
        if reason:
            result["prs_reason"] = reason
    result["overlapping"] = {
        "features": [f["feature"] for f in result["features"] if f["overlaps"]],
        "unknown": [f["feature"] for f in result["features"] if f["overlaps"] is None],
        "branches": [b["branch"] for b in result.get("branches") or [] if b["overlap"]],
        "working_tree": (result.get("working_tree") or {}).get("overlap", []),
        "prs": [p["number"] for p in result.get("prs") or [] if p["overlap"]],
    }
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
