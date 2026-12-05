#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Find or redact secrets and personal data in converted sources, with deterministic patterns.

    uv run redact_scan.py --report <file-or-folder>...   -> {"findings": [{"file", "line", "type", "preview"}]}
    uv run redact_scan.py --apply <file-or-folder>...    -> {"redacted": [{"file", "counts": {type: n}}]}

Types: email, phone, credit_card (Luhn-checked), aws_key, api_key (known token prefixes, Bearer
tokens, and key/secret/token/password assignments), jwt, private_key. A preview shows the first two
characters then `***`; full values are never printed. --apply rewrites each file in place, replacing
every match with `[REDACTED:<type>]`. Folders contribute their `*.md` files, hidden ones skipped.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# (type, pattern, group holding the sensitive value). Earlier patterns win where matches overlap.
PATTERNS: list[tuple[str, re.Pattern[str], int]] = [
    (
        "private_key",
        re.compile(
            r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----[\s\S]*?-----END (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"
        ),
        0,
    ),
    ("jwt", re.compile(r"(?<![\w-])eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), 0),
    ("aws_key", re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}(?![A-Za-z0-9])"), 0),
    (
        "api_key",
        re.compile(
            r"(?<![\w-])(?:"
            r"sk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"
            r"|(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}"
            r"|github_pat_[A-Za-z0-9_]{22,}"
            r"|glpat-[A-Za-z0-9_-]{20,}"
            r"|xox[abprs]-[A-Za-z0-9-]{10,}"
            r"|AIza[0-9A-Za-z_-]{35}"
            r"|(?:sk|rk|pk)_(?:live|test)_[0-9A-Za-z]{16,}"
            r"|SG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}"
            r")"
        ),
        0,
    ),
    ("api_key", re.compile(r"(?i)\bbearer\s+([A-Za-z0-9._~+/-]{20,}=*)"), 1),
    (
        "api_key",
        re.compile(
            r"(?i)\b(?:api[_-]?key|apikey|secret(?:[_-]?key)?|client[_-]?secret|access[_-]?key|"
            r"(?:access|auth|refresh|api)[_-]?token|token|passw(?:or)?d|pwd)\b"
            r"[\"']?\s*[:=]\s*[\"']?([^\s\"'`,;]{8,})"
        ),
        1,
    ),
    ("credit_card", re.compile(r"(?<![\w.-])\d(?:[ -]?\d){12,18}(?![\w-])"), 0),
    ("email", re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])"), 0),
    (
        "phone",
        re.compile(
            r"(?<![\w+])(?:"
            r"\+\d{1,3}[ .-]?\(?\d{1,4}\)?(?:[ .-]?\d{2,5}){1,4}"
            r"|\(\d{3}\)[ .-]?\d{3}[ .-]\d{4}"
            r"|\d{3}[ .-]\d{3}[ .-]\d{4}"
            r")(?![\w-])"
        ),
        0,
    ),
]
TYPES = ("email", "phone", "credit_card", "aws_key", "api_key", "jwt", "private_key")


def luhn_ok(digits: str) -> bool:
    """True when a 13-19 digit number passes the Luhn checksum."""
    if not digits.isdigit() or not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def _valid(kind: str, value: str) -> bool:
    if kind == "credit_card":
        return luhn_ok(re.sub(r"[ -]", "", value))
    if kind == "phone":
        return 7 <= len(re.sub(r"\D", "", value)) <= 15
    if kind == "api_key":
        # Prose such as "the token: expires" is not a secret; real values mix case, digits or symbols.
        return not value.startswith("[REDACTED:") and not re.fullmatch(r"[a-z]+", value)
    return True


def find_secrets(text: str) -> list[tuple[int, int, str]]:
    """Non-overlapping (start, end, type) spans of sensitive values, in text order."""
    spans: list[tuple[int, int, str]] = []
    for kind, pattern, group in PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span(group)
            if start == end or not _valid(kind, match.group(group)):
                continue
            if any(start < e and s < end for s, e, _ in spans):
                continue
            spans.append((start, end, kind))
    return sorted(spans)


def mask(value: str) -> str:
    return value[:2] + "***"


def report(text: str, file: str) -> list[dict]:
    return [
        {"file": file, "line": text.count("\n", 0, start) + 1, "type": kind, "preview": mask(text[start:end])}
        for start, end, kind in find_secrets(text)
    ]


def redact(text: str) -> tuple[str, dict[str, int]]:
    """The text with each finding replaced by `[REDACTED:<type>]`, and the count per type."""
    counts: dict[str, int] = {}
    out, last = [], 0
    for start, end, kind in find_secrets(text):
        out += [text[last:start], f"[REDACTED:{kind}]"]
        last = end
        counts[kind] = counts.get(kind, 0) + 1
    out.append(text[last:])
    return "".join(out), counts


def expand(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files += [
                p
                for p in sorted(path.rglob("*.md"))
                if not any(part.startswith(".") for part in p.relative_to(path).parts)
            ]
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(f"not found: {path}")
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Find or redact secrets and personal data.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--report", action="store_true", help="list findings with masked previews")
    mode.add_argument("--apply", action="store_true", help="replace findings in place with [REDACTED:<type>]")
    parser.add_argument("files", nargs="+", type=Path, help="files, or folders whose *.md files are scanned")
    args = parser.parse_args(argv)
    try:
        files = expand(args.files)
    except FileNotFoundError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    findings, redacted = [], []
    for path in files:
        raw = path.read_bytes()
        # surrogateescape round-trips bytes that are not UTF-8, so --apply never corrupts them.
        text = raw.decode("utf-8", errors="surrogateescape")
        if args.report:
            findings += report(text, str(path))
            continue
        new_text, counts = redact(text)
        if counts:
            path.write_bytes(new_text.encode("utf-8", errors="surrogateescape"))
            redacted.append({"file": str(path), "counts": counts})
    print(json.dumps({"findings": findings} if args.report else {"redacted": redacted}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
