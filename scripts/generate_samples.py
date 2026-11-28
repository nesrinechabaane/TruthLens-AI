"""Génère les documents de test fictifs (PDF, DOCX, TXT)."""
from pathlib import Path

from docx import Document as DocxDocument
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1] / "data" / "samples"
PROJECT = "Projet : Plateforme Atlas"
CLIENT = "Client : Société Exemple Industries"
SUPPLIER = "Fournisseur : Nova Digital Démo SARL"
REF = "Référence contrat : CTR-2027-001"

SCENARIO = {
    "Contract.pdf": ["CONTRAT DE PRESTATION DE SERVICES (document fictif)", REF, PROJECT, CLIENT,
                     SUPPLIER, "Budget : 50 000 €", "Date de livraison : 15 juin 2027",
                     "Les parties conviennent que toute modification fait l'objet d'un avenant.",
                     "Signature des deux parties."],
    "Financial_Report.pdf": ["RAPPORT FINANCIER (document fictif)", REF, PROJECT, CLIENT,
                             SUPPLIER, "Budget : 65 000 €", "Date de livraison : 15 juin 2027",
                             "Suivi des dépenses et budget prévisionnel du projet."],
    "Invoice.pdf": ["FACTURE FA-2027-042 (document fictif)", REF, PROJECT, CLIENT, SUPPLIER,
                    "Budget : 50 000 €", "Date de livraison : 20 juin 2027",
                    "TVA et échéance selon les conditions du contrat."],
}


def write_pdf(path: Path, lines: list[str]) -> None:
    pdf = canvas.Canvas(str(path), pagesize=A4, invariant=1)
    y = 790
    for index, line in enumerate(lines):
        pdf.setFont("Helvetica-Bold" if index == 0 else "Helvetica", 13 if index == 0 else 11)
        pdf.drawString(60, y, line)
        y -= 28
    pdf.save()


def write_docx(path: Path, title: str, rows: list[tuple[str, str]]) -> None:
    doc = DocxDocument()
    doc.add_heading(title, level=1)
    table = doc.add_table(rows=0, cols=2)
    table.style = "Table Grid"
    for label, value in rows:
        cells = table.add_row().cells
        cells[0].text, cells[1].text = label, value
    doc.save(path)


def main() -> None:
    main_dir, full_dir = ROOT / "scenario_principal", ROOT / "scenario_etendu"
    for folder in (main_dir, full_dir):
        folder.mkdir(parents=True, exist_ok=True)
    for name, lines in SCENARIO.items():
        write_pdf(main_dir / name, lines)
        write_pdf(full_dir / name, lines)
    write_docx(full_dir / "Purchase_Order.docx", "BON DE COMMANDE (document fictif)", [
        ("Référence contrat", "CTR-2027-001"), ("Projet", "Plateforme Atlas"),
        ("Client", "Société Exemple Industries"), ("Fournisseur", "NOVA Digital Demo S.A.R.L."),
        ("Budget (HT)", "50.000,00 EUR"), ("Date de livraison", "15/06/2027")])
    (full_dir / "Meeting_Minutes.txt").write_text("\n".join([
        "COMPTE RENDU DE RÉUNION (document fictif)", PROJECT, CLIENT,
        "Budget : 50 000 €", "Date de livraison : 2027-06-15",
        "Point abordé : préparation de la recette."]) + "\n", encoding="utf-8")
    print(f"Documents générés dans {ROOT}")


if __name__ == "__main__":
    main()
