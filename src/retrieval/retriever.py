"""Recherche contextuelle : ChromaDB + embeddings Ollama, avec repli lexical BM25."""
from __future__ import annotations

import math
import re
import uuid
from collections import Counter

from pydantic import BaseModel

from src.extraction.normalizers import strip_accents
from src.models import Document

STOPWORDS = set("a au aux ce ces dans de des du elle en est et il la le les leur ou par pour "
                "que quel quelle quels quelles qui sont sur un une the of is what".split())


class Chunk(BaseModel):
    document: str
    page: int
    text: str


def chunk_documents(documents: list[Document], size: int = 6, overlap: int = 2) -> list[Chunk]:
    chunks = []
    for doc in documents:
        for page in doc.pages:
            lines = [x.strip() for x in page.text.splitlines() if x.strip()]
            for start in range(0, len(lines), size - overlap):
                chunks.append(Chunk(document=doc.name, page=page.number,
                                    text="\n".join(lines[start:start + size])[:1500]))
                if start + size >= len(lines):
                    break
    return chunks


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", strip_accents(text.lower()))
    return [w.rstrip("s") or w for w in words if w not in STOPWORDS]


class LexicalRetriever:
    """BM25 : aucune dépendance et aucun modèle."""
    name = "BM25 (lexical)"

    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.docs = [Counter(_tokens(f"{c.document} {c.text}")) for c in chunks]
        self.avg = sum(sum(d.values()) for d in self.docs) / max(len(self.docs), 1)
        self.df = Counter(t for d in self.docs for t in d)

    def search(self, query: str, k: int = 6) -> list[Chunk]:
        scores = []
        for index, doc in enumerate(self.docs):
            length, score = sum(doc.values()), 0.0
            for term in set(_tokens(query)):
                if term in doc:
                    idf = math.log(1 + (len(self.docs) - self.df[term] + .5) / (self.df[term] + .5))
                    score += idf * doc[term] * 2.5 / (
                        doc[term] + 1.5 * (.25 + .75 * length / self.avg))
            scores.append((score, index))
        return [self.chunks[i] for s, i in sorted(scores, key=lambda x: -x[0])[:k] if s > 0]


class ChromaRetriever:
    """Recherche sémantique en mémoire. Les embeddings sont calculés par Ollama."""
    name = "ChromaDB (sémantique)"

    def __init__(self, chunks: list[Chunk], analyzer):
        import chromadb
        from chromadb.config import Settings

        client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
        self.chunks, self.analyzer = chunks, analyzer
        self.collection = client.create_collection(
            f"truthlens-{uuid.uuid4().hex}", embedding_function=None)
        self.collection.add(ids=[str(i) for i in range(len(chunks))],
                            documents=[c.text for c in chunks],
                            embeddings=analyzer.embed([f"{c.document}\n{c.text}" for c in chunks]))

    def search(self, query: str, k: int = 6) -> list[Chunk]:
        found = self.collection.query(query_embeddings=self.analyzer.embed([query]),
                                      n_results=min(k, len(self.chunks)))
        return [self.chunks[int(i)] for i in found["ids"][0]]


def build_retriever(documents: list[Document], analyzer=None):
    chunks = chunk_documents(documents)
    if analyzer is not None and chunks and analyzer.has_model(analyzer.embed_model):
        try:
            return ChromaRetriever(chunks, analyzer)
        except Exception:  # ChromaDB absent ou erreur d'embedding
            pass
    return LexicalRetriever(chunks)
