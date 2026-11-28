"""Détection des contradictions et des informations manquantes."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from src.extraction.entity_extractor import field_kind
from src.extraction.normalizers import format_value
from src.models import (TYPE_LABELS, AuditResult, DocumentAnalysis, ExtractedField, Finding,
                        FindingKind, ValueGroup, field_label)
from src.rules.rule_engine import Check, Rule, RuleSet


def _distance(kind: str, a: str, b: str) -> float | None:
    """Écart numérique entre deux valeurs, ou None si elles ne sont pas mesurables."""
    if kind == "amount":
        (x, cx), (y, cy) = a.split(), b.split()
        return float(abs(Decimal(x) - Decimal(y))) if cx == cy else None
    if kind == "date":
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    return None


def _group(kind: str, fields: list[ExtractedField]) -> list[ValueGroup]:
    grouped: dict[str, list[ExtractedField]] = defaultdict(list)
    for item in fields:
        grouped[item.normalized].append(item)
    return [ValueGroup(normalized=key, sources=items,
                       display=format_value(kind, key, items[0].raw_value))
            for key, items in grouped.items()]


def _reference(groups: list[ValueGroup], types: dict, ruleset: RuleSet
               ) -> tuple[ValueGroup | None, str | None]:
    """Valeur de référence : document prioritaire, sinon majorité stricte, sinon aucune."""
    for doc_type in ruleset.reference_priority:
        matches = [g for g in groups if any(types[d] == doc_type for d in g.documents)]
        if len(matches) == 1:
            return matches[0], f"document prioritaire : {TYPE_LABELS[doc_type].lower()}"
        if matches:
            return None, None  # deux documents de même priorité se contredisent
    ranked = sorted(groups, key=lambda g: len(g.documents), reverse=True)
    if len(ranked[0].documents) > len(ranked[1].documents):
        return ranked[0], "valeur majoritaire"
    return None, None


def _message(kind: str, field: str, groups: list[ValueGroup],
             reference: ValueGroup | None, types: dict) -> str:
    label = field_label(field)
    if reference is None:
        listing = " ; ".join(f"{g.display} ({', '.join(g.documents)})" for g in groups)
        return f"{label} : valeurs incompatibles, sans référence évidente : {listing}."
    parts = []
    for group in groups:
        if group is reference:
            continue
        names = ", ".join(f"{TYPE_LABELS[types[d]]} ({d})" for d in group.documents)
        text = f"{names} indique {group.display} au lieu de {reference.display}"
        gap = _distance(kind, group.normalized, reference.normalized)
        if gap is not None:
            if kind == "amount":
                sign = "+" if Decimal(group.normalized.split()[0]) > Decimal(
                    reference.normalized.split()[0]) else "-"
                currency = group.normalized.split()[1]
                text += f" (écart : {sign}{format_value(kind, f'{gap:.2f} {currency}', '')})"
            else:
                sign = "+" if group.normalized > reference.normalized else "-"
                text += f" (écart : {sign}{int(gap)} jour(s))"
        parts.append(text)
    return f"{label} : " + " ; ".join(parts) + "."


def _consistency(rule: Rule, docs: list[DocumentAnalysis], ruleset: RuleSet) -> Finding | None:
    kind = field_kind(rule.field)
    fields = [f for d in docs for f in d.fields if f.name == rule.field]
    groups = _group(kind, fields)
    if len(groups) < 2:
        return None
    if rule.tolerance and kind in ("amount", "date"):
        gaps = [_distance(kind, a.normalized, b.normalized) for a in groups for b in groups]
        if all(g is not None and g <= rule.tolerance for g in gaps):
            return None
    types = {d.document: d.doc_type for d in docs}
    reference, reason = _reference(groups, types, ruleset)
    return Finding(
        kind=FindingKind.CONTRADICTION, field=rule.field, severity=rule.severity,
        values=groups, reference_value=reference.display if reference else None,
        reference_reason=reason,
        message=_message(kind, rule.field, groups, reference, types))


def _required(rule: Rule, docs: list[DocumentAnalysis]) -> Finding | None:
    missing = [d.document for d in docs if all(f.name != rule.field for f in d.fields)]
    if not docs or not missing or (rule.scope == "any" and len(missing) < len(docs)):
        return None
    return Finding(
        kind=FindingKind.MISSING, field=rule.field, severity=rule.severity, missing_in=missing,
        message=f"{field_label(rule.field)} : information absente ou non reconnue dans "
                f"{', '.join(missing)}.")


def detect(documents: list[DocumentAnalysis], ruleset: RuleSet) -> AuditResult:
    names = [d.document for d in documents]
    if len(names) != len(set(names)):
        raise ValueError("Deux documents portent le même nom : renommez-les.")
    findings: list[Finding] = []
    for rule in ruleset.rules:
        scoped = [d for d in documents
                  if not rule.document_types or d.doc_type in rule.document_types]
        finding = (_consistency(rule, scoped, ruleset) if rule.check == Check.CONSISTENCY
                   else _required(rule, scoped))
        if finding:
            findings.append(finding)
    order = {"haute": 0, "moyenne": 1, "faible": 2}
    findings.sort(key=lambda f: (f.kind != FindingKind.CONTRADICTION, order[f.severity.value]))

    warnings = [f"{d.document} : {w}" for d in documents for w in d.warnings]
    projects = {f.normalized for d in documents for f in d.fields if f.name == "project"}
    if len(projects) > 1:
        warnings.insert(0, "Plusieurs noms de projet détectés : vérifiez que les documents "
                           "concernent bien le même dossier avant d'interpréter les écarts.")
    return AuditResult(documents=documents, findings=findings, warnings=warnings,
                       checked_fields=list(dict.fromkeys(r.field for r in ruleset.rules)))
