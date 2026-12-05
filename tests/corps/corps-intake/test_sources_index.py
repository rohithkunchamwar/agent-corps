"""Tests for sources_index.py: row order, note links relative to the index, cell escaping."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/corps/corps-intake/scripts/sources_index.py"
_SPEC = importlib.util.spec_from_file_location("corps_sources_index", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
si = importlib.util.module_from_spec(_SPEC)
sys.modules["corps_sources_index"] = si
_SPEC.loader.exec_module(si)


def _converted(folder: Path, stem: str, **fields) -> None:
    fields = {"title": stem, "source": f"/x/{stem}", "source_type": "txt", "converted": "2026-12-05", **fields}
    fields.setdefault("warnings", [])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{stem}.md").write_text(si.frontmatter.dump(fields) + "\nbody\n", encoding="utf-8")


def test_build_rows_orders_by_date_then_name_and_links_existing_notes(tmp_path):
    notes = tmp_path / "intake" / "notes"
    notes.mkdir(parents=True)
    (notes / "mail.md").write_text("note", encoding="utf-8")
    sources = [
        {"stem": "zeta", "title": "Zeta", "source_type": "txt", "converted": "2026-12-05", "warnings": []},
        {
            "stem": "mail",
            "title": "Re: a|b",
            "source_type": "eml",
            "date": "2026-11-02T09:15:00+00:00",
            "converted": "2026-12-05",
            "warnings": ["w1", "w2"],
        },
        {"stem": "alpha", "source_type": "docx", "date": "2026-10-01", "converted": "2026-12-05"},
    ]
    rows = si.build_rows(sources, notes, tmp_path / "intake", tmp_path / "intake" / "sources")
    assert rows == [
        ["1", "alpha", "docx", "2026-10-01", "[alpha](sources/alpha.md)", "—", ""],
        [
            "2",
            "Re: a\\|b",
            "eml",
            "2026-11-02T09:15:00+00:00",
            "[mail](sources/mail.md)",
            "[mail](notes/mail.md)",
            "w1; w2",
        ],
        ["3", "Zeta", "txt", "", "[zeta](sources/zeta.md)", "—", ""],
    ]


def test_cli_writes_table_with_links_relative_to_out(tmp_path):
    converted = tmp_path / "raw" / "converted"
    _converted(converted, "call", source_type="vtt", warnings=["no speaker labels found"])
    _converted(converted, "spec doc", source_type="pdf", date="2026-11-01")
    notes = tmp_path / "feature" / "intake" / "notes"
    notes.mkdir(parents=True)
    (notes / "spec doc.md").write_text("note", encoding="utf-8")
    out = tmp_path / "feature" / "intake" / "sources.md"
    assert si.main(["--converted", str(converted), "--notes", str(notes), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == (
        "# Sources\n\n"
        "| # | Title | Type | Date | Converted | Note | Warnings |\n"
        "|---|---|---|---|---|---|---|\n"
        "| 1 | spec doc | pdf | 2026-11-01 | [spec doc](<../../raw/converted/spec doc.md>) | [spec doc](<notes/spec doc.md>) |  |\n"
        "| 2 | call | vtt |  | [call](../../raw/converted/call.md) | — | no speaker labels found |\n"
    )


def test_notes_outside_the_index_folder_get_a_dotdot_link(tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "a.md").write_text("n", encoding="utf-8")
    rows = si.build_rows([{"stem": "a"}], notes, tmp_path / "intake", tmp_path / "intake")
    assert rows[0][5] == "[a](../notes/a.md)"


def test_file_without_frontmatter_still_gets_a_row(tmp_path):
    converted = tmp_path / "c"
    converted.mkdir()
    (converted / "loose.md").write_text("no frontmatter\n", encoding="utf-8")
    source = si.read_source(converted / "loose.md")
    assert si.build_rows([source], tmp_path, tmp_path, tmp_path)[0] == [
        "1",
        "loose",
        "",
        "",
        "[loose](loose.md)",
        "—",
        "no readable frontmatter",
    ]


def test_missing_converted_folder_fails(tmp_path):
    assert (
        si.main(["--converted", str(tmp_path / "nope"), "--notes", str(tmp_path), "--out", str(tmp_path / "s.md")]) == 1
    )
