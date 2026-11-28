from pathlib import Path

import pytest

from src.graph.knowledge_graph import build_graph, conflict_subgraph, related_documents
from src.graph.visualizer import to_html
from src.ingestion.loader import IngestionError, load_bytes, load_path
from src.llm.local_analyzer import LocalAnalyzer
from src.pipeline import run_audit
from src.reports.report_generator import generate_report
from src.retrieval.retriever import LexicalRetriever, chunk_documents
from src.rules.rule_engine import RuleError, load_rules, parse_rules
from tests.helpers import make_doc

SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"


@pytest.fixture
def documents():
    return [load_path(p) for p in sorted((SAMPLES / "scenario_principal").iterdir())]


def test_default_rules_are_valid():
    assert load_rules().rules


@pytest.mark.parametrize("content", [
    "rules: []", "rules: [", "rules:\n  - {field: inconnu, check: consistency}",
    "rules:\n  - {field: budget, check: autre}",
    "rules:\n  - {field: budget, check: consistency, tolerence: 3}"])
def test_invalid_rules(content):
    with pytest.raises(RuleError):
        parse_rules(content)


@pytest.mark.parametrize("name,data", [("a.exe", b"x"), ("a.pdf", b"pas un pdf"),
                                       ("a.txt", b"   ")])
def test_ingestion_errors(name, data):
    with pytest.raises(IngestionError):
        load_bytes(name, data)


def test_duplicate_names_rejected():
    with pytest.raises(ValueError):
        run_audit([make_doc("a.txt", "x"), make_doc("a.txt", "y")])


def test_graph(documents):
    graph = build_graph(run_audit(documents))
    conflicts = conflict_subgraph(graph)
    assert sum(d["kind"] == "document" for _, d in conflicts.nodes(data=True)) == 3
    assert "Invoice.pdf" in related_documents(graph, "Contract.pdf")
    assert "Contract.pdf" in to_html(graph)


def test_graph_html_escapes_script():
    result = run_audit([make_doc("a.txt", "Fournisseur : </script><script>alert(1)")])
    assert "</script><script>alert" not in to_html(build_graph(result))


def test_retriever(documents):
    top = LexicalRetriever(chunk_documents(documents)).search("budget du rapport financier")
    assert top[0].document == "Financial_Report.pdf"


def test_remote_llm_is_refused():
    with pytest.raises(ValueError):
        LocalAnalyzer(base_url="https://api.example.com")


def test_fallback_when_ollama_is_down(documents):
    answer = LocalAnalyzer(base_url="http://127.0.0.1:1").explain(run_audit(documents))
    assert answer.source == "règles" and "2 contradiction" in answer.text


def test_ollama_response_and_prompt(documents, monkeypatch):
    analyzer, sent = LocalAnalyzer(), {}

    def fake_post(path, payload):
        sent.update(payload)
        return {"message": {"content": "Réponse [Contract.pdf]"}}

    monkeypatch.setattr(analyzer, "_post", fake_post)
    answer = analyzer.ask("Quel budget ?", run_audit(documents),
                          LexicalRetriever(chunk_documents(documents)))
    assert answer.source.startswith("ollama:")
    assert "65 000 €" in sent["messages"][1]["content"]


def test_pdf_report(documents):
    from pypdf import PdfReader
    import io

    pdf = generate_report(run_audit(documents))
    text = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    assert pdf.startswith(b"%PDF") and "Financial_Report.pdf" in text
