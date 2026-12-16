"""Pure-function tests for convert_sources.py: naming, input walking, transcripts and email parsing.

These import the script directly; only stdlib and the vendored frontmatter (PyYAML) load at import
time, so they run in the repo's dev environment. Conversions that need python-docx, python-pptx and
the rest run through `uv run` in test_intake_e2e.py.
"""

from __future__ import annotations

import importlib.util
import sys
from email.message import EmailMessage
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-intake/scripts/convert_sources.py"
_SPEC = importlib.util.spec_from_file_location("corps_convert_sources", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
cs = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_convert_sources"] = cs
_SPEC.loader.exec_module(cs)


# --- naming -------------------------------------------------------------------------------------


def test_unique_stem_adds_numbered_suffixes_case_insensitively():
    taken: set[str] = set()
    assert [cs.unique_stem(s, taken) for s in ("notes", "Notes", "notes", "other")] == [
        "notes",
        "Notes-2",
        "notes-3",
        "other",
    ]


def test_unique_name_keeps_the_suffix():
    taken: set[str] = set()
    assert [cs.unique_name(n, taken) for n in ("a.pdf", "A.pdf", "a.pdf", "README")] == [
        "a.pdf",
        "A-2.pdf",
        "a-3.pdf",
        "README",
    ]


def test_safe_filename_drops_directories_and_reserved_characters():
    assert cs.safe_filename("..\\evil/../x:y?.pdf") == "x_y_.pdf"
    assert cs.safe_filename("  ") == "attachment"
    assert cs.safe_filename("report\x07.docx") == "report_.docx"


def test_source_type_maps_suffixes_and_rejects_unknown():
    assert cs.source_type(Path("a.DOCX")) == "docx"
    assert cs.source_type(Path("a.htm")) == "html"
    assert cs.source_type(Path("a.jpeg")) == "image"
    assert cs.source_type(Path("a.tsv")) == "csv"
    assert cs.source_type(Path("a.xyz")) is None


def test_iter_inputs_skips_hidden_lock_and_output_files(tmp_path):
    src = tmp_path / "in"
    (src / ".git").mkdir(parents=True)
    (src / ".git" / "x.txt").write_text("x", encoding="utf-8")
    (src / ".hidden.txt").write_text("x", encoding="utf-8")
    (src / "~$lock.docx").write_text("x", encoding="utf-8")
    (src / "sub").mkdir()
    (src / "sub" / "b.txt").write_text("x", encoding="utf-8")
    (src / "a.txt").write_text("x", encoding="utf-8")
    out = src / "converted"
    out.mkdir()
    (out / "a.md").write_text("x", encoding="utf-8")
    failed: list[dict] = []
    files = cs.iter_inputs([src, tmp_path / "missing.txt"], out.resolve(), failed)
    assert [f.relative_to(src.resolve()).as_posix() for f in files] == ["a.txt", "sub/b.txt"]
    assert failed == [{"source": str((tmp_path / "missing.txt").resolve()), "error": "not found"}]


def test_decode_text_handles_bom_utf16_and_cp1252():
    assert cs.decode_text("﻿hé".encode()) == ("hé", [])
    assert cs.decode_text("hé".encode("utf-16")) == ("hé", [])
    text, warnings = cs.decode_text("café".encode("cp1252"))
    assert text == "café" and warnings == ["not UTF-8; decoded as cp1252"]


def test_md_table_pads_rows_and_escapes_cells():
    assert cs.md_table([["a", "b"], ["x|y"], ["1\n2", None]]) == ("| a | b |\n|---|---|\n| x\\|y |  |\n| 1<br>2 |  |")


def test_rows_table_keeps_source_row_numbers_and_drops_blank_rows():
    warnings: list[str] = []
    rows = [(1, ["Item", "Cost", ""]), (2, ["Design", "10", ""]), (3, ["", "", ""]), (4, ["Build", "20", ""])]
    assert cs.rows_table(rows, warnings, "Sheet") == (
        "| Row | Item | Cost |\n|---|---|---|\n| 2 | Design | 10 |\n| 4 | Build | 20 |"
    )
    assert warnings == []


# --- transcripts --------------------------------------------------------------------------------

VTT = """﻿WEBVTT
Kind: captions

NOTE this block has no timing line

STYLE
::cue { color: red }

1
00:00:01.000 --> 00:00:03.000 align:start
<v Ana Lima>We need <b>saved</b> carts.</v>

00:00:03.500 --> 00:00:05.000
<v.loud Ana Lima>Mobile first &amp; fast.</v>

01:02:03.900 --> 01:02:05.000
<v Ben>Agreed.</v>

00:02:00.000 --> 00:02:01.000
<v Ana Lima>Back to me.</v>
"""


def test_parse_vtt_reads_voice_tags_entities_and_hour_timestamps():
    cues = cs.parse_cues(VTT)
    assert [(c.start, c.speaker, c.text) for c in cues] == [
        (1.0, "Ana Lima", "We need saved carts."),
        (3.5, "Ana Lima", "Mobile first & fast."),
        (3723.9, "Ben", "Agreed."),
        (120.0, "Ana Lima", "Back to me."),
    ]


def test_render_transcript_merges_consecutive_cues_of_one_speaker_only():
    assert cs.render_transcript(cs.parse_cues(VTT)) == (
        "[00:00:01] Ana Lima: We need saved carts. Mobile first & fast.\n\n"
        "[01:02:03] Ben: Agreed.\n\n"
        "[00:02:00] Ana Lima: Back to me.\n"
    )


def test_parse_srt_with_crlf_and_name_prefixes():
    srt = "1\r\n00:00:02,000 --> 00:00:04,000\r\nAna: Standup\r\nstarts.\r\n\r\n2\r\n00:00:05,5 --> 00:00:06,000\r\n[Ben] Blocked.\r\n"
    cues = cs.parse_cues(srt)
    assert [(c.start, c.speaker, c.text) for c in cues] == [(2.0, "Ana", "Standup starts."), (5.5, "Ben", "Blocked.")]


def test_minute_only_vtt_timestamps():
    cues = cs.parse_cues("WEBVTT\n\n01:05.250 --> 01:06.000\nhello\n")
    assert [(c.start, c.speaker, c.text) for c in cues] == [(65.25, None, "hello")]


def test_cues_without_speaker_are_not_merged():
    cues = [cs.Cue(1, None, "a"), cs.Cue(2, None, "b"), cs.Cue(3, "X", "c"), cs.Cue(4, "X", "d")]
    assert [(c.start, c.speaker, c.text) for c in cs.merge_cues(cues)] == [
        (1, None, "a"),
        (2, None, "b"),
        (3, "X", "c d"),
    ]


def test_split_speaker_ignores_long_prefixes_and_digits():
    assert cs.split_speaker("The plan for this quarter is: ship it") == (None, "The plan for this quarter is: ship it")
    assert cs.split_speaker("10: items") == (None, "10: items")
    assert cs.split_speaker("Speaker 1: hi") == ("Speaker 1", "hi")


def test_format_timestamp():
    assert cs.format_timestamp(0) == "00:00:00"
    assert cs.format_timestamp(3723.9) == "01:02:03"


# --- email --------------------------------------------------------------------------------------


def _message() -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = "Ana Lima <ana@example.com>"
    msg["To"] = "team@example.com"
    msg["Cc"] = "ben@example.com"
    msg["Date"] = "Mon, 02 Nov 2026 09:15:00 +0530"
    msg["Subject"] = "Checkout request"
    msg.set_content("Plain body.\n")
    msg.add_alternative("<p>HTML body</p>", subtype="html")
    return msg


def test_parse_eml_reads_headers_date_and_prefers_plain_text():
    msg = _message()
    msg.add_attachment(b"%PDF-1.4", maintype="application", subtype="pdf", filename="spec.pdf")
    parsed = cs.parse_eml(bytes(msg))
    assert parsed.headers == {
        "From": "Ana Lima <ana@example.com>",
        "To": "team@example.com",
        "Cc": "ben@example.com",
        "Date": "Mon, 02 Nov 2026 09:15:00 +0530",
        "Subject": "Checkout request",
    }
    assert parsed.date == "2026-11-02T09:15:00+05:30"
    assert parsed.text == "Plain body.\n"
    assert parsed.html.strip() == "<p>HTML body</p>"
    assert parsed.attachments == [("spec.pdf", b"%PDF-1.4")]


def test_parse_eml_returns_attached_message_whole_and_counts_inline_images():
    inner = EmailMessage()
    inner["Subject"] = "Earlier thread"
    inner.set_content("Old reply.\n")
    outer = _message()
    outer.add_attachment(inner)
    outer.add_attachment(b"\x89PNG", maintype="image", subtype="png", filename="logo.png", disposition="inline")
    parsed = cs.parse_eml(bytes(outer))
    assert [name for name, _ in parsed.attachments] == ["Earlier thread.eml"]
    assert b"Old reply." in parsed.attachments[0][1]
    assert parsed.inline_skipped == 1
    assert parsed.text == "Plain body.\n"


def test_parse_eml_without_date_or_attachments():
    msg = EmailMessage()
    msg["Subject"] = "Hi"
    msg.set_content("Body\n")
    parsed = cs.parse_eml(bytes(msg))
    assert parsed.date is None and parsed.attachments == [] and parsed.headers == {"Subject": "Hi"}


def test_render_email_lists_headers_then_body():
    doc = cs.render_email(cs.parse_eml(bytes(_message())))
    assert doc.title == "Checkout request"
    assert doc.date == "2026-11-02T09:15:00+05:30"
    assert doc.body.startswith(
        "# Checkout request\n\n- **From:** Ana Lima <ana@example.com>\n- **To:** team@example.com\n"
        "- **Cc:** ben@example.com\n- **Date:** Mon, 02 Nov 2026 09:15:00 +0530\n- **Subject:** Checkout request\n\n"
        "Plain body.\n"
    )
    assert doc.warnings == []


# --- output -------------------------------------------------------------------------------------


def test_render_output_frontmatter_round_trips_through_frontmatter_module():
    doc = cs.Doc("Body\n", date="2026-11-02", warnings=["w: one"])
    text = cs.render_output(
        doc,
        title="T: x",
        source=Path("/abs/a.txt"),
        kind="txt",
        sha="ab" * 32,
        today="2026-12-05",
        extra={},
    )
    front, body = cs.frontmatter.split(text)
    assert cs.frontmatter.load(front) == {
        "title": "T: x",
        "source": "/abs/a.txt",
        "source_type": "txt",
        "sha256": "ab" * 32,
        "converted": "2026-12-05",
        "date": "2026-11-02",
        "warnings": ["w: one"],
    }
    assert body == "\nBody\n"


class _PdfText(str):
    """Stands in for pypdf's TextStringObject, a str subclass the YAML dumper cannot represent."""


class _PdfBytes(bytes):
    """Stands in for pypdf's ByteStringObject."""


def test_plain_text_turns_pdf_metadata_strings_into_plain_str():
    title = cs.plain_text(_PdfText("  Refund policy "))
    assert title == "Refund policy" and type(title) is str
    assert cs.plain_text(_PdfBytes(b"Price list")) == "Price list"
    assert cs.plain_text(_PdfText("   ")) is None and cs.plain_text(None) is None


def test_render_output_dumps_a_pdf_metadata_title(tmp_path):
    doc = cs.Doc("body\n", title=cs.plain_text(_PdfText("Refund policy")))
    text = cs.render_output(
        doc, title=doc.title, source=tmp_path / "spec.pdf", kind="pdf", sha="0" * 64, today="2026-12-12", extra={}
    )
    front, _ = cs.frontmatter.split(text)
    assert cs.frontmatter.load(front)["title"] == "Refund policy"


def test_run_converts_text_and_transcripts_without_third_party_libraries(tmp_path):
    src = tmp_path / "in"
    src.mkdir()
    (src / "notes.txt").write_text("hello\r\nworld\r\n", encoding="utf-8")
    (src / "call.vtt").write_text(VTT, encoding="utf-8")
    (src / "empty.vtt").write_text("WEBVTT\n", encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    run = cs.Run(out, "2026-12-05")
    for path in sorted(src.iterdir()):
        run.converted += run.convert(path)
    assert [Path(e["output"]).name for e in run.converted] == ["call.md", "notes.md"]
    assert run.failed == [{"source": str(src / "empty.vtt"), "error": "ValueError: no timed cues found"}]
    front, body = cs.frontmatter.split((out / "call.md").read_text(encoding="utf-8"))
    fields = cs.frontmatter.load(front)
    assert fields["source_type"] == "vtt" and fields["title"] == "call" and "date" not in fields
    assert body.lstrip().startswith("[00:00:01] Ana Lima:")
    assert (out / "notes.md").read_text(encoding="utf-8").endswith("\nhello\nworld\n")
