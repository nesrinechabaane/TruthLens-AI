"""Extraction du texte des DOCX (paragraphes et tableaux, dans l'ordre du document)."""
from __future__ import annotations

import io

from docx import Document as DocxDocument
from docx.table import Table

from src.models import Page


def read_docx(data: bytes) -> list[Page]:
    doc = DocxDocument(io.BytesIO(data))
    lines: list[str] = []
    for block in doc.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells: list[str] = []
                for cell in row.cells:
                    value = cell.text.strip()
                    if value and (not cells or cells[-1] != value):  # cellules fusionnées
                        cells.append(value)
                if len(cells) == 2:  # tableau « libellé | valeur »
                    lines.append(f"{cells[0].rstrip(' :')} : {cells[1]}")
                elif cells:
                    lines.append(" | ".join(cells))
        else:
            lines.append(block.text)
    # Le format DOCX ne fixe pas de pagination : tout est en page 1.
    return [Page(number=1, text="\n".join(lines))]
