#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Readiness and approval gate for a feature's product package in `<feature>/pm/`.

Commands:
  ready FEATURE              Definition of Ready: what still blocks approval, and warnings
  request FEATURE            once ready, freeze the package: hash every file into approval-request.md
  record FEATURE --outcome approved|changes|parked|rejected --by NAME [--note TEXT]
                             record the user's answer in approval.md; `approved` only when the package
                             is unchanged since the request
  status FEATURE             none, requested, approved, stale (changed since approval), changes, parked
                             or rejected, with the package hash

The package is spec.md, product-impact.md, flows.md, decisions.md, one-pager.md and mockups/. Prints JSON;
`ready` exits 0 either way, `request` and `record` exit 1 when the gate refuses.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

import frontmatter

PACKAGE = ("spec.md", "product-impact.md", "flows.md", "decisions.md", "one-pager.md")
SETTLED_IMPACT = {"accepted", "designed around", "resolved", "not an impact"}
CLOSED_QUESTION = {"answered", "withdrawn"}
REPRODUCTION = {"reproduced", "not reproduced", "needs access"}
OUTCOMES = {"approved": "approved", "changes": "changes requested", "parked": "parked", "rejected": "rejected"}
REQ_ID = re.compile(r"\b(?:E\d+-)?REQ-\d+\b")
QUESTION = re.compile(r"^##\s+(Q-\d+)\b(.*)$")
FIELD = re.compile(r"^\s*[-*]\s+\*\*([^*:]+):\*\*\s*(.*)$")


def read(path: Path) -> tuple[dict, str]:
    """Frontmatter fields and body; a file without frontmatter has no fields."""
    text = path.read_text(encoding="utf-8")
    try:
        yaml_text, body = frontmatter.split(text)
        return frontmatter.load(yaml_text), body
    except ValueError:
        return {}, text


def questions(body: str) -> list[dict]:
    """`## Q-n — handle` sections of decisions.md with their `- **Field:** value` lines."""
    found: list[dict] = []
    for line in body.splitlines():
        heading = QUESTION.match(line)
        if heading:
            found.append({"id": heading.group(1), "title": heading.group(2).strip(" —-:")})
            continue
        if line.startswith("## "):
            found.append({"id": None})
            continue
        field = FIELD.match(line)
        if field and found and found[-1]["id"]:
            found[-1][field.group(1).strip().lower()] = field.group(2).strip()
    return [q for q in found if q["id"]]


def table_rows(body: str, required: tuple[str, ...]) -> list[dict]:
    """Rows of the first Markdown table whose header holds every `required` column (case-insensitive)."""
    lines = body.splitlines()
    for i, line in enumerate(lines):
        if not line.lstrip().startswith("|"):
            continue
        header = [c.strip().lower() for c in line.strip().strip("|").split("|")]
        if not all(r in header for r in required):
            continue
        rows = []
        for row in lines[i + 2 :]:
            if not row.lstrip().startswith("|"):
                break
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            rows.append(dict(zip(header, cells + [""] * (len(header) - len(cells)), strict=False)))
        return rows
    return []


def word(value: str) -> str:
    return re.sub(r"[*_`]", "", value).strip().lower()


def check(feature: Path) -> dict:
    pm = feature / "pm"
    blockers: list[str] = []
    warnings: list[str] = []
    for name in PACKAGE:
        if not (pm / name).is_file():
            blockers.append(f"missing {name}")

    kind = None
    if (pm / "spec.md").is_file():
        fields, body = read(pm / "spec.md")
        kind = "bug" if fields.get("template") == "bug-report" else "feature"
        if fields.get("status") != "final":
            blockers.append(f"spec.md is {fields.get('status') or 'unfinished'}, not final")
        if kind == "bug":
            status = re.search(r"\*\*Status:\*\*\s*([^\n]+)", body.split("## Reproduction", 1)[-1])
            if "## Reproduction" not in body or not status or word(status.group(1)) not in REPRODUCTION:
                blockers.append(
                    "bug reproduction not recorded (Reproduction > Status: " + ", ".join(sorted(REPRODUCTION)) + ")"
                )
        spec_reqs = set(REQ_ID.findall(body))
        if kind == "feature" and (pm / "flows.md").is_file():
            untraced = sorted(spec_reqs - set(REQ_ID.findall(read(pm / "flows.md")[1])))
            if untraced:
                warnings.append("requirements in no flow (fine only when users never see them): " + ", ".join(untraced))

    if (pm / "decisions.md").is_file():
        for q in questions(read(pm / "decisions.md")[1]):
            status = word(q.get("status", "open"))
            if status in CLOSED_QUESTION:
                continue
            if word(q.get("blocks", "no")).startswith("yes"):
                blockers.append(f"blocking question {q['id']} is {status or 'open'}: {q['title']}")
            else:
                warnings.append(f"non-blocking question {q['id']} is open: {q['title']}")

    if (pm / "product-impact.md").is_file():
        for row in table_rows(read(pm / "product-impact.md")[1], ("id", "severity", "status")):
            status = word(row["status"])
            if word(row["severity"]) == "high" and status not in SETTLED_IMPACT:
                blockers.append(
                    f"high impact {row['id']} is {status or 'open'}: {row.get('affected feature or area', '')}"
                )

    if (pm / "flows.md").is_file():
        fields, _ = read(pm / "flows.md")
        if fields.get("status") != "confirmed":
            blockers.append("flows not confirmed by the requester (flows.md status: confirmed)")
        if fields.get("ui") == "true" and not any((pm / "mockups").glob("*.html")):
            blockers.append("UI change without mockups in mockups/")

    return {"feature": feature.name, "kind": kind, "ready": not blockers, "blockers": blockers, "warnings": warnings}


def package_files(pm: Path) -> list[Path]:
    files = [pm / name for name in PACKAGE if (pm / name).is_file()]
    if (pm / "mockups").is_dir():
        files += sorted(p for p in (pm / "mockups").rglob("*") if p.is_file())
    return files


def fingerprint(pm: Path) -> tuple[str, dict[str, str]]:
    hashes = {p.relative_to(pm).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in package_files(pm)}
    whole = hashlib.sha256("".join(f"{k}\t{v}\n" for k, v in sorted(hashes.items())).encode()).hexdigest()
    return whole, {k: v[:16] for k, v in hashes.items()}


def write_doc(path: Path, fields: dict, body: str) -> None:
    path.write_text(frontmatter.dump(fields) + body, encoding="utf-8")


def cmd_request(feature: Path) -> tuple[int, dict]:
    gate = check(feature)
    if not gate["ready"]:
        return 1, {**gate, "error": "not ready for approval"}
    pm = feature / "pm"
    whole, files = fingerprint(pm)
    previous = read(pm / "approval-request.md")[0] if (pm / "approval-request.md").is_file() else {}
    round_no = int(previous.get("round", 0) or 0) + (0 if previous.get("package_hash") == whole else 1)
    fields = {
        "title": f"Approval request: {feature.name}",
        "feature": feature.name,
        "round": round_no,
        "requested": dt.date.today().isoformat(),
        "package_hash": whole,
        "files": files,
    }
    listing = "\n".join(f"- [{name}]({name})" for name in files)
    body = f"\n# Approval request: {feature.name}\n\nRound {round_no}. The package below is frozen at hash `{whole[:12]}`.\n\n{listing}\n"
    write_doc(pm / "approval-request.md", fields, body)
    return 0, {
        "feature": feature.name,
        "round": round_no,
        "package_hash": whole,
        "files": sorted(files),
        "warnings": gate["warnings"],
    }


def cmd_record(feature: Path, outcome: str, by: str, note: str) -> tuple[int, dict]:
    pm = feature / "pm"
    if not (pm / "approval-request.md").is_file():
        return 1, {"error": "no approval request: run `request` first"}
    request, _ = read(pm / "approval-request.md")
    whole, files = fingerprint(pm)
    if outcome == "approved" and whole != request.get("package_hash"):
        return 1, {"error": "the package changed since it was requested; run `request` again and show the changes"}
    today = dt.date.today().isoformat()
    log = []
    if (pm / "approval.md").is_file():
        _, old_body = read(pm / "approval.md")
        log = [line for line in old_body.splitlines() if line.startswith("| ") and not line.startswith("| Round")]
    clean_note = note.replace("|", "/").replace("\n", " ")
    log.append(f"| {request.get('round', '')} | {today} | {OUTCOMES[outcome]} | {by} | `{whole[:12]}` | {clean_note} |")
    fields: dict = {"title": f"Approval: {feature.name}", "feature": feature.name, "state": OUTCOMES[outcome]}
    if outcome == "approved":
        fields |= {"approved_by": by, "approved_on": today, "package_hash": whole, "files": files}
    body = (
        f"\n# Approval: {feature.name}\n\n| Round | Date | Outcome | By | Package | Note |\n|---|---|---|---|---|---|\n"
        + "\n".join(log)
        + "\n"
    )
    write_doc(pm / "approval.md", fields, body)
    return 0, {"feature": feature.name, "state": OUTCOMES[outcome], "package_hash": whole}


def cmd_status(feature: Path) -> dict:
    pm = feature / "pm"
    whole, _ = fingerprint(pm)
    result = {"feature": feature.name, "package_hash": whole}
    if (pm / "approval.md").is_file():
        fields, _ = read(pm / "approval.md")
        state = fields.get("state", "none")
        if state == "approved" and fields.get("package_hash") != whole:
            state = "stale"
        return result | {
            "state": state,
            "approved_by": fields.get("approved_by"),
            "approved_on": fields.get("approved_on"),
        }
    if (pm / "approval-request.md").is_file():
        return result | {"state": "requested"}
    return result | {"state": "none"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("ready", "request", "status"):
        sub.add_parser(name).add_argument("feature", type=Path)
    rec = sub.add_parser("record")
    rec.add_argument("feature", type=Path)
    rec.add_argument("--outcome", choices=sorted(OUTCOMES), required=True)
    rec.add_argument("--by", required=True, help="who answered")
    rec.add_argument("--note", default="", help="what they asked for, or why")
    args = parser.parse_args(argv)
    args.feature = args.feature.resolve()  # so `pm/..` still reports the feature's own name

    if not (args.feature / "pm").is_dir():
        print(f"error: {args.feature} has no pm/ folder", file=sys.stderr)
        return 1
    if args.command == "record" and not args.by.strip():
        print("error: --by must name who answered", file=sys.stderr)
        return 1
    code = 0
    if args.command == "ready":
        result = check(args.feature)
    elif args.command == "request":
        code, result = cmd_request(args.feature)
    elif args.command == "record":
        code, result = cmd_record(args.feature, args.outcome, args.by.strip(), args.note)
    else:
        result = cmd_status(args.feature)
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
