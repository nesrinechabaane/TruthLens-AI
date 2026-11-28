"""Identification du type de document par score de mots-clés (explicable, sans modèle)."""
from __future__ import annotations

import re

from src.extraction.normalizers import strip_accents
from src.models import Document, DocumentType

KEYWORDS: dict[DocumentType, list[str]] = {
    DocumentType.AMENDMENT: ["avenant", "amendment"],
    DocumentType.CONTRACT: ["contrat", "contract", "les parties", "signature", "clause"],
    DocumentType.FINANCIAL_REPORT: ["rapport financier", "financial report", "tresorerie",
                                    "depenses", "previsionnel"],
    DocumentType.INVOICE: ["facture", "invoice", "net a payer", "tva", "echeance"],
    DocumentType.PURCHASE_ORDER: ["bon de commande", "purchase order"],
}


def classify(document: Document) -> DocumentType:
    body = strip_accents(document.text.lower())
    lines = [line for line in body.splitlines() if line.strip()]
    title = lines[0] if lines else ""
    filename = strip_accents(document.name.lower()).replace("_", " ").replace("-", " ")
    scores: dict[DocumentType, int] = {}
    for doc_type, words in KEYWORDS.items():
        score = 0
        for word in words:
            pattern = rf"\b{re.escape(word)}\b"
            score += min(len(re.findall(pattern, body)), 3)
            score += 8 if re.search(pattern, title) else 0  # le titre pèse le plus
            score += 4 if re.search(pattern, filename) else 0
        scores[doc_type] = score
    best = max(scores, key=scores.get)
    return best if scores[best] >= 3 else DocumentType.OTHER
