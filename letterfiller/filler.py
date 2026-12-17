"""Find and fill {{placeholders}} in Word (.docx) templates, then convert to PDF."""
from __future__ import annotations

import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from docx import Document
from docx.text.paragraph import Paragraph

# A blank is anything written like {{Client Name}} in the template.
PLACEHOLDER = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# --------------------------------------------------------------------------- #
# Walking every paragraph in the document (body, tables, headers, footers,
# text boxes) so no blank is missed.
# --------------------------------------------------------------------------- #
def _paragraphs_in(element, parent):
    for p in element.iter(f"{W_NS}p"):
        yield Paragraph(p, parent)


def _all_paragraphs(doc):
    yield from _paragraphs_in(doc.element.body, doc)
    for section in doc.sections:
        for part in (
            section.header, section.footer,
            section.first_page_header, section.first_page_footer,
            section.even_page_header, section.even_page_footer,
        ):
            if part is not None and not part.is_linked_to_previous:
                yield from _paragraphs_in(part._element, part)


# --------------------------------------------------------------------------- #
# Finding blanks
# --------------------------------------------------------------------------- #
def find_fields(template_path: str | Path) -> list[str]:
    """Return the unique blank names in the template, in the order they appear."""
    doc = Document(str(template_path))
    seen: dict[str, None] = {}
    for para in _all_paragraphs(doc):
        text = "".join(r.text for r in para.runs)
        for m in PLACEHOLDER.finditer(text):
            seen.setdefault(m.group(1).strip(), None)
    return list(seen)


# --------------------------------------------------------------------------- #
# Filling blanks
# --------------------------------------------------------------------------- #
def _replace_in_paragraph(para: Paragraph, values: dict[str, str]) -> None:
    """Replace placeholders even when Word has split them across several runs.

    The replacement text takes the formatting of the run where the
    placeholder starts, so bold/italic/font in the template is kept.
    """
    runs = para.runs
    if not runs:
        return
    full = "".join(r.text for r in runs)
    matches = list(PLACEHOLDER.finditer(full))
    if not matches:
        return

    # Work from the last match back, so earlier character positions stay valid.
    for m in reversed(matches):
        key = m.group(1).strip()
        if key not in values:
            continue
        new_text = values[key]
        start, end = m.start(), m.end()

        # Map character positions to runs.
        pos = 0
        bounds = []
        for r in runs:
            bounds.append((pos, pos + len(r.text)))
            pos += len(r.text)

        first = True
        for r, (rs, re_) in zip(runs, bounds):
            if re_ <= start or rs >= end:
                continue
            a = max(start, rs) - rs
            b = min(end, re_) - rs
            if first:
                r.text = r.text[:a] + new_text + r.text[b:]
                first = False
            else:
                r.text = r.text[:a] + r.text[b:]
        runs = para.runs  # refresh after edits



def fill_template(template_path: str | Path, values: dict[str, str], out_docx: str | Path) -> Path:
    doc = Document(str(template_path))
    for para in _all_paragraphs(doc):
        _replace_in_paragraph(para, values)
    out_docx = Path(out_docx)
    doc.save(str(out_docx))
    return out_docx


# --------------------------------------------------------------------------- #
# PDF conversion
# --------------------------------------------------------------------------- #
def _find_soffice() -> str | None:
    for name in ("soffice", "libreoffice"):
        p = shutil.which(name)
        if p:
            return p
    for p in (
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    ):
        if Path(p).exists():
            return p
    return None


def to_pdf(docx_path: str | Path, pdf_path: str | Path) -> Path:
    """Convert with Microsoft Word if available (Windows/Mac), else LibreOffice."""
    docx_path, pdf_path = Path(docx_path), Path(pdf_path)
    errors = []

    if platform.system() in ("Windows", "Darwin"):
        try:
            from docx2pdf import convert

            convert(str(docx_path), str(pdf_path))
            if pdf_path.exists():
                return pdf_path
        except Exception as e:  # Word not installed, etc.
            errors.append(f"Word: {e}")

    soffice = _find_soffice()
    if soffice:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", tmp, str(docx_path)],
                check=True, capture_output=True, timeout=120,
            )
            produced = Path(tmp) / (docx_path.stem + ".pdf")
            shutil.move(str(produced), str(pdf_path))
            return pdf_path
    errors.append("LibreOffice not found")

    raise RuntimeError(
        "Could not make a PDF. Install Microsoft Word or LibreOffice (free). " + "; ".join(errors)
    )


# --------------------------------------------------------------------------- #
# File naming
# --------------------------------------------------------------------------- #
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name: str) -> str:
    name = _BAD_CHARS.sub("", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name or "letter"


def unique_path(folder: Path, stem: str, suffix: str) -> Path:
    p = folder / f"{stem}{suffix}"
    n = 2
    while p.exists():
        p = folder / f"{stem} ({n}){suffix}"
        n += 1
    return p
