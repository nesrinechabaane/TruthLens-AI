# 🔍 TruthLens AI

**Local Document Contradiction & Audit Engine** : un moteur d'audit qui compare plusieurs
documents d'entreprise, détecte leurs contradictions, **montre les preuves** et les explique
avec un LLM local.

![Graphe de connaissances](docs/knowledge_graph.png)

## Le problème

Un même projet apparaît dans un contrat, un rapport financier et une facture. Ces documents
disent-ils la même chose ?

| Document               | Budget       | Date de livraison |
| ---------------------- | ------------ | ----------------- |
| `Contract.pdf`         | 50 000 €     | 15 juin 2027      |
| `Financial_Report.pdf` | **65 000 €** | 15 juin 2027      |
| `Invoice.pdf`          | 50 000 €     | **20 juin 2027**  |

TruthLens AI détecte **2 contradictions** : un écart de budget de +15 000 € dans le rapport
financier et un écart de livraison de +5 jours dans la facture.

> Tous les documents d'exemple sont fictifs.

## Fonctionnalités

| Module                   | Contenu                                                                                                                         |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------- |
| Traitement des documents | PDF, DOCX, TXT ; identification du type ; extraction du budget, des dates, des noms et des références, et repérage des montants |
| Détection                | Contradictions et informations manquantes, avec document, page, ligne et passage                                                |
| Règles                   | YAML personnalisable, validé par Pydantic (sévérité, tolérance, portée)                                                         |
| Graphe                   | Graphe NetworkX documents ↔ valeurs, visualisation interactive                                                                  |
| Analyste IA local        | Explications, questions-réponses et recommandations via Ollama                                                                  |
| Dashboard                | Streamlit : import, résultats, graphe, chat, rapport PDF                                                                        |

## Architecture

```mermaid
flowchart LR
    A[PDF / DOCX / TXT] --> B[Ingestion]
    B --> C[Classification et extraction<br/>Pydantic]
    R[audit_rules.yaml] --> D[Détection déterministe]
    C --> D
    D --> G[Graphe NetworkX]
    D --> L[Analyste Ollama]
    B --> S[Recherche ChromaDB ou BM25]
    S --> L
    D --> P[Rapport PDF]
    L --> P
```

## Choix de conception

1. **Le LLM ne décide pas des contradictions.** La détection est écrite en Python : à entrées
   et règles identiques, les constats sont identiques et testables. Le LLM reçoit les constats
   et les preuves pour les expliquer. Ses réponses restent à vérifier.
2. **Chaque valeur est traçable** jusqu'à un document, une page, une ligne et un passage.
3. **Normalisation avant comparaison** : `50 000 €` = `50.000,00 EUR` ; `15 juin 2027` =
   `15/06/2027` ; `S.A.R.L.` = `SARL`. Des devises différentes ne sont jamais confondues.
4. **Référence explicite** : document prioritaire (avenant, puis contrat, puis bon de commande),
   sinon valeur majoritaire, sinon aucune. La priorité est configurable et ne prouve pas
   qu'une valeur est juste.
5. **Dégradation contrôlée** : sans Ollama, l'audit, le graphe et le rapport fonctionnent.
   L'interface indique que les réponses sont produites sans IA.
6. **GraphRAG simple** : la version actuelle combine un graphe pour explorer les relations et
   une recherche contextuelle qui alimente le LLM avec les constats. La recherche ne parcourt
   pas encore le graphe : ce n'est pas un GraphRAG complet.

## Confidentialité

- L'application n'envoie les documents à aucune API cloud.
- Seule une adresse Ollama locale est acceptée. Choisissez un modèle téléchargé sur votre
  machine (les modèles « cloud » d'Ollama sont exécutés à distance).
- Les index ChromaDB sont en mémoire ; les embeddings sont calculés par Ollama.
- Les télémétries de Streamlit et de ChromaDB sont désactivées dans la configuration du projet.
- Internet reste nécessaire pour installer les dépendances et télécharger les modèles.

## Installation

Prérequis : Python 3.10 à 3.12 recommandé, et [Ollama](https://ollama.com/download)
(facultatif, pour l'IA).

Activer l'environnement :

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

### IA locale (facultatif)

```bash
ollama pull llama3.2:3b        # génération
ollama pull nomic-embed-text   # recherche sémantique avec ChromaDB
```

Sans `nomic-embed-text`, la recherche utilise BM25 (lexicale).

| Variable d'environnement | Valeur par défaut        |
| ------------------------ | ------------------------ |
| `OLLAMA_URL`             | `http://localhost:11434` |
| `OLLAMA_MODEL`           | `llama3.2:3b`            |
| `OLLAMA_EMBED_MODEL`     | `nomic-embed-text`       |

## Utilisation

### Dashboard

```bash
streamlit run app.py
```

Ouvrir <http://localhost:8501>, choisir **Démo : scénario principal**, puis **Start Audit**.

### Ligne de commande

```bash
python cli.py data/samples/scenario_principal
python cli.py data/samples/scenario_etendu --report reports/audit.pdf
python cli.py data/samples/scenario_principal --llm
```

Le **scénario étendu** contient 5 documents (PDF, DOCX, TXT) avec des écritures différentes :
il doit produire 2 contradictions et 1 information manquante.

## Règles d'audit

```yaml
reference_priority: [avenant, contrat, bon_de_commande]
rules:
  - field: budget
    check: consistency
    severity: haute
    tolerance: 0
  - field: supplier
    check: required
    scope: all
```

| Clé              | Valeurs                                                                          |
| ---------------- | -------------------------------------------------------------------------------- |
| `field`          | `budget`, `delivery_date`, `supplier`, `client`, `project`, `reference`          |
| `check`          | `consistency`, `required`                                                        |
| `severity`       | `haute`, `moyenne`, `faible`                                                     |
| `tolerance`      | écart accepté : montant ou nombre de jours                                       |
| `scope`          | `any` (au moins un document) ou `all` (chaque document)                          |
| `document_types` | `contrat`, `rapport_financier`, `facture`, `bon_de_commande`, `avenant`, `autre` |

## Format des documents

L'extraction reconnaît des lignes `Libellé : valeur` (ou des tableaux DOCX à deux colonnes),
avec des libellés français ou anglais. Les synonymes se déclarent dans `FIELD_SPECS`
(`src/extraction/entity_extractor.py`).

## Tests

```bash
pip install -r requirements-dev.txt
pytest -v
```

Les tests couvrent la normalisation, le scénario de référence, les règles, l'ingestion, le
graphe, la recherche BM25, le repli et le format d'appel de l'analyste (Ollama simulé), et le
rapport PDF. Ils ne mesurent pas la qualité des réponses d'un vrai modèle et ne testent pas
l'interface Streamlit. Un workflow GitHub Actions les exécute à chaque push.

## Structure

```
TruthLens-AI/
├── app.py                  # Dashboard Streamlit
├── cli.py                  # Audit en ligne de commande
├── src/
│   ├── models.py           # Modèles Pydantic
│   ├── pipeline.py         # Orchestration
│   ├── ingestion/          # PDF, DOCX, TXT
│   ├── extraction/         # Classification, extraction, normalisation
│   ├── detection/          # Contradictions
│   ├── rules/              # Moteur YAML
│   ├── graph/              # NetworkX et visualisation
│   ├── retrieval/          # ChromaDB / BM25
│   ├── llm/                # Analyste Ollama
│   └── reports/            # Rapport PDF
├── config/audit_rules.yaml
├── data/samples/           # Documents fictifs
├── scripts/generate_samples.py
├── docs/
└── tests/
```

## Limites connues

- Pas d'OCR : les PDF scannés sont refusés.
- L'extraction ne comprend pas le texte libre (« le budget s'élèvera à... »).
- Un fichier est supposé concerner un seul projet ; un avertissement apparaît si plusieurs noms
  de projet sont détectés, mais les projets ne sont pas séparés.
- Un montant facturé (acompte, total TTC) n'est pas assimilé au budget.
- Les dates numériques sont lues au format jour/mois/année.
- La pagination des DOCX n'est pas disponible (page 1).
- La classification repose sur des mots-clés.
- Résultat sur les documents d'exemple uniquement : aucune précision n'est mesurée sur des
  documents réels.

## Pistes d'évolution

- OCR pour les documents scannés.
- Extraction assistée par LLM, avec vérification du passage cité.
- Recherche guidée par le graphe (GraphRAG).
- Jeu d'évaluation annoté : précision et rappel.

## Avertissement

Outil d'aide à la relecture. Il ne remplace pas un audit juridique ou financier.
