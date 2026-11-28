"""TruthLens AI : dashboard Streamlit.  Lancer : streamlit run app.py"""
from __future__ import annotations

import hashlib
from pathlib import Path

import streamlit as st

from src.graph.knowledge_graph import build_graph, conflict_subgraph, related_documents
from src.graph.visualizer import to_html
from src.ingestion.loader import IngestionError, load_bytes, load_path
from src.llm.local_analyzer import DEFAULT_MODEL, LocalAnalyzer
from src.models import TYPE_LABELS, field_label
from src.pipeline import run_audit
from src.reports.report_generator import generate_report
from src.retrieval.retriever import build_retriever
from src.rules.rule_engine import DEFAULT_RULES_PATH, RuleError, parse_rules

SAMPLES = Path(__file__).parent / "data" / "samples"
MAX_FILES = 10

st.set_page_config(page_title="TruthLens AI", page_icon="🔍", layout="wide")
st.title("🔍 TruthLens AI")
st.caption("Audit local de documents : contradictions, preuves, graphe et analyste IA.")

# --- Barre latérale -------------------------------------------------------
with st.sidebar:
    st.header("1. Documents")
    source = st.radio("Source", ["Importer mes fichiers", "Démo : scénario principal",
                                 "Démo : scénario étendu"])
    uploads = []
    if source == "Importer mes fichiers":
        uploads = st.file_uploader("PDF, DOCX ou TXT (10 maximum)", type=["pdf", "docx", "txt"],
                                   accept_multiple_files=True) or []
    st.header("2. Règles")
    rules_text = st.text_area("Règles YAML (modifiables)",
                              DEFAULT_RULES_PATH.read_text(encoding="utf-8"), height=260)
    st.header("3. IA locale")
    model_name = st.text_input("Modèle Ollama", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    start = st.button("🚀 Start Audit", type="primary")

try:
    analyzer = LocalAnalyzer(model=model_name)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

with st.sidebar:
    if analyzer.has_model(model_name):
        st.success("Ollama prêt")
    else:
        st.warning("Ollama ou le modèle est indisponible : l'audit fonctionne, "
                   "les réponses seront produites sans IA.")


def collect_files() -> list[tuple[str, bytes | Path]]:
    if source == "Importer mes fichiers":
        return [(f.name, f.getvalue()) for f in uploads]
    folder = SAMPLES / ("scenario_principal" if "principal" in source else "scenario_etendu")
    return [(p.name, p) for p in sorted(folder.iterdir()) if p.is_file()]


files = collect_files()
# Les résultats sont effacés dès que les fichiers, les règles ou le modèle changent.
signature = hashlib.sha256()
signature.update(f"{source}|{rules_text}|{model_name}".encode())
for name, content in files:
    signature.update(name.encode())
    signature.update(content.read_bytes() if isinstance(content, Path) else content)
signature = signature.hexdigest()
if st.session_state.get("signature") != signature:
    for key in ("result", "documents", "retriever", "analysis", "advice", "answer"):
        st.session_state.pop(key, None)
    st.session_state["signature"] = signature

if start:
    if not files:
        st.error("Importez au moins un document.")
    elif len(files) > MAX_FILES:
        st.error(f"{MAX_FILES} documents maximum.")
    else:
        try:
            ruleset = parse_rules(rules_text)
            documents, errors = [], []
            with st.spinner("Analyse en cours..."):
                for name, content in files:
                    try:
                        documents.append(load_path(content) if isinstance(content, Path)
                                         else load_bytes(name, content))
                    except IngestionError as exc:
                        errors.append(str(exc))
                for message in errors:
                    st.error(message)
                if documents:
                    result = run_audit(documents, ruleset)
                    if errors:
                        result.warnings += [f"Document non analysé. {e}" for e in errors]
                    st.session_state.update(result=result, documents=documents)
        except (RuleError, ValueError) as exc:
            st.error(str(exc))

result = st.session_state.get("result")
if result is None:
    st.info("Choisissez des documents puis cliquez sur **Start Audit**.")
    st.stop()

columns = st.columns(3)
columns[0].metric("Documents", len(result.documents))
columns[1].metric("Contradictions", len(result.contradictions))
columns[2].metric("Informations manquantes", len(result.missing))
for warning in result.warnings:
    st.warning(warning)

tabs = st.tabs(["📋 Audit", "📄 Informations extraites", "🕸️ Graphe",
                "🤖 Analyste IA", "📥 Rapport"])

with tabs[0]:
    if not result.findings:
        st.success("Aucun écart détecté selon les règles actives.")
    else:
        st.subheader("Tableau des constats")
        st.dataframe([{
            "Champ": field_label(f.field),
            "Type": "Contradiction" if f.values else "Information manquante",
            "Sévérité": f.severity.value,
            "Valeurs": " vs ".join(v.display for v in f.values) or "—",
            "Référence": f.reference_value or "—",
        } for f in result.findings], hide_index=True)
    for finding in result.findings:
        icon = {"haute": "🔴", "moyenne": "🟠", "faible": "🟡"}[finding.severity.value]
        with st.expander(f"{icon} {field_label(finding.field)}", expanded=True):
            st.text(finding.message)
            if finding.reference_reason:
                st.caption(f"Référence choisie : {finding.reference_reason}")
            for value in finding.values:
                for item in value.sources:
                    e = item.evidence
                    st.caption(f"{value.display} | {e.document} | page {e.page}, ligne {e.line}")
                    st.code(e.passage, language=None)

with tabs[1]:
    for doc in result.documents:
        st.subheader(doc.document)
        st.caption(f"Type identifié : {TYPE_LABELS[doc.doc_type]}")
        if doc.fields:
            st.dataframe([{"Champ": field_label(f.name), "Valeur lue": f.raw_value,
                           "Valeur normalisée": f.normalized, "Page": f.evidence.page}
                          for f in doc.fields], hide_index=True)
        else:
            st.info("Aucun champ structuré reconnu.")
        st.text(f"Montants repérés : {', '.join(doc.amounts) or '—'}")
        st.text(f"Dates repérées : {', '.join(doc.dates) or '—'}")

with tabs[2]:
    graph = build_graph(result)
    only_conflicts = st.checkbox("Afficher uniquement les contradictions")
    shown = conflict_subgraph(graph) if only_conflicts else graph
    if shown.number_of_nodes():
        html = to_html(shown)
        if hasattr(st, "iframe"):
            st.iframe(html, height=640)
        else:  # anciennes versions de Streamlit
            import streamlit.components.v1 as components
            components.html(html, height=640)
    else:
        st.info("Rien à afficher.")
    st.subheader("Relations d'un document")
    selected = st.selectbox("Document", [d.document for d in result.documents])
    relations = related_documents(graph, selected)
    if not relations:
        st.text("Aucune valeur partagée avec un autre document.")
    for other, shared in relations.items():
        st.text(f"{other} : {', '.join(sorted(shared))}")


def show_answer(answer) -> None:
    st.caption(f"Source : {answer.source}")
    st.text(answer.text)  # texte brut : aucun lien ni image externe n'est chargé
    if answer.note:
        st.caption(answer.note)


with tabs[3]:
    st.caption("Les réponses du LLM peuvent contenir des erreurs : "
               "vérifiez-les avec les preuves de l'onglet Audit.")
    left, right = st.columns(2)
    if left.button("Expliquer les contradictions"):
        with st.spinner("Le modèle local réfléchit..."):
            st.session_state["analysis"] = analyzer.explain(result)
    if right.button("Générer des recommandations"):
        with st.spinner("Le modèle local réfléchit..."):
            st.session_state["advice"] = analyzer.recommend(result)
    for key in ("analysis", "advice"):
        if key in st.session_state:
            show_answer(st.session_state[key])
    with st.form("question_form"):
        question = st.text_input("Posez une question sur les documents",
                                 placeholder="Quel est le budget prévu dans le contrat ?")
        asked = st.form_submit_button("Demander")
    if asked and question.strip():
        with st.spinner("Recherche et réponse..."):
            if "retriever" not in st.session_state:
                st.session_state["retriever"] = build_retriever(
                    st.session_state["documents"], analyzer)
            st.session_state["answer"] = analyzer.ask(
                question, result, st.session_state["retriever"])
    if "answer" in st.session_state:
        st.caption(f"Recherche : {st.session_state['retriever'].name}")
        show_answer(st.session_state["answer"])

with tabs[4]:
    st.write("Le rapport contient les documents, les constats, les preuves et les "
             "recommandations. L'explication IA est incluse si vous l'avez générée.")
    st.download_button("📥 Télécharger le rapport PDF",
                       data=generate_report(result, st.session_state.get("analysis")),
                       file_name="rapport_audit_truthlens.pdf", mime="application/pdf")
