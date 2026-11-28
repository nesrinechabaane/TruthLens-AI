"""Graphe de connaissances NetworkX : documents <-> valeurs extraites."""
from __future__ import annotations

import networkx as nx

from src.models import TYPE_LABELS, AuditResult, field_label
from src.extraction.entity_extractor import field_kind
from src.extraction.normalizers import format_value


def build_graph(result: AuditResult) -> nx.Graph:
    graph = nx.Graph()
    conflicts = {(f.field, v.normalized) for f in result.contradictions for v in f.values}
    for doc in result.documents:
        doc_id = f"doc::{doc.document}"
        graph.add_node(doc_id, kind="document", label=doc.document,
                       detail=TYPE_LABELS[doc.doc_type], conflict=False)
        for item in doc.fields:
            node = f"value::{item.name}::{item.normalized}"
            conflict = (item.name, item.normalized) in conflicts
            shown = format_value(field_kind(item.name), item.normalized, item.raw_value)
            if node not in graph:
                graph.add_node(node, kind="value", field=item.name, conflict=conflict,
                               label=f"{field_label(item.name)} : {shown}", detail=shown)
            graph.add_edge(doc_id, node, relation=item.name, conflict=conflict,
                           passage=item.evidence.passage)
    return graph


def related_documents(graph: nx.Graph, document: str) -> dict[str, list[str]]:
    """Autres documents partageant au moins une valeur avec `document`."""
    start = f"doc::{document}"
    if start not in graph:
        return {}
    related: dict[str, list[str]] = {}
    for value in graph.neighbors(start):
        for other in graph.neighbors(value):
            if other != start:
                related.setdefault(graph.nodes[other]["label"], []).append(
                    graph.nodes[value]["label"])
    return related


def conflict_subgraph(graph: nx.Graph) -> nx.Graph:
    values = [n for n, d in graph.nodes(data=True) if d["kind"] == "value" and d["conflict"]]
    nodes = set(values).union(*(graph.neighbors(v) for v in values))
    return graph.subgraph(nodes).copy()
