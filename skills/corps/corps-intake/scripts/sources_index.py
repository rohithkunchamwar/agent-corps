#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Write the intake's sources index from the converted files' frontmatter.

    uv run sources_index.py --converted <dir> --notes <dir> --out <file>

The index is a Markdown table, `# | Title | Type | Date | Converted | Note | Warnings`, one row per
`<converted>/*.md`: dated sources first in date order, then undated ones by file name. `Converted`
links the converted file; `Note` links `<notes>/<stem>.md` when that note exists, else shows `—`. Links are relative to the folder of
`--out`. stdout: {"output": <file>, "rows": n}.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontmatter  # noqa: E402

HEADER = ("#", "Title", "Type", "Date", "Converted", "Note", "Warnings")


def read_source(path: Path) -> dict:
    """The frontmatter fields of one converted file, with `stem`; files without frontmatter get only a warning."""
    text = path.read_text(encoding="utf-8-sig")
    try:
        fields = frontmatter.load(frontmatter.split(text)[0])
    except ValueError:
        fields = {"warnings": ["no readable frontmatter"]}
    fields["stem"] = path.stem
    return fields


def cell(value: object) -> str:
    if isinstance(value, list):
        value = "; ".join(str(v) for v in value)
    text = "" if value is None else str(value)
    return " ".join(text.split()).replace("|", "\\|")


def link(target: Path, base: Path) -> str:
    rel = Path(os.path.relpath(target, base)).as_posix()
    return f"[{target.stem}](<{rel}>)" if " " in rel else f"[{target.stem}]({rel})"


def build_rows(sources: list[dict], notes_dir: Path, base: Path, converted_dir: Path) -> list[list[str]]:
    """Table rows (without header) for the given frontmatter dicts, numbered from 1."""
    ordered = sorted(sources, key=lambda s: (not s.get("date"), str(s.get("date") or ""), s["stem"]))
    rows = []
    for number, src in enumerate(ordered, 1):
        note = notes_dir / f"{src['stem']}.md"
        rows.append(
            [
                str(number),
                cell(src.get("title") or src["stem"]),
                cell(src.get("source_type")),
                cell(src.get("date")),
                link(converted_dir / f"{src['stem']}.md", base),
                link(note, base) if note.is_file() else "—",
                cell(src.get("warnings")),
            ]
        )
    return rows


def render_table(rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(HEADER) + " |", "|" + "---|" * len(HEADER)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the intake sources index.")
    parser.add_argument("--converted", required=True, type=Path, help="folder of converted .md files")
    parser.add_argument("--notes", required=True, type=Path, help="folder of bmad-ingest notes")
    parser.add_argument("--out", required=True, type=Path, help="index file to write")
    args = parser.parse_args(argv)
    if not args.converted.is_dir():
        print(json.dumps({"error": f"not a folder: {args.converted}"}), file=sys.stderr)
        return 1
    out = args.out.resolve()
    sources = [read_source(p) for p in sorted(args.converted.resolve().glob("*.md"))]
    rows = build_rows(sources, args.notes.resolve(), out.parent, args.converted.resolve())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("# Sources\n\n" + render_table(rows), encoding="utf-8", newline="\n")
    print(json.dumps({"output": str(out), "rows": len(rows)}))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
