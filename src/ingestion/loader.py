"""Point d'entrée de l'ingestion : choisit le lecteur selon l'extension."""
from __future__ import annotations

from pathlib import Path

from src.ingestion.docx_reader import read_docx
from src.ingestion.pdf_reader import read_pdf
from src.models import Document, Page

SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt")
MAX_FILE_SIZE = 20 * 1024 * 1024


class IngestionError(ValueError):
    pass


def _read_txt(data: bytes) -> list[Page]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252", errors="replace")
    return [Page(number=1, text=text)]


def load_bytes(name: str, data: bytes) -> Document:
    extension = Path(name).suffix.lower()
    readers = {".pdf": read_pdf, ".docx": read_docx, ".txt": _read_txt}
    if extension not in readers:
        raise IngestionError(f"{name} : format non pris en charge ({extension or 'aucun'}).")
    if len(data) > MAX_FILE_SIZE:
        raise IngestionError(f"{name} : fichier trop volumineux (maximum 20 Mo).")
    try:
        pages = readers[extension](data)
    except Exception as exc:  # fichier corrompu, chiffré, etc.
        raise IngestionError(f"{name} : lecture impossible ({exc}).") from exc
    if not any(p.text.strip() for p in pages):
        raise IngestionError(f"{name} : aucun texte extrait (PDF scanné ? l'OCR n'est pas géré).")
    return Document(name=name, pages=pages)


def load_path(path: str | Path) -> Document:
    path = Path(path)
    return load_bytes(path.name, path.read_bytes())
