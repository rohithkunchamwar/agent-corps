# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "python-docx>=1.2,<2",
#   "python-pptx>=1.0.2,<2",
#   "openpyxl>=3.1.5,<4",
# ]
# ///
"""Build small sample sources for the convert_sources.py end-to-end tests.

    uv run build_fixtures.py <dir>

Writes requirements.docx, deck.pptx, budget.xlsx, spec.pdf, kickoff.vtt, standup.srt, notes.csv,
page.html, plain.txt, photo.png, request.eml (attaching a PDF, a PNG and a .zip) and two files that
share the stem `dup` in subfolders.
"""

from __future__ import annotations

import datetime as dt
import sys
from email.message import EmailMessage
from pathlib import Path

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082"
)


def build_docx(path: Path) -> None:
    import docx
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    document = docx.Document()
    document.core_properties.title = "Checkout requirements"
    document.core_properties.modified = dt.datetime(2026, 11, 2, 9, 30)
    document.add_heading("Checkout requirements", level=1)
    intro = document.add_paragraph("The shopper must be able to ")
    bold = intro.add_run("save a cart")
    bold.bold = True
    intro.add_run(" for later.")
    document.add_heading("Scope", level=2)
    document.add_paragraph("Guest checkout", style="List Bullet")
    document.add_paragraph("Saved cards", style="List Bullet")
    document.add_paragraph("Confirm the order", style="List Number")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Field", "Rule"
    table.cell(1, 0).text, table.cell(1, 1).text = "Email", "Required"
    changed = document.add_paragraph("Limit is ")
    ins = OxmlElement("w:ins")
    for key, value in (("w:id", "1"), ("w:author", "Ana"), ("w:date", "2026-11-02T00:00:00Z")):
        ins.set(qn(key), value)
    run = OxmlElement("w:r")
    text = OxmlElement("w:t")
    text.text = "ten items"
    run.append(text)
    ins.append(run)
    changed._p.append(ins)
    deleted = OxmlElement("w:del")
    for key, value in (("w:id", "2"), ("w:author", "Ana"), ("w:date", "2026-11-02T00:00:00Z")):
        deleted.set(qn(key), value)
    run = OxmlElement("w:r")
    gone = OxmlElement("w:delText")
    gone.text = "five items"
    run.append(gone)
    deleted.append(run)
    changed._p.append(deleted)
    commented = document.add_paragraph()
    target = commented.add_run("Ship by Q1.")
    document.add_comment(target, text="Is Q1 realistic?", author="Ben", initials="B")
    document.save(str(path))


def build_pptx(path: Path) -> None:
    from pptx import Presentation
    from pptx.util import Inches

    deck = Presentation()
    deck.core_properties.title = "Roadmap"
    first = deck.slides.add_slide(deck.slide_layouts[1])
    first.shapes.title.text = "Why now"
    body = first.placeholders[1].text_frame
    body.text = "Cart abandonment is 70%"
    sub = body.add_paragraph()
    sub.text = "Mobile is worst"
    sub.level = 1
    first.notes_slide.notes_text_frame.text = "Mention the Q3 survey."
    second = deck.slides.add_slide(deck.slide_layouts[5])
    second.shapes.title.text = "Plan"
    shape = second.shapes.add_table(2, 2, Inches(1), Inches(2), Inches(4), Inches(1))
    grid = shape.table
    grid.cell(0, 0).text, grid.cell(0, 1).text = "Phase", "Month"
    grid.cell(1, 0).text, grid.cell(1, 1).text = "Beta", "March"
    deck.save(str(path))


def build_xlsx(path: Path) -> None:
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "Budget"
    sheet.append(["Item", "Cost"])
    sheet.append(["Design", 1200])
    sheet.append([])
    sheet.append(["Build", 3400.0])
    book.save(str(path))


def build_pdf(path: Path) -> None:
    """A one-page PDF with a line of text and an Info title, xref offsets computed by hand."""
    stream = b"BT /F1 12 Tf 72 720 Td (Refunds within 30 days) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Title (Refund policy) >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info 6 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    path.write_bytes(bytes(out))


def build_eml(path: Path, pdf: Path) -> None:
    msg = EmailMessage()
    msg["From"] = "Ana Lima <ana@example.com>"
    msg["To"] = "team@example.com"
    msg["Cc"] = "ben@example.com"
    msg["Date"] = "Mon, 02 Nov 2026 09:15:00 +0000"
    msg["Subject"] = "Checkout request"
    msg.set_content("Please add saved carts.\nCall me on +1 415 555 0100.\n")
    msg.add_alternative("<p>Please add <b>saved carts</b>.</p>", subtype="html")
    msg.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename="spec.pdf")
    msg.add_attachment(PNG, maintype="image", subtype="png", filename="mock.png")
    msg.add_attachment(b"PK\x05\x06" + b"\0" * 18, maintype="application", subtype="zip", filename="bundle.zip")
    path.write_bytes(bytes(msg))


VTT = """WEBVTT

NOTE recorded in Teams

00:00:01.000 --> 00:00:03.000
<v Ana Lima>We need saved carts.</v>

00:00:03.500 --> 00:00:05.000
<v Ana Lima>Mobile first.</v>

00:01:10.000 --> 00:01:12.000
<v Ben>Agreed.</v>
"""

SRT = """1
00:00:02,000 --> 00:00:04,000
Ana: Standup starts.

2
00:00:05,000 --> 00:00:06,500
Ben: Blocked on the API.
"""


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    build_docx(out / "requirements.docx")
    build_pptx(out / "deck.pptx")
    build_xlsx(out / "budget.xlsx")
    build_pdf(out / "spec.pdf")
    build_eml(out / "request.eml", out / "spec.pdf")
    (out / "kickoff.vtt").write_text(VTT, encoding="utf-8", newline="\n")
    (out / "standup.srt").write_text(SRT, encoding="utf-8", newline="\n")
    (out / "notes.csv").write_text("name,role\nAna,PM\nBen,Dev\n", encoding="utf-8", newline="\n")
    (out / "page.html").write_text(
        "<html><head><title>Policy</title><script>x()</script></head><body><h2>Returns</h2><p>30 days.</p></body></html>",
        encoding="utf-8",
        newline="\n",
    )
    (out / "plain.txt").write_text("Key AKIAABCDEFGHIJKLMNOP leaked.\n", encoding="utf-8", newline="\n")
    (out / "photo.png").write_bytes(PNG)
    for sub in ("a", "b"):
        (out / sub).mkdir(exist_ok=True)
        (out / sub / "dup.txt").write_text(f"from {sub}\n", encoding="utf-8", newline="\n")
    (out / "a" / ".hidden.txt").write_text("skip me\n", encoding="utf-8", newline="\n")
    (out / "unknown.xyz").write_text("?\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
