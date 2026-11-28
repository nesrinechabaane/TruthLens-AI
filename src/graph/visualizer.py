"""Rendu HTML interactif du graphe (SVG + JavaScript, sans CDN : fonctionne hors ligne)."""
from __future__ import annotations

import json
import math

import networkx as nx

_TEMPLATE = """<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;font-family:system-ui,sans-serif;background:#fff}
svg{width:100%;height:560px;cursor:grab;touch-action:none}
text{font-size:12px;fill:#1f2937;paint-order:stroke;stroke:#fff;stroke-width:3px}
.n{cursor:pointer}.dim{opacity:.12}
#info{padding:8px 12px;font-size:13px;color:#374151;border-top:1px solid #e5e7eb;min-height:36px}
</style></head><body><svg id="s" viewBox="0 0 1000 560"></svg>
<div id="info">Cliquez sur un nœud pour voir ses relations. Les nœuds se déplacent à la souris.
 Bleu : document. Vert : valeur. Rouge : contradiction.</div><script>
const D=__DATA__, S=document.getElementById('s'), NS='http://www.w3.org/2000/svg';
const el=(t,a)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);return e};
const N=Object.fromEntries(D.nodes.map(n=>[n.id,n]));
const L=D.edges.map(e=>{e.el=el('line',{stroke:e.conflict?'#dc2626':'#cbd5e1','stroke-width':e.conflict?2.5:1.5});S.appendChild(e.el);return e});
let drag=null;
D.nodes.forEach(n=>{const g=el('g',{class:'n'});
 g.appendChild(n.kind==='document'?el('rect',{x:-11,y:-11,width:22,height:22,rx:4,fill:'#2563eb'}):el('circle',{r:10,fill:n.conflict?'#dc2626':'#16a34a'}));
 const t=el('text',{y:26,'text-anchor':'middle'});t.textContent=n.label;g.appendChild(t);n.el=g;S.appendChild(g);
 g.addEventListener('pointerdown',ev=>{drag=n;ev.stopPropagation();select(n)})});
function draw(){D.nodes.forEach(n=>n.el.setAttribute('transform',`translate(${n.x},${n.y})`));
 L.forEach(e=>{const a=N[e.source],b=N[e.target];for(const [k,v] of [['x1',a.x],['y1',a.y],['x2',b.x],['y2',b.y]])e.el.setAttribute(k,v)})}
function select(n){const keep=new Set([n.id]),lines=[];
 L.forEach(e=>{const on=e.source===n.id||e.target===n.id;e.el.classList.toggle('dim',!on);
  if(on){keep.add(e.source);keep.add(e.target);lines.push(N[e.source].label+' → '+e.passage)}});
 D.nodes.forEach(m=>m.el.classList.toggle('dim',!keep.has(m.id)));
 document.getElementById('info').textContent=n.label+' ('+n.detail+') | '+lines.join('  •  ')}
S.addEventListener('pointerdown',()=>{D.nodes.forEach(m=>m.el.classList.remove('dim'));L.forEach(e=>e.el.classList.remove('dim'))});
window.addEventListener('pointerup',()=>drag=null);
S.addEventListener('pointermove',ev=>{if(!drag)return;const p=new DOMPoint(ev.clientX,ev.clientY).matrixTransform(S.getScreenCTM().inverse());drag.x=p.x;drag.y=p.y;draw()});
draw();
</script></body></html>"""


def _layout(graph: nx.Graph) -> dict:
    """Documents sur un cercle intérieur ; valeurs réparties sur une ellipse extérieure."""
    docs = sorted(n for n, d in graph.nodes(data=True) if d["kind"] == "document")
    positions, angles = {}, {}
    for i, node in enumerate(docs):
        angles[node] = 2 * math.pi * i / max(len(docs), 1) - math.pi / 2
        positions[node] = (500 + 170 * math.cos(angles[node]), 275 + 115 * math.sin(angles[node]))

    def barycentre(value: str) -> float:
        near = [angles[d] for d in graph.neighbors(value)]
        return math.atan2(sum(map(math.sin, near)), sum(map(math.cos, near)))

    values = sorted((n for n in graph if n not in positions), key=lambda n: (barycentre(n), n))
    for i, node in enumerate(values):
        angle = 2 * math.pi * i / len(values) - math.pi / 2 + 0.15
        radius = 1.0 if i % 2 == 0 else 0.83  # alternance pour limiter les chevauchements
        positions[node] = (500 + 390 * radius * math.cos(angle),
                           270 + 245 * radius * math.sin(angle))
    return positions


def to_html(graph: nx.Graph) -> str:
    positions = _layout(graph)
    data = {
        "nodes": [{"id": n, "label": d["label"], "kind": d["kind"], "detail": d["detail"],
                   "conflict": d["conflict"], "x": round(positions[n][0]),
                   "y": round(positions[n][1])} for n, d in graph.nodes(data=True)],
        # source = document, target = valeur
        "edges": [{"source": a if a.startswith("doc::") else b,
                   "target": b if a.startswith("doc::") else a,
                   "conflict": d["conflict"], "passage": d["passage"]}
                  for a, b, d in graph.edges(data=True)],
    }
    # Le contenu vient des documents : on empêche toute sortie de la balise <script>.
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return _TEMPLATE.replace("__DATA__", payload)
