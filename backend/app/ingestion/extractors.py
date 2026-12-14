"""Document extractors for PDF, DOCX, TXT, CSV, and PPTX preserving page/slide references."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ExtractedPage:
    page_number: int
    text: str
    section_title: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractionResult:
    pages: List[ExtractedPage]
    page_count: int
    extractor_used: str
    metadata: Dict[str, Any] = field(default_factory=dict)


def extract_document(file_path: Path, file_ext: str) -> ExtractionResult:
    ext = file_ext.lower()
    if ext == ".pdf":
        return _extract_pdf(file_path)
    if ext == ".docx":
        return _extract_docx(file_path)
    if ext == ".pptx":
        return _extract_pptx(file_path)
    if ext == ".csv":
        return _extract_csv(file_path)
    if ext == ".txt":
        return _extract_txt(file_path)
    raise ValueError(f"Unsupported file extension: {ext}")


def _extract_pdf(file_path: Path) -> ExtractionResult:
    # Prefer PyMuPDF (fitz) when installed; fallback to pypdf
    try:
        import fitz  # type: ignore

        pages: List[ExtractedPage] = []
        with fitz.open(str(file_path)) as doc:
            for idx, page in enumerate(doc, start=1):
                txt = (page.get_text("text") or "").strip()
                if txt:
                    pages.append(ExtractedPage(page_number=idx, text=txt))
            total = len(doc)
        if pages:
            return ExtractionResult(pages=pages, page_count=total, extractor_used="pymupdf")
    except ImportError:
        pass
    except Exception as exc:
        logger.warning(f"PyMuPDF failed on {file_path.name}: {exc}")

    # Fallback: pypdf
    from pypdf import PdfReader

    reader = PdfReader(str(file_path))
    pages = []
    for idx, page in enumerate(reader.pages, start=1):
        txt = (page.extract_text() or "").strip()
        if txt:
            pages.append(ExtractedPage(page_number=idx, text=txt))
    return ExtractionResult(pages=pages, page_count=len(reader.pages), extractor_used="pypdf")


def _extract_docx(file_path: Path) -> ExtractionResult:
    from docx import Document

    doc = Document(str(file_path))
    blocks: List[str] = []
    current_heading = ""
    pages: List[ExtractedPage] = []
    pseudo_page = 1

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        if "heading" in style_name:
            if blocks:
                pages.append(ExtractedPage(page_number=pseudo_page, text="\n".join(blocks), section_title=current_heading))
                blocks = []
                pseudo_page += 1
            current_heading = text
        blocks.append(text)

    for table in doc.tables:
        rows_txt = []
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                rows_txt.append(" | ".join(cells))
        if rows_txt:
            blocks.append("\n".join(rows_txt))

    if blocks:
        pages.append(ExtractedPage(page_number=pseudo_page, text="\n".join(blocks), section_title=current_heading))

    return ExtractionResult(pages=pages, page_count=max(1, len(pages)), extractor_used="python-docx")


def _extract_pptx(file_path: Path) -> ExtractionResult:
    from pptx import Presentation

    prs = Presentation(str(file_path))
    pages: List[ExtractedPage] = []
    for idx, slide in enumerate(prs.slides, start=1):
        parts: List[str] = []
        title = ""
        if slide.shapes.title and slide.shapes.title.text:
            title = slide.shapes.title.text.strip()
        for shape in slide.shapes:
            if shape.has_text_frame:
                txt = shape.text_frame.text.strip()
                if txt:
                    parts.append(txt)
            if shape.has_table:
                for row in shape.table.rows:
                    parts.append(" | ".join(c.text.strip() for c in row.cells))
        if parts:
            pages.append(ExtractedPage(page_number=idx, text="\n".join(parts), section_title=title))
    return ExtractionResult(pages=pages, page_count=len(prs.slides), extractor_used="python-pptx")


def _extract_csv(file_path: Path) -> ExtractionResult:
    raw = file_path.read_text(encoding="utf-8", errors="replace")
    reader = csv.reader(io.StringIO(raw))
    rows = list(reader)
    if not rows:
        return ExtractionResult(pages=[], page_count=0, extractor_used="csv")
    headers = rows[0]
    lines: List[str] = []
    for i, row in enumerate(rows[1:], start=1):
        pairs = [f"{h}: {v}" for h, v in zip(headers, row)]
        lines.append(f"Row {i} — " + "; ".join(pairs))

    # Group every 25 rows as a logical page
    pages: List[ExtractedPage] = []
    batch = 25
    for start in range(0, len(lines), batch):
        page_num = (start // batch) + 1
        pages.append(ExtractedPage(page_number=page_num, text="\n".join(lines[start : start + batch]), section_title="CSV Records"))
    return ExtractionResult(pages=pages, page_count=len(pages), extractor_used="csv")


def _extract_txt(file_path: Path) -> ExtractionResult:
    raw = file_path.read_text(encoding="utf-8", errors="replace").strip()
    if not raw:
        return ExtractionResult(pages=[], page_count=0, extractor_used="text")

    # Split by markdown top-level headings or every ~2500 chars into logical pages
    sections = raw.split("\n# ")
    pages: List[ExtractedPage] = []
    if len(sections) > 1:
        for idx, sec in enumerate(sections, start=1):
            text = sec if idx == 1 else "# " + sec
            first_line = text.splitlines()[0].lstrip("# ").strip()
            pages.append(ExtractedPage(page_number=idx, text=text.strip(), section_title=first_line[:80]))
    else:
        step = 2500
        for idx, start in enumerate(range(0, len(raw), step), start=1):
            pages.append(ExtractedPage(page_number=idx, text=raw[start : start + step].strip()))
    return ExtractionResult(pages=pages, page_count=len(pages), extractor_used="text")
