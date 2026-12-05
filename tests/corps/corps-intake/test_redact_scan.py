"""Tests for redact_scan.py: each pattern, Luhn, masking, overlap and in-place redaction."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-intake/scripts/redact_scan.py"
_SPEC = importlib.util.spec_from_file_location("corps_redact_scan", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
rs = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_redact_scan"] = rs
_SPEC.loader.exec_module(rs)

JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U"
KEY_BLOCK = "-----BEGIN RSA PRIVATE KEY-----\nMIIEow\nAAAA\n-----END RSA PRIVATE KEY-----"


def kinds(text: str) -> list[tuple[str, str]]:
    return [(kind, text[s:e]) for s, e, kind in rs.find_secrets(text)]


def test_luhn():
    assert rs.luhn_ok("4111111111111111")
    assert rs.luhn_ok("378282246310005")
    assert not rs.luhn_ok("4111111111111112")
    assert not rs.luhn_ok("411111111111")  # too short
    assert not rs.luhn_ok("41111111111111a1")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mail ana.lima+x@mail.example.co.uk now", [("email", "ana.lima+x@mail.example.co.uk")]),
        ("call +1 415 555 0100 today", [("phone", "+1 415 555 0100")]),
        ("call (415) 555-0100", [("phone", "(415) 555-0100")]),
        ("call 415.555.0100", [("phone", "415.555.0100")]),
        ("India +91 98765 43210", [("phone", "+91 98765 43210")]),
        ("card 4111 1111 1111 1111 ok", [("credit_card", "4111 1111 1111 1111")]),
        ("card 4111-1111-1111-1111", [("credit_card", "4111-1111-1111-1111")]),
        ("key AKIAABCDEFGHIJKLMNOP", [("aws_key", "AKIAABCDEFGHIJKLMNOP")]),
        ("tok ghp_" + "a" * 36, [("api_key", "ghp_" + "a" * 36)]),
        ("tok sk-ant-api03-abcdefghijklmnopqrstuv", [("api_key", "sk-ant-api03-abcdefghijklmnopqrstuv")]),
        ("tok xoxb-1234567890-abcdef", [("api_key", "xoxb-1234567890-abcdef")]),
        ("Authorization: Bearer abcdefghijklmnopqrstuvwxyz123", [("api_key", "abcdefghijklmnopqrstuvwxyz123")]),
        ('api_key = "Zx9-secretvalue"', [("api_key", "Zx9-secretvalue")]),
        ("password: Welcome123", [("api_key", "Welcome123")]),
        (f"jwt {JWT} end", [("jwt", JWT)]),
        (f"before\n{KEY_BLOCK}\nafter", [("private_key", KEY_BLOCK)]),
    ],
)
def test_each_pattern(text, expected):
    assert kinds(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "card 4111 1111 1111 1112 fails Luhn",
        "order 1234567890123 is not a card",  # fails Luhn
        "sha256: " + "4111111111111111" + "ab" * 24,  # digits inside a hex string
        "date 2026-12-05 and time [00:01:02]",
        "version 1.2.3.4 and 10.0.0.1",
        "the token: expires hourly",
        "[REDACTED:email] and password: [REDACTED:api_key]",
        "short phone 555-0100",
    ],
)
def test_no_false_positive(text):
    assert kinds(text) == []


def test_overlap_keeps_the_higher_priority_type():
    assert kinds(f"Authorization: Bearer {JWT}") == [("jwt", JWT)]


def test_report_masks_values_and_numbers_lines():
    text = "line one\nmail ana@example.com\n\n" + KEY_BLOCK + "\n"
    assert rs.report(text, "f.md") == [
        {"file": "f.md", "line": 2, "type": "email", "preview": "an***"},
        {"file": "f.md", "line": 4, "type": "private_key", "preview": "--***"},
    ]


def test_redact_replaces_and_counts_and_is_idempotent():
    text = "a@b.io and c@d.io, card 4111111111111111, password=Hunter2pass\n"
    redacted, counts = rs.redact(text)
    assert (
        redacted == "[REDACTED:email] and [REDACTED:email], card [REDACTED:credit_card], password=[REDACTED:api_key]\n"
    )
    assert counts == {"email": 2, "credit_card": 1, "api_key": 1}
    assert rs.redact(redacted) == (redacted, {})


def _cli(*argv: str) -> tuple[int, dict]:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = rs.main(list(argv))
    return code, json.loads(buf.getvalue())


def test_cli_report_and_apply_preserve_crlf_bom_and_never_print_values(tmp_path):
    path = tmp_path / "a.md"
    path.write_bytes(b"\xef\xbb\xbfhi\r\nmail ana@example.com\r\n")
    hidden = tmp_path / ".skip" / "b.md"
    hidden.parent.mkdir()
    hidden.write_bytes(b"x@y.io\n")
    code, data = _cli("--report", str(tmp_path))
    assert code == 0
    assert data == {"findings": [{"file": str(path), "line": 2, "type": "email", "preview": "an***"}]}
    assert "ana@example.com" not in json.dumps(data)
    code, data = _cli("--apply", str(path))
    assert code == 0 and data == {"redacted": [{"file": str(path), "counts": {"email": 1}}]}
    assert path.read_bytes() == b"\xef\xbb\xbfhi\r\nmail [REDACTED:email]\r\n"


def test_cli_missing_file_fails(tmp_path, capsys):
    assert rs.main(["--report", str(tmp_path / "nope.md")]) == 1
    assert "not found" in capsys.readouterr().err
