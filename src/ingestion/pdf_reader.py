"""Extraction du texte des PDF : PyMuPDF, avec repli sur pypdf."""
from __future__ import annotations

import io

from src.models import Page


def read_pdf(data: bytes) -> list[Page]:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return _read_with_pypdf(data)
    with fitz.open(stream=data, filetype="pdf") as pdf:
        return [Page(number=i, text=page.get_text("text", sort=True))
                for i, page in enumerate(pdf, start=1)]


def _read_with_pypdf(data: bytes) -> list[Page]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return [Page(number=i, text=page.extract_text() or "")
            for i, page in enumerate(reader.pages, start=1)]
