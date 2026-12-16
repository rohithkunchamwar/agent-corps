#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "pyyaml>=6.0.2,<7",
#   "python-docx>=1.2,<2",
#   "python-pptx>=1.0.2,<2",
#   "pypdf>=5,<8",
#   "openpyxl>=3.1.5,<4",
#   "extract-msg>=0.55,<1",
#   "markdownify>=1.2,<2",
#   "beautifulsoup4>=4.12,<5",
# ]
# ///
"""Convert requester sources to Markdown that keeps its citation anchors.

    uv run convert_sources.py --out <dir> [--no-gitignore] <input>...

Inputs are files or folders (walked recursively, hidden files skipped). Each input becomes
`<dir>/<stem>.md` (`-2`, `-3` on a name collision) with frontmatter: title, source, source_type,
sha256, converted, date (when the content states one) and warnings. Slide numbers, page numbers,
spreadsheet rows, transcript timestamps and speakers, and email headers stay in the text.
Email attachments are saved to `<dir>/<stem>.attachments/` and converted one level deep.

stdout: {"converted": [{"source", "output", "type", "warnings"}], "failed": [{"source", "error"}]}.
Exit 1 when anything failed; everything convertible is still converted.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import email
import email.policy
import email.utils
import hashlib
import html
import io
import json
import os
import re
import shutil
import sys
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import frontmatter  # noqa: E402

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".svg", ".heic"}
SOURCE_TYPES = {
    ".docx": "docx",
    ".pptx": "pptx",
    ".pdf": "pdf",
    ".xlsx": "xlsx",
    ".xlsm": "xlsx",
    ".csv": "csv",
    ".tsv": "csv",
    ".html": "html",
    ".htm": "html",
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
    ".vtt": "vtt",
    ".srt": "srt",
    ".eml": "eml",
    ".msg": "msg",
    **{suffix: "image" for suffix in IMAGE_SUFFIXES},
}
MAX_SHEET_ROWS = 2000


@dataclass
class Doc:
    body: str
    title: str | None = None
    date: str | None = None
    warnings: list[str] = field(default_factory=list)
    attachments: list[tuple[str, bytes]] = field(default_factory=list)


def source_type(path: Path) -> str | None:
    return SOURCE_TYPES.get(path.suffix.lower())


# --- naming -------------------------------------------------------------------------------------


def unique_stem(stem: str, taken: set[str]) -> str:
    """Return `stem`, or `stem-2`, `stem-3`... the first not in `taken` (case-insensitive), and reserve it."""
    candidate, n = stem, 1
    while candidate.casefold() in taken:
        n += 1
        candidate = f"{stem}-{n}"
    taken.add(candidate.casefold())
    return candidate


def unique_name(name: str, taken: set[str]) -> str:
    """`unique_stem` for a file name, keeping its suffix: `a.pdf`, `a-2.pdf`."""
    path = Path(name)
    stem, suffix = (path.stem, path.suffix) if path.stem else (name, "")
    candidate, n = name, 1
    while candidate.casefold() in taken:
        n += 1
        candidate = f"{stem}-{n}{suffix}"
    taken.add(candidate.casefold())
    return candidate


def safe_filename(name: str) -> str:
    """A file name an attachment can be saved under: no directories, no characters Windows rejects."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", name).strip(" .")
    return name or "attachment"


def iter_inputs(inputs: list[Path], out_dir: Path, failed: list[dict]) -> list[Path]:
    """Files named directly, plus every file under a named folder except hidden ones and the output folder."""
    files: list[Path] = []
    for raw in inputs:
        path = raw.resolve()
        if not path.exists():
            failed.append({"source": str(path), "error": "not found"})
        elif path.is_dir():
            for found in sorted(path.rglob("*")):
                rel = found.relative_to(path).parts
                if not found.is_file() or any(part.startswith((".", "~$")) for part in rel):
                    continue
                if found == out_dir or out_dir in found.parents:
                    continue
                files.append(found)
        else:
            files.append(path)
    return files


# --- shared helpers -----------------------------------------------------------------------------


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_text(data: bytes) -> tuple[str, list[str]]:
    """Decode text bytes: UTF-16 by BOM, else UTF-8 (BOM dropped), else cp1252 with a warning."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16"), []
    try:
        return data.decode("utf-8-sig"), []
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), ["not UTF-8; decoded as cp1252"]


def md_cell(value: object) -> str:
    text = "" if value is None else str(value)
    return text.replace("\r\n", "\n").replace("|", "\\|").replace("\n", "<br>").strip()


def md_table(rows: list[list[str]]) -> str:
    """A Markdown table with the first row as header; rows are padded to the widest."""
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    rows = [[md_cell(c) for c in row] + [""] * (width - len(row)) for row in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    lines += ["| " + " | ".join(row) + " |" for row in rows[1:]]
    return "\n".join(lines)


def iso_date(value: object) -> str | None:
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, dt.date):
        return value.isoformat()
    return None


def tidy(text: str) -> str:
    text = re.sub(r"[ \t]+\n", "\n", text.replace("\r\n", "\n"))
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def html_to_md(markup: str) -> tuple[str, str | None]:
    """Markdown for an HTML document, and its <title>."""
    from bs4 import BeautifulSoup
    from markdownify import markdownify

    soup = BeautifulSoup(markup, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else None
    for tag in soup(["script", "style", "noscript", "head"]):
        tag.decompose()
    root = soup.body or soup
    return tidy(markdownify(str(root), heading_style="ATX", bullets="-")), title or None


# --- transcripts --------------------------------------------------------------------------------


@dataclass
class Cue:
    start: float
    speaker: str | None
    text: str


_TS = r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})"
_TIMING = re.compile(rf"^\s*{_TS}\s*-->\s*{_TS}")
_VOICE = re.compile(r"<v(?:\.[^\s>]+)*\s+([^>]+)>")
_TAG = re.compile(r"</?[^>]+>")
_SPEAKER_PREFIX = re.compile(r"^([^\s:\d][^:]{0,39}):\s+(\S.*)$", re.DOTALL)
_BRACKET_SPEAKER = re.compile(r"^\[([^\]\d][^\]]{0,39})\]\s*(\S.*)$", re.DOTALL)


def _seconds(h: str | None, m: str, s: str, frac: str) -> float:
    return int(h or 0) * 3600 + int(m) * 60 + int(s) + int(frac.ljust(3, "0")) / 1000


def split_speaker(payload: str) -> tuple[str | None, str]:
    """The speaker of a cue payload (a WebVTT `<v Name>` tag, `Name: text` or `[Name] text`) and its plain text."""
    voice = _VOICE.search(payload)
    text = html.unescape(_TAG.sub("", payload))
    text = " ".join(line.strip() for line in text.splitlines() if line.strip())
    if voice:
        return voice.group(1).strip(), text
    for pattern in (_SPEAKER_PREFIX, _BRACKET_SPEAKER):
        match = pattern.match(text)
        if match and len(match.group(1).split()) <= 4:
            return match.group(1).strip(), match.group(2).strip()
    return None, text


def parse_cues(text: str) -> list[Cue]:
    """Cues of a WebVTT or SRT file, in file order. Blocks without a timing line (headers, NOTE, STYLE) are skipped."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    cues: list[Cue] = []
    for block in re.split(r"\n[ \t]*\n", text):
        lines = block.split("\n")
        for i, line in enumerate(lines):
            timing = _TIMING.match(line)
            if timing:
                payload = "\n".join(lines[i + 1 :]).strip()
                if payload:
                    speaker, words = split_speaker(payload)
                    if words:
                        cues.append(Cue(_seconds(*timing.groups()[:4]), speaker, words))
                break
    return cues


def merge_cues(cues: list[Cue]) -> list[Cue]:
    """Join consecutive cues by the same named speaker; cues without a speaker stay separate."""
    merged: list[Cue] = []
    for cue in cues:
        if merged and cue.speaker and merged[-1].speaker == cue.speaker:
            merged[-1] = Cue(merged[-1].start, cue.speaker, f"{merged[-1].text} {cue.text}")
        else:
            merged.append(Cue(cue.start, cue.speaker, cue.text))
    return merged


def format_timestamp(seconds: float) -> str:
    whole = int(seconds)
    return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d}"


def render_transcript(cues: list[Cue]) -> str:
    """One paragraph per merged cue: `[hh:mm:ss] Speaker: text`."""
    lines = []
    for cue in merge_cues(cues):
        who = f"{cue.speaker}: " if cue.speaker else ""
        lines.append(f"[{format_timestamp(cue.start)}] {who}{cue.text}")
    return "\n\n".join(lines) + "\n"


def transcript_doc(path: Path) -> Doc:
    text, warnings = decode_text(path.read_bytes())
    cues = parse_cues(text)
    if not cues:
        raise ValueError("no timed cues found")
    if not any(cue.speaker for cue in cues):
        warnings.append("no speaker labels found")
    return Doc(render_transcript(cues), warnings=warnings)


# --- email --------------------------------------------------------------------------------------

EMAIL_HEADERS = ("From", "To", "Cc", "Date", "Subject")


@dataclass
class EmailDoc:
    headers: dict[str, str]
    date: str | None
    text: str | None
    html: str | None
    attachments: list[tuple[str, bytes]] = field(default_factory=list)
    inline_skipped: int = 0


def _part_text(part) -> str:
    try:
        return part.get_content()
    except (LookupError, UnicodeDecodeError):
        return (part.get_payload(decode=True) or b"").decode("utf-8", errors="replace")


def _email_date(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return email.utils.parsedate_to_datetime(value).isoformat()
    except (TypeError, ValueError, IndexError):
        return None


def parse_eml(data: bytes) -> EmailDoc:
    """Headers, ISO date, text/plain and text/html bodies, and attachments (name, bytes) of an RFC 822 message.

    An attached message is returned whole as one `.eml` attachment. Inline parts that are not the body
    (signature logos and the like) are counted, not returned.
    """
    msg = email.message_from_bytes(data, policy=email.policy.default)
    headers = {name: str(msg[name]) for name in EMAIL_HEADERS if msg[name] is not None}
    plain = msg.get_body(preferencelist=("plain",))
    rich = msg.get_body(preferencelist=("html",))
    doc = EmailDoc(
        headers=headers,
        date=_email_date(msg["Date"]),
        text=_part_text(plain) if plain is not None else None,
        html=_part_text(rich) if rich is not None else None,
    )
    bodies = [part for part in (plain, rich) if part is not None]

    def collect(part) -> None:
        if part.get_content_type() == "message/rfc822" and part is not msg:
            inner = part.get_payload(0) if part.is_multipart() else part.get_content()
            subject = inner.get("Subject") or "attached-message"
            doc.attachments.append((part.get_filename() or f"{subject}.eml", inner.as_bytes()))
            return
        if part.is_multipart():
            for sub in part.iter_parts():
                collect(sub)
            return
        if any(part is body for body in bodies):
            return
        disposition = part.get_content_disposition()
        if disposition == "attachment" or (part.get_filename() and disposition != "inline"):
            name = part.get_filename() or f"attachment-{len(doc.attachments) + 1}"
            doc.attachments.append((name, part.get_payload(decode=True) or b""))
        elif disposition == "inline" or part.get_content_maintype() == "image":
            doc.inline_skipped += 1

    collect(msg)
    return doc


def render_email(doc: EmailDoc) -> Doc:
    """Subject heading, header list, then the text/plain body (HTML converted when there is no plain body)."""
    warnings: list[str] = []
    lines = [f"# {doc.headers.get('Subject') or '(no subject)'}", ""]
    lines += [f"- **{name}:** {doc.headers[name]}" for name in EMAIL_HEADERS if doc.headers.get(name)]
    if doc.text is not None and doc.text.strip():
        body = doc.text
    elif doc.html:
        body, _ = html_to_md(doc.html)
        warnings.append("no text/plain body; converted from HTML")
    else:
        body = ""
        warnings.append("empty body")
    if doc.inline_skipped:
        warnings.append(f"{doc.inline_skipped} inline image(s) skipped")
    return Doc(
        "\n".join(lines) + "\n\n" + tidy(body),
        title=doc.headers.get("Subject"),
        date=doc.date,
        warnings=warnings,
        attachments=doc.attachments,
    )


def eml_doc(path: Path) -> Doc:
    return render_email(parse_eml(path.read_bytes()))


def msg_doc(path: Path) -> Doc:
    import extract_msg

    msg = extract_msg.openMsg(str(path))
    try:
        sent = getattr(msg, "date", None)
        headers = {
            "From": getattr(msg, "sender", None),
            "To": getattr(msg, "to", None),
            "Cc": getattr(msg, "cc", None),
            "Date": email.utils.format_datetime(sent) if isinstance(sent, dt.datetime) else sent,
            "Subject": getattr(msg, "subject", None),
        }
        rich = getattr(msg, "htmlBody", None)
        doc = EmailDoc(
            headers={k: str(v) for k, v in headers.items() if v},
            date=sent.isoformat() if isinstance(sent, dt.datetime) else _email_date(sent),
            text=getattr(msg, "body", None),
            html=rich.decode("utf-8", errors="replace") if isinstance(rich, bytes) else rich,
        )
        extra: list[str] = []
        for att in getattr(msg, "attachments", []):
            name = getattr(att, "longFilename", None) or getattr(att, "shortFilename", None) or "attachment"
            data = att.data
            if isinstance(data, bytes):
                doc.attachments.append((name, data))
            elif hasattr(data, "exportBytes"):
                subject = getattr(data, "subject", None) or "attached-message"
                doc.attachments.append((f"{subject}.msg", data.exportBytes()))
            else:
                extra.append(f"attachment {name} could not be extracted")
    finally:
        msg.close()
    result = render_email(doc)
    result.warnings += extra
    return result


# --- Word ---------------------------------------------------------------------------------------

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
_HEADING = re.compile(r"^heading\s*(\d)$", re.IGNORECASE)


class _DocxContext:
    def __init__(self, document) -> None:
        self.styles = {s.style_id: s.name or "" for s in document.styles}
        self.links = {rid: rel.target_ref for rid, rel in document.part.rels.items() if rel.is_external}
        self.formats: dict[tuple[str, str], str] = {}
        try:
            numbering = document.part.numbering_part.element
        except (KeyError, NotImplementedError):
            numbering = None
        if numbering is not None:
            abstract = {}
            for node in numbering.findall(f"{_W}abstractNum"):
                for lvl in node.findall(f"{_W}lvl"):
                    fmt = lvl.find(f"{_W}numFmt")
                    abstract[(node.get(f"{_W}abstractNumId"), lvl.get(f"{_W}ilvl"))] = (
                        fmt.get(f"{_W}val") if fmt is not None else "bullet"
                    )
            for num in numbering.findall(f"{_W}num"):
                ref = num.find(f"{_W}abstractNumId")
                if ref is not None:
                    for (aid, ilvl), fmt in abstract.items():
                        if aid == ref.get(f"{_W}val"):
                            self.formats[(num.get(f"{_W}numId"), ilvl)] = fmt
        self.insertions = self.deletions = self.images = 0


def _docx_runs(segments: list[tuple[str, bool, bool]]) -> str:
    """Merge adjacent runs of the same formatting, then wrap bold/italic text."""
    merged: list[list] = []
    for text, bold, italic in segments:
        if merged and merged[-1][1:] == [bold, italic]:
            merged[-1][0] += text
        else:
            merged.append([text, bold, italic])
    out = []
    for text, bold, italic in merged:
        core = text.strip()
        mark = ("**" if bold else "") + ("*" if italic else "")
        if core and mark:
            lead, trail = text[: len(text) - len(text.lstrip())], text[len(text.rstrip()) :]
            text = f"{lead}{mark}{core}{mark[::-1]}{trail}"
        out.append(text)
    return "".join(out)


def _on(rpr, tag: str) -> bool:
    node = rpr.find(f"{_W}{tag}") if rpr is not None else None
    return node is not None and node.get(f"{_W}val") not in ("0", "false", "none")


def _docx_inline(element, ctx: _DocxContext) -> str:
    out: list[str] = []
    segments: list[tuple[str, bool, bool]] = []

    def flush() -> None:
        if segments:
            out.append(_docx_runs(segments))
            segments.clear()

    for child in element.iterchildren():
        tag = child.tag
        if tag == f"{_W}r":
            parts = []
            for node in child.iterchildren():
                name = node.tag
                if name in (f"{_W}t", f"{_W}delText"):
                    parts.append(node.text or "")
                elif name == f"{_W}tab":
                    parts.append(" ")
                elif name in (f"{_W}br", f"{_W}cr"):
                    parts.append("\n")
                elif name == f"{_W}noBreakHyphen":
                    parts.append("-")
                elif name == f"{_W}commentReference":
                    parts.append(f"[^c{node.get(f'{_W}id')}]")
                elif name in (f"{_W}drawing", f"{_W}pict", f"{_W}object"):
                    ctx.images += 1
                    parts.append("[image]")
            rpr = child.find(f"{_W}rPr")
            segments.append(("".join(parts), _on(rpr, "b"), _on(rpr, "i")))
            continue
        flush()
        if tag == f"{_W}hyperlink":
            text = _docx_inline(child, ctx)
            url = ctx.links.get(child.get(f"{_R}id"))
            out.append(f"[{text}]({url})" if url and text.strip() else text)
        elif tag == f"{_W}ins":
            text = _docx_inline(child, ctx)
            if text:
                ctx.insertions += 1
                out.append(f"{{++{text}++}}")
        elif tag == f"{_W}del":
            text = _docx_inline(child, ctx)
            if text:
                ctx.deletions += 1
                out.append(f"{{--{text}--}}")
        elif tag in (f"{_W}smartTag", f"{_W}customXml", f"{_W}fldSimple", f"{_W}sdtContent"):
            out.append(_docx_inline(child, ctx))
        elif tag == f"{_W}sdt":
            content = child.find(f"{_W}sdtContent")
            if content is not None:
                out.append(_docx_inline(content, ctx))
    flush()
    return "".join(out)


def _docx_paragraph(p, ctx: _DocxContext) -> tuple[str, int | None]:
    """The Markdown for one paragraph and its heading level (None when not a heading)."""
    text = _docx_inline(p, ctx).strip()
    if not text:
        return "", None
    ppr = p.find(f"{_W}pPr")
    style_node = ppr.find(f"{_W}pStyle") if ppr is not None else None
    style = ctx.styles.get(style_node.get(f"{_W}val"), "") if style_node is not None else ""
    heading = _HEADING.match(style)
    level = int(heading.group(1)) if heading else (1 if style == "Title" else None)
    if level:
        return f"{'#' * min(level, 6)} {' '.join(text.split())}", level
    num = ppr.find(f"{_W}numPr") if ppr is not None else None
    if num is not None or style.startswith("List"):
        ilvl_node = num.find(f"{_W}ilvl") if num is not None else None
        id_node = num.find(f"{_W}numId") if num is not None else None
        ilvl = ilvl_node.get(f"{_W}val") if ilvl_node is not None else "0"
        fmt = ctx.formats.get((id_node.get(f"{_W}val") if id_node is not None else "", ilvl))
        numbered = fmt not in (None, "bullet", "none") or "Number" in style
        if id_node is not None and id_node.get(f"{_W}val") == "0":
            return text.replace("\n", "  \n"), None
        return f"{'  ' * int(ilvl)}{'1.' if numbered else '-'} {text.replace(chr(10), ' ')}", None
    return text.replace("\n", "  \n"), None


def _docx_table(tbl, ctx: _DocxContext) -> str:
    rows: list[list[str]] = []
    for tr in tbl.findall(f"{_W}tr"):
        row: list[str] = []
        for tc in tr.findall(f"{_W}tc"):
            tcpr = tc.find(f"{_W}tcPr")
            span = tcpr.find(f"{_W}gridSpan") if tcpr is not None else None
            vmerge = tcpr.find(f"{_W}vMerge") if tcpr is not None else None
            texts = []
            if vmerge is None or vmerge.get(f"{_W}val") == "restart":
                for node in tc.iter(f"{_W}p"):
                    para, _ = _docx_paragraph(node, ctx)
                    if para:
                        texts.append(para)
            row.append("<br>".join(t.replace("\n", "<br>").replace("|", "\\|") for t in texts))
            row += [""] * (int(span.get(f"{_W}val")) - 1 if span is not None else 0)
        rows.append(row)
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    lines = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in rows[1:]])


def docx_doc(path: Path) -> Doc:
    import docx

    document = docx.Document(str(path))
    ctx = _DocxContext(document)
    blocks: list[str] = []
    first_heading = None

    def walk(container) -> None:
        nonlocal first_heading
        for child in container.iterchildren():
            if child.tag == f"{_W}p":
                text, level = _docx_paragraph(child, ctx)
                if text:
                    blocks.append(text)
                    if level and first_heading is None:
                        first_heading = text.lstrip("# ")
            elif child.tag == f"{_W}tbl":
                blocks.append(_docx_table(child, ctx))
            elif child.tag in (f"{_W}sdt", f"{_W}customXml"):
                content = child.find(f"{_W}sdtContent")
                walk(content if content is not None else child)

    walk(document.element.body)
    body = _join_blocks(blocks)
    warnings: list[str] = []
    comments = []
    try:
        for comment in document.comments:
            when = iso_date(getattr(comment, "timestamp", None))
            meta = f"**{comment.author or 'unknown'}**" + (f" ({when})" if when else "")
            text = " ".join(comment.text.split())
            comments.append(f"[^c{comment.comment_id}]: {meta}: {text}")
    except (AttributeError, KeyError, NotImplementedError):
        pass
    if comments:
        body += "\n## Comments\n\n" + "\n".join(comments) + "\n"
        warnings.append(f"{len(comments)} comment(s) kept as footnotes [^cN]")
    if ctx.insertions or ctx.deletions:
        warnings.append(
            f"tracked changes shown inline: {ctx.insertions} insertion(s) as {{++text++}}, "
            f"{ctx.deletions} deletion(s) as {{--text--}}"
        )
    if ctx.images:
        warnings.append(f"{ctx.images} embedded image(s) not extracted; marked [image]")
    props = document.core_properties
    return Doc(
        body,
        title=props.title or first_heading,
        date=iso_date(props.modified or props.created),
        warnings=warnings,
    )


def _join_blocks(blocks: list[str]) -> str:
    """Blank lines between blocks, except between consecutive list items."""
    out: list[str] = []
    is_item = re.compile(r"^\s*(?:-|\d+\.) ")
    for block in blocks:
        if out and not (is_item.match(block) and is_item.match(out[-1])):
            out.append("")
        out.append(block)
    return "\n".join(out) + "\n"


# --- PowerPoint ---------------------------------------------------------------------------------


def _pptx_text(paragraph) -> str:
    parts = []
    for run in paragraph.runs:
        address = run.hyperlink.address if run.hyperlink is not None else None
        parts.append(f"[{run.text}]({address})" if address and run.text.strip() else run.text)
    return "".join(parts).replace("\x0b", " ").strip()


def _pptx_shape(shape, counts: dict[str, int]) -> list[str]:
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
        return [line for sub in _by_position(shape.shapes) for line in _pptx_shape(sub, counts)]
    if getattr(shape, "has_table", False) and shape.has_table:
        rows = [[cell.text for cell in row.cells] for row in shape.table.rows]
        return [md_table(rows)]
    if getattr(shape, "has_chart", False) and shape.has_chart:
        counts["charts"] += 1
        chart = shape.chart
        title = chart.chart_title.text_frame.text if chart.has_title and chart.chart_title.has_text_frame else ""
        return [f"*[chart{': ' + title if title else ''}]*"]
    if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
        counts["images"] += 1
        return [f"*[image: {shape.name}]*"]
    if not shape.has_text_frame:
        return []
    paras = [(p.level, _pptx_text(p)) for p in shape.text_frame.paragraphs]
    paras = [(level, text) for level, text in paras if text]
    if len(paras) == 1 and paras[0][0] == 0:
        return [paras[0][1]]
    return ["\n".join(f"{'  ' * level}- {text}" for level, text in paras)] if paras else []


def _by_position(shapes) -> list:
    return sorted(shapes, key=lambda s: (s.top or 0, s.left or 0))


def pptx_doc(path: Path) -> Doc:
    from pptx import Presentation

    deck = Presentation(str(path))
    counts = {"images": 0, "charts": 0}
    blocks: list[str] = []
    hidden: list[int] = []
    first_title = None
    for number, slide in enumerate(deck.slides, 1):
        blocks.append(f"## Slide {number}")
        if slide._element.get("show") in ("0", "false"):
            hidden.append(number)
            blocks.append("*(hidden slide)*")
        title_shape = slide.shapes.title
        title = " ".join(title_shape.text_frame.text.split()) if title_shape is not None else ""
        if title:
            blocks.append(f"### {title}")
            first_title = first_title or title
        for shape in _by_position(slide.shapes):
            if title_shape is not None and shape.shape_id == title_shape.shape_id:
                continue
            blocks += [block for block in _pptx_shape(shape, counts) if block.strip()]
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame is not None:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                blocks += ["### Speaker notes", notes.replace("\x0b", "\n")]
    warnings = []
    if hidden:
        warnings.append(f"hidden slide(s): {', '.join(map(str, hidden))}")
    if counts["images"]:
        warnings.append(f"{counts['images']} image(s) not extracted; marked [image]")
    if counts["charts"]:
        warnings.append(f"{counts['charts']} chart(s) not extracted; marked [chart]")
    props = deck.core_properties
    return Doc(
        "\n\n".join(blocks) + "\n",
        title=props.title or first_title,
        date=iso_date(props.modified or props.created),
        warnings=warnings,
    )


# --- PDF, spreadsheets, HTML, text --------------------------------------------------------------


def plain_text(value: object) -> str | None:
    """A metadata value as a plain, stripped str, or None when empty.

    pypdf returns str and bytes subclasses, which the YAML dumper cannot represent.
    """
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    return str(value).strip() or None


def pdf_doc(path: Path) -> Doc:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("PDF is password protected")
    blocks, empty = [], []
    for number, page in enumerate(reader.pages, 1):
        text = (page.extract_text() or "").strip()
        if not text:
            empty.append(number)
        blocks.append(f"## Page {number}\n\n{text or '*(no extractable text)*'}")
    warnings = []
    if empty and len(empty) == len(blocks):
        warnings.append("no extractable text: likely scanned; needs OCR or a description")
    elif empty:
        warnings.append(f"no extractable text on page(s): {', '.join(map(str, empty))}")
    meta = reader.metadata
    title = created = None
    if meta:
        try:
            title = plain_text(meta.title)
        except (ValueError, TypeError):
            title = None
        try:
            created = meta.creation_date
        except (ValueError, TypeError):
            created = None
    return Doc(tidy("\n\n".join(blocks)), title=title, date=iso_date(created), warnings=warnings)


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, dt.datetime):
        return value.isoformat(sep=" ").removesuffix(" 00:00:00")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def rows_table(rows: list[tuple[int, list[str]]], warnings: list[str], label: str) -> str:
    """A table of (row number, cells), blank rows and trailing blank columns dropped, with a leading Row column."""
    rows = [(n, cells) for n, cells in rows if any(c.strip() for c in cells)]
    if not rows:
        return "*(empty)*"
    width = max(max((i + 1 for i, c in enumerate(cells) if c.strip()), default=0) for _, cells in rows)
    if len(rows) > MAX_SHEET_ROWS:
        warnings.append(f"{label}: only the first {MAX_SHEET_ROWS} of {len(rows)} rows kept")
        rows = rows[:MAX_SHEET_ROWS]
    header_n, header = rows[0]
    table = [["Row", *header[:width]]] + [[str(n), *cells[:width]] for n, cells in rows[1:]]
    if header_n != 1:
        warnings.append(f"{label}: header taken from row {header_n}")
    return md_table(table)


def xlsx_doc(path: Path) -> Doc:
    from openpyxl import load_workbook

    book = load_workbook(str(path), read_only=True, data_only=True)
    warnings: list[str] = []
    blocks = []
    try:
        for sheet in book.worksheets:
            rows = [
                (n, [_cell(v) for v in row]) for n, row in enumerate(sheet.iter_rows(min_row=1, values_only=True), 1)
            ]
            state = "" if sheet.sheet_state == "visible" else f" ({sheet.sheet_state})"
            blocks.append(f"## Sheet: {sheet.title}{state}\n\n{rows_table(rows, warnings, sheet.title)}")
        props = book.properties
    finally:
        book.close()
    return Doc(
        "\n\n".join(blocks) + "\n", title=props.title, date=iso_date(props.modified or props.created), warnings=warnings
    )


def csv_doc(path: Path) -> Doc:
    text, warnings = decode_text(path.read_bytes())
    if path.suffix.lower() == ".tsv":
        delimiter = "\t"
    else:
        try:
            delimiter = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = ","
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    rows = [(n, row) for n, row in enumerate(reader, 1)]
    return Doc(rows_table(rows, warnings, path.name) + "\n", warnings=warnings)


def html_doc(path: Path) -> Doc:
    text, warnings = decode_text(path.read_bytes())
    body, title = html_to_md(text)
    return Doc(body, title=title, warnings=warnings)


def text_doc(path: Path) -> Doc:
    text, warnings = decode_text(path.read_bytes())
    return Doc(tidy(text), warnings=warnings)


def md_doc(path: Path) -> Doc:
    text, warnings = decode_text(path.read_bytes())
    title = None
    try:
        front, body = frontmatter.split(text)
    except ValueError:
        body = text
    else:
        try:
            title = frontmatter.load(front).get("title")
        except ValueError:
            pass
        warnings.append("original frontmatter dropped")
    return Doc(tidy(body), title=title if isinstance(title, str) else None, warnings=warnings)


def image_doc(link: str, title: str) -> Doc:
    href = urllib.parse.quote(link)
    return Doc(
        f"![{title}]({href})\n\n*Description needed: describe this image before ingesting it.*\n",
        warnings=["image: a description is needed"],
    )


CONVERTERS = {
    "docx": docx_doc,
    "pptx": pptx_doc,
    "pdf": pdf_doc,
    "xlsx": xlsx_doc,
    "csv": csv_doc,
    "html": html_doc,
    "txt": text_doc,
    "md": md_doc,
    "vtt": transcript_doc,
    "srt": transcript_doc,
    "eml": eml_doc,
    "msg": msg_doc,
}


# --- orchestration ------------------------------------------------------------------------------


def render_output(doc: Doc, *, title: str, source: Path, kind: str, sha: str, today: str, extra: dict) -> str:
    fields: dict = {"title": title, "source": str(source), "source_type": kind, "sha256": sha, "converted": today}
    if doc.date:
        fields["date"] = doc.date
    fields["warnings"] = list(doc.warnings)
    fields.update(extra)
    return frontmatter.dump(fields) + "\n" + doc.body.lstrip("\n")


class Run:
    def __init__(self, out_dir: Path, today: str) -> None:
        self.out = out_dir
        self.today = today
        self.taken: set[str] = set()
        self.converted: list[dict] = []
        self.failed: list[dict] = []

    def convert(self, source: Path, parent: Path | None = None, stem: str | None = None) -> list[dict]:
        """Convert one file; returns its `converted` entries (the file first, then converted attachments).

        `stem` is an output name reserved earlier; without one the next free name is taken.
        """
        kind = source_type(source)
        if kind is None:
            self.failed.append({"source": str(source), "error": f"unsupported file type: {source.suffix or '(none)'}"})
            return []
        stem = stem or unique_stem(source.stem, self.taken)
        output = self.out / f"{stem}.md"
        try:
            if kind == "image":
                if parent is None:
                    copy = self.out / f"{stem}{source.suffix}"
                    shutil.copyfile(source, copy)
                    link = copy.name
                else:
                    link = Path(os.path.relpath(source, self.out)).as_posix()
                doc = image_doc(link, source.stem)
            else:
                doc = CONVERTERS[kind](source)
            entries = self._attachments(doc, stem, source, nested=parent is not None)
            extra = {"attached_to": str(parent)} if parent is not None else {}
            text = render_output(
                doc,
                title=doc.title or source.stem,
                source=source,
                kind=kind,
                sha=sha256_of(source),
                today=self.today,
                extra=extra,
            )
            output.write_text(text, encoding="utf-8", newline="\n")
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the batch
            self.taken.discard(stem.casefold())
            self.failed.append({"source": str(source), "error": f"{type(exc).__name__}: {exc}"})
            return []
        entry = {"source": str(source), "output": str(output), "type": kind, "warnings": doc.warnings}
        return [entry, *entries]

    def _attachments(self, doc: Doc, stem: str, source: Path, *, nested: bool) -> list[dict]:
        """Save an email's attachments, convert them (top-level emails only), and list them in its body."""
        if not doc.attachments:
            return []
        if nested:
            names = ", ".join(name for name, _ in doc.attachments)
            doc.warnings.append(f"attachments of an attached message not extracted: {names}")
            return []
        folder = self.out / f"{stem}.attachments"
        folder.mkdir(exist_ok=True)
        taken: set[str] = set()
        entries: list[dict] = []
        lines = ["", "## Attachments", ""]
        for name, data in doc.attachments:
            saved = folder / unique_name(safe_filename(name), taken)
            saved.write_bytes(data)
            raw_link = urllib.parse.quote(Path(os.path.relpath(saved, self.out)).as_posix())
            converted = self.convert(saved, parent=source) if source_type(saved) else []
            if converted:
                entries += converted
                md_name = Path(converted[0]["output"]).name
                lines.append(f"- [{saved.name}]({raw_link}), converted to [{md_name}]({urllib.parse.quote(md_name)})")
            else:
                lines.append(f"- [{saved.name}]({raw_link}), not converted")
                reason = "failed to convert" if source_type(saved) else "unsupported type"
                doc.warnings.append(f"attachment {saved.name} not converted: {reason}")
        doc.body = doc.body.rstrip("\n") + "\n" + "\n".join(lines) + "\n"
        return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert requester sources to cited Markdown.")
    parser.add_argument("--out", required=True, type=Path, help="folder for the converted .md files")
    parser.add_argument("--no-gitignore", action="store_true", help="do not write <out>/.gitignore")
    parser.add_argument("inputs", nargs="+", type=Path, help="files or folders to convert")
    args = parser.parse_args(argv)
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ignore = out / ".gitignore"
    if not args.no_gitignore and not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8", newline="\n")
    run = Run(out, dt.date.today().isoformat())
    files = iter_inputs(args.inputs, out, run.failed)
    # Inputs claim their names before any email attachment can, so their outputs do not depend on order.
    stems = {path: unique_stem(path.stem, run.taken) for path in files if source_type(path)}
    for path in files:
        run.converted += run.convert(path, stem=stems.get(path))
    print(json.dumps({"converted": run.converted, "failed": run.failed}, indent=2, ensure_ascii=False))
    return 1 if run.failed else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
