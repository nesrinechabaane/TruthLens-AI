"""Modèles de données partagés (Pydantic)."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class DocumentType(str, Enum):
    CONTRACT = "contrat"
    FINANCIAL_REPORT = "rapport_financier"
    INVOICE = "facture"
    PURCHASE_ORDER = "bon_de_commande"
    AMENDMENT = "avenant"
    OTHER = "autre"


TYPE_LABELS = {
    DocumentType.CONTRACT: "Contrat",
    DocumentType.FINANCIAL_REPORT: "Rapport financier",
    DocumentType.INVOICE: "Facture",
    DocumentType.PURCHASE_ORDER: "Bon de commande",
    DocumentType.AMENDMENT: "Avenant",
    DocumentType.OTHER: "Autre",
}

FIELD_LABELS = {
    "budget": "Budget",
    "delivery_date": "Date de livraison",
    "supplier": "Fournisseur",
    "client": "Client",
    "project": "Projet",
    "reference": "Référence du contrat",
}


def field_label(name: str) -> str:
    return FIELD_LABELS.get(name, name)


class Page(BaseModel):
    number: int
    text: str


class Document(BaseModel):
    name: str
    pages: list[Page]
    doc_type: DocumentType = DocumentType.OTHER

    @property
    def text(self) -> str:
        return "\n".join(p.text for p in self.pages)


class Evidence(BaseModel):
    """Preuve : où la valeur a été lue."""
    document: str
    page: int
    line: int
    passage: str


class ExtractedField(BaseModel):
    name: str
    raw_value: str
    normalized: str = Field(description="Forme canonique utilisée pour la comparaison")
    evidence: Evidence


class DocumentAnalysis(BaseModel):
    document: str
    doc_type: DocumentType
    fields: list[ExtractedField] = Field(default_factory=list)
    amounts: list[str] = Field(default_factory=list)
    dates: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class Severity(str, Enum):
    HIGH = "haute"
    MEDIUM = "moyenne"
    LOW = "faible"


class FindingKind(str, Enum):
    CONTRADICTION = "contradiction"
    MISSING = "information_manquante"


class ValueGroup(BaseModel):
    """Une valeur distincte et les passages qui la soutiennent."""
    normalized: str
    display: str
    sources: list[ExtractedField]

    @property
    def documents(self) -> list[str]:
        return sorted({s.evidence.document for s in self.sources})


class Finding(BaseModel):
    kind: FindingKind
    field: str
    severity: Severity
    message: str
    values: list[ValueGroup] = Field(default_factory=list)
    reference_value: str | None = None
    reference_reason: str | None = None
    missing_in: list[str] = Field(default_factory=list)


class AuditResult(BaseModel):
    documents: list[DocumentAnalysis]
    findings: list[Finding]
    checked_fields: list[str]
    warnings: list[str] = Field(default_factory=list)

    @property
    def contradictions(self) -> list[Finding]:
        return [f for f in self.findings if f.kind == FindingKind.CONTRADICTION]

    @property
    def missing(self) -> list[Finding]:
        return [f for f in self.findings if f.kind == FindingKind.MISSING]
