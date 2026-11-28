"""Orchestration : documents -> extraction -> règles -> résultat d'audit."""
from __future__ import annotations

from src.detection.contradiction_detector import detect
from src.extraction.entity_extractor import extract
from src.models import AuditResult, Document
from src.rules.rule_engine import RuleSet, load_rules


def run_audit(documents: list[Document], ruleset: RuleSet | None = None) -> AuditResult:
    if not documents:
        raise ValueError("Aucun document à analyser.")
    return detect([extract(d) for d in documents], ruleset or load_rules())
