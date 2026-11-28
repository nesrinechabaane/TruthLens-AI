"""Extraction d'informations structurées à partir de lignes « libellé : valeur ».

Choix de conception : l'extraction est déterministe pour que chaque valeur soit
reliée à un passage exact. Le LLM n'intervient qu'après, pour expliquer.
"""
from __future__ import annotations

import re

from src.extraction.classifier import classify
from src.extraction.normalizers import (AMOUNT_RE, DATE_RE, normalize_amount, normalize_date,
                                        normalize_name, normalize_reference, strip_accents)
from src.models import Document, DocumentAnalysis, Evidence, ExtractedField

# Libellés reconnus (en minuscules, sans accents).
FIELD_SPECS: dict[str, tuple[str, list[str]]] = {
    "budget": ("amount", [
        "budget", "budget total", "budget du projet", "budget approuve", "montant du contrat",
        "montant total du contrat", "montant du marche", "total budget", "project budget",
        "contract amount"]),
    "delivery_date": ("date", [
        "date de livraison", "date de livraison prevue", "date prevue de livraison",
        "livraison prevue", "livraison prevue le", "delivery date", "expected delivery date"]),
    "supplier": ("name", ["fournisseur", "prestataire", "vendeur", "supplier", "vendor"]),
    "client": ("name", ["client", "acheteur", "maitre d'ouvrage", "customer"]),
    "project": ("name", ["projet", "nom du projet", "intitule du projet", "project",
                         "project name"]),
    "reference": ("reference", ["reference contrat", "reference du contrat", "contrat n°",
                                "n° de contrat", "contract reference"]),
}
ALIASES = {alias: (name, kind) for name, (kind, aliases) in FIELD_SPECS.items()
           for alias in aliases}
_NORMALIZERS = {"amount": normalize_amount, "date": normalize_date,
                "name": normalize_name, "reference": normalize_reference}
LINE_RE = re.compile(r"^\s*(?:[-•*]\s*)?(?P<label>[^:|]{2,60}?)\s*(?::|\|)\s*(?P<value>.*)$")


def field_kind(name: str) -> str:
    return FIELD_SPECS[name][0] if name in FIELD_SPECS else "name"


def _clean_label(label: str) -> str:
    label = strip_accents(label.lower()).replace("’", "'")
    label = re.sub(r"\(.*?\)", " ", label)            # « Budget (HT) »
    label = re.sub(r"\b(ht|ttc)\b", " ", label)
    return " ".join(label.split())


def extract(document: Document) -> DocumentAnalysis:
    document.doc_type = classify(document)
    result = DocumentAnalysis(document=document.name, doc_type=document.doc_type)
    for page in document.pages:
        lines = page.text.splitlines()
        for index, line in enumerate(lines):
            result.amounts += [m.group(0).strip() for m in AMOUNT_RE.finditer(line)]
            result.dates += [m.group(0) for m in DATE_RE.finditer(line)]
            match = LINE_RE.match(line)
            if not match:
                continue
            spec = ALIASES.get(_clean_label(match["label"]))
            if not spec:
                continue
            name, kind = spec
            value, passage = match["value"].strip(), line.strip()
            if not value:  # valeur placée sur la ligne suivante
                following = next((x.strip() for x in lines[index + 1:] if x.strip()), "")
                if following and not LINE_RE.match(following):
                    value, passage = following, f"{passage} {following}"
            if not value:
                result.warnings.append(f"Champ « {name} » sans valeur (page {page.number}).")
                continue
            normalized = _NORMALIZERS[kind](value)
            if not normalized:
                result.warnings.append(f"Valeur illisible pour « {name} » : {value!r}.")
                continue
            result.fields.append(ExtractedField(
                name=name, raw_value=value.rstrip(" .;"), normalized=normalized,
                evidence=Evidence(document=document.name, page=page.number,
                                  line=index + 1, passage=passage)))
    result.amounts = list(dict.fromkeys(result.amounts))
    result.dates = list(dict.fromkeys(result.dates))
    return result
