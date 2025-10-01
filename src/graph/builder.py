"""Build a simple graph.json from document texts, embeddings and FAISS neighbors.

Outputs a JSON with 'nodes' and 'links' suitable for the frontend.
"""
from pathlib import Path
import json
from typing import List

from ..config import DATA, RAW_META, ARTICLES, FAISS
from ..extract import extract_text_from_pdf
from ..vector.embed import load_and_embed
from ..vector.indexer import load_faiss_index, query_index

from sklearn.cluster import KMeans


def _ensure_text(id_: str):
    txtp = ARTICLES / f"{id_}.txt"
    if txtp.exists():
        return txtp.read_text(encoding='utf-8')
    # fallback: try extract from raw_pdf
    pdfp = (Path('data') / 'raw_pdfs') / f"{id_}.pdf"
    if pdfp.exists():
        txtp.parent.mkdir(parents=True, exist_ok=True)
        extract_text_from_pdf(pdfp, txtp)
        return txtp.read_text(encoding='utf-8')
    return ""


def build_graph(k: int = 5, n_clusters: int = None, out_path: Path = None):
    out_path = out_path or (DATA / 'graph.json')
    idx, ids = load_faiss_index(FAISS)
    # collect texts
    docs = []
    for id_ in ids:
        txt = _ensure_text(id_)
        docs.append({'id': id_, 'text': txt})

    if not docs:
        raise RuntimeError('No documents found to build graph')

    # compute embeddings
    embs = load_and_embed(docs)

    # clustering
    n = len(embs)
    if n_clusters is None:
        n_clusters = min(8, max(1, int(n ** 0.5)))
    if n_clusters <= 0:
        n_clusters = 1
    if n <= 1:
        labels = [0] * n
    else:
        km = KMeans(n_clusters=n_clusters, random_state=42)
        labels = km.fit_predict(embs).tolist()

    # build nodes
    nodes = []
    for i, d in enumerate(docs):
        mid = d['id']
        meta = {}
        mpath = RAW_META / f"{mid}.json"
        if mpath.exists():
            try:
                meta = json.loads(mpath.read_text(encoding='utf-8'))
            except Exception:
                meta = {}
        title = meta.get('title') or meta.get('doi') or mid
        nodes.append({'id': mid, 'title': title, 'cluster': labels[i]})

    # build links using FAISS neighbors
    links = []
    for i, emb in enumerate(embs):
        res = query_index(idx, ids, emb, k=k+1)
        # res includes self with highest score; filter self
        for tgt, score in res:
            if tgt == docs[i]['id']:
                continue
            links.append({'source': docs[i]['id'], 'target': tgt, 'weight': score})

    graph = {'nodes': nodes, 'links': links}
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(graph, ensure_ascii=False, indent=2), encoding='utf-8')
    return out_path


if __name__ == '__main__':
    p = build_graph(k=5)
    print('Wrote', p)
