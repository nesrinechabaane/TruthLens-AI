"""Moteur de règles : charge et valide la configuration YAML."""
from __future__ import annotations

from enum import Enum
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from src.extraction.entity_extractor import FIELD_SPECS
from src.models import DocumentType, Severity

DEFAULT_RULES_PATH = Path(__file__).resolve().parents[2] / "config" / "audit_rules.yaml"


class RuleError(ValueError):
    pass


class Check(str, Enum):
    CONSISTENCY = "consistency"
    REQUIRED = "required"


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid")  # une faute de frappe doit être signalée

    field: str
    check: Check
    severity: Severity = Severity.MEDIUM
    tolerance: float = Field(0, ge=0, description="Écart toléré (montant, ou jours)")
    scope: str = Field("any", pattern="^(any|all)$")
    document_types: list[DocumentType] = Field(default_factory=list)


class RuleSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_priority: list[DocumentType] = Field(default_factory=lambda: [
        DocumentType.AMENDMENT, DocumentType.CONTRACT, DocumentType.PURCHASE_ORDER])
    rules: list[Rule] = Field(min_length=1)


def parse_rules(content: str) -> RuleSet:
    try:
        ruleset = RuleSet.model_validate(yaml.safe_load(content) or {})
    except (yaml.YAMLError, ValidationError) as exc:
        raise RuleError(f"Règles YAML invalides : {exc}") from exc
    unknown = sorted({r.field for r in ruleset.rules} - set(FIELD_SPECS))
    if unknown:
        raise RuleError(f"Champs inconnus : {', '.join(unknown)}. "
                        f"Champs disponibles : {', '.join(FIELD_SPECS)}.")
    return ruleset


def load_rules(path: str | Path = DEFAULT_RULES_PATH) -> RuleSet:
    return parse_rules(Path(path).read_text(encoding="utf-8"))
