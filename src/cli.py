"""Small CLI to orchestrate the pipeline stages for smoke runs."""
import argparse
from pathlib import Path
from .ingest.downloader import ingest_from_csv
from .extract import extract_text_from_pdf
from .vector.embed import load_and_embed
from .vector.indexer import build_faiss_index, load_faiss_index, query_index
from .config import RAW_PDFS, ARTICLES, FAISS, EMBEDDINGS


def collect_texts(limit=None):
    """Extract text from PDFs into data/articles only when missing.

    Skips extraction if the .txt file already exists and is non-empty.
    """
    ARTICLES.mkdir(parents=True, exist_ok=True)
    pdfs = list(RAW_PDFS.glob('PMC*.pdf'))
    if limit:
        pdfs = pdfs[:limit]
    docs = []
    for p in pdfs:
        out = ARTICLES / (p.stem + '.txt')
        # skip extraction if file exists and has content
        if out.exists() and out.stat().st_size > 100:
            txt = out.read_text(encoding='utf-8')
        else:
            try:
                extract_text_from_pdf(p, out)
                txt = out.read_text(encoding='utf-8')
            except Exception as e:
                print('Extraction failed for', p.name, e)
                txt = ''
        docs.append({'id': p.stem, 'text': txt})
    return docs


def process(limit=5, force: bool = False):
    # ingest (metadata + pdfs)
    ingest_from_csv(limit=limit)
    # extract (skip existing)
    docs = collect_texts(limit=limit)

    # embeddings + index: skip if FAISS already exists unless forced
    idx_file = FAISS / 'index.faiss'
    id_map = FAISS / 'id_map.json'
    if idx_file.exists() and id_map.exists() and not force:
        print('FAISS index already exists; skipping embedding/index step (use --force to rebuild)')
        print('Loaded', len(docs), 'documents (extraction skipped/used existing files)')
        return

    # embeddings
    embs = load_and_embed(docs)
    EMBEDDINGS.mkdir(parents=True, exist_ok=True)
    (EMBEDDINGS / 'embeddings.json').write_text('')
    # index
    dim = len(embs[0]) if embs else 0
    build_faiss_index(embs, [d['id'] for d in docs], dim, FAISS)
    print('Processed and indexed', len(docs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['process', 'query'])
    ap.add_argument('--limit', type=int, default=5)
    ap.add_argument('--force', action='store_true', help='Force re-extraction / reindexing even if outputs exist')
    ap.add_argument('--q', type=str, default=None)
    args = ap.parse_args()
    if args.cmd == 'process':
        process(limit=args.limit, force=args.force)
    elif args.cmd == 'query':
        # simple interactive query demo
        idx, ids = load_faiss_index(FAISS)
        if args.q is None:
            print('Provide --q with a short query text')
            return
        emb = load_and_embed([{'id':'q','text':args.q}])[0]
        res = query_index(idx, ids, emb, k=5)
        print('Results:', res)


if __name__ == '__main__':
    main()
