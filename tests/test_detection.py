from pathlib import Path

from src.ingestion.loader import load_path
from src.models import DocumentType
from src.pipeline import run_audit
from src.rules.rule_engine import parse_rules
from tests.helpers import make_doc

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


def audit_folder(name):
    return run_audit([load_path(p) for p in sorted((SAMPLES / name).iterdir())])


def test_main_scenario_finds_exactly_two_contradictions():
    result = audit_folder("scenario_principal")
    found = {f.field: f for f in result.contradictions}
    assert set(found) == {"budget", "delivery_date"}
    assert not result.missing
    assert found["budget"].reference_value == "50 000 €"
    assert "+15 000 €" in found["budget"].message
    assert "Financial_Report.pdf" in found["budget"].message
    assert "+5 jour" in found["delivery_date"].message


def test_every_value_has_evidence():
    result = audit_folder("scenario_principal")
    sources = [s for f in result.contradictions for v in f.values for s in v.sources]
    assert len(sources) == 6
    assert all(s.raw_value in s.evidence.passage and s.evidence.line > 0 for s in sources)


def test_document_types():
    types = {d.document: d.doc_type for d in audit_folder("scenario_etendu").documents}
    assert types["Contract.pdf"] == DocumentType.CONTRACT
    assert types["Financial_Report.pdf"] == DocumentType.FINANCIAL_REPORT
    assert types["Invoice.pdf"] == DocumentType.INVOICE
    assert types["Purchase_Order.docx"] == DocumentType.PURCHASE_ORDER


def test_extended_scenario_reports_missing_supplier():
    result = audit_folder("scenario_etendu")
    assert len(result.contradictions) == 2  # les écritures différentes sont équivalentes
    assert [(f.field, f.missing_in) for f in result.missing] == [
        ("supplier", ["Meeting_Minutes.txt"])]


RULES = "rules:\n  - {field: budget, check: consistency}\n"


def test_tolerance():
    docs = [make_doc("a.txt", "Budget : 1000 €"), make_doc("b.txt", "Budget : 1005 €")]
    assert run_audit(docs, parse_rules(RULES)).contradictions
    tolerant = parse_rules("rules:\n  - {field: budget, check: consistency, tolerance: 10}\n")
    assert not run_audit(docs, tolerant).contradictions


def test_no_reference_when_tie_without_priority():
    docs = [make_doc("a.txt", "Budget : 1000 €"), make_doc("b.txt", "Budget : 2000 €")]
    finding = run_audit(docs, parse_rules(RULES)).contradictions[0]
    assert finding.reference_value is None
    assert "sans référence" in finding.message


def test_amendment_takes_priority_over_contract():
    docs = [make_doc("contrat.txt", "CONTRAT", "Budget : 1000 €"),
            make_doc("avenant.txt", "AVENANT au contrat", "Budget : 2000 €")]
    assert run_audit(docs, parse_rules(RULES)).contradictions[0].reference_value == "2 000 €"


def test_different_currencies_are_not_equivalent():
    docs = [make_doc("a.txt", "Budget : 1000 €"), make_doc("b.txt", "Budget : 1000 USD")]
    assert run_audit(docs, parse_rules(RULES)).contradictions


def test_value_on_next_line():
    result = run_audit([make_doc("a.txt", "Budget :", "", "50 000 €")], parse_rules(RULES))
    assert result.documents[0].fields[0].normalized == "50000.00 EUR"


def test_projects_warning():
    docs = [make_doc("a.txt", "Projet : Alpha"), make_doc("b.txt", "Projet : Beta")]
    assert "projet" in run_audit(docs, parse_rules(RULES)).warnings[0].lower()
