"""Audit en ligne de commande.  Exemple : python cli.py data/samples/scenario_principal"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.ingestion.loader import SUPPORTED_EXTENSIONS, IngestionError, load_path
from src.llm.local_analyzer import LocalAnalyzer
from src.models import TYPE_LABELS
from src.pipeline import run_audit
from src.reports.report_generator import generate_report
from src.rules.rule_engine import DEFAULT_RULES_PATH, load_rules


def main() -> int:
    parser = argparse.ArgumentParser(description="TruthLens AI : audit de documents")
    parser.add_argument("paths", nargs="+", type=Path, help="fichiers ou dossiers")
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES_PATH)
    parser.add_argument("--report", type=Path, help="chemin du rapport PDF à générer")
    parser.add_argument("--llm", action="store_true", help="ajouter l'explication par Ollama")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):  # consoles Windows
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    files: list[Path] = []
    for path in args.paths:
        files += (sorted(f for f in path.iterdir() if f.suffix.lower() in SUPPORTED_EXTENSIONS)
                  if path.is_dir() else [path])
    try:
        result = run_audit([load_path(f) for f in files], load_rules(args.rules))
    except (OSError, IngestionError, ValueError) as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    for doc in result.documents:
        print(f"  {doc.document:<36} {TYPE_LABELS[doc.doc_type]}")
    print(f"\n{len(result.contradictions)} contradiction(s), "
          f"{len(result.missing)} information(s) manquante(s)\n")
    for finding in result.findings:
        print(f"[{finding.severity.value.upper()}] {finding.message}")
        for value in finding.values:
            for s in value.sources:
                print(f"    {s.evidence.document} p.{s.evidence.page} : {s.evidence.passage}")
    for warning in result.warnings:
        print(f"Avertissement : {warning}")
    analysis = LocalAnalyzer().explain(result) if args.llm else None
    if analysis:
        print(f"\n--- Analyse ({analysis.source}) ---\n{analysis.text}")
        if analysis.note:
            print(analysis.note)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_bytes(generate_report(result, analysis))
        print(f"\nRapport écrit : {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
