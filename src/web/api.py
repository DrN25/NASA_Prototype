from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
import json

from ..config import DATA, RAW_META, FAISS
from ..vector.indexer import load_faiss_index, query_index
from ..vector.embed import EmbeddingModel
from fastapi.staticfiles import StaticFiles
from pathlib import Path

app = FastAPI(title='NASA PMC Graph API')

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_methods=['GET', 'POST', 'OPTIONS'],
    allow_headers=['*'],
)

# mount static UI from package (after app exists)
UI_DIR = Path(__file__).resolve().parent / 'static'
if UI_DIR.exists():
    # serve static assets under /static to avoid shadowing API routes
    app.mount('/static', StaticFiles(directory=str(UI_DIR), html=True), name='static')


@app.get('/')
def index():
    idx = UI_DIR / 'index.html'
    if idx.exists():
        from fastapi.responses import FileResponse
        return FileResponse(str(idx))
    return {'msg': 'UI not found'}


class SearchRequest(BaseModel):
    q: str
    k: int = 5
    page: int = 1
    size: int = 10
    score_threshold: float | None = None


# cached resources to avoid re-loading heavy models/index on every request
_INDEX = None
_IDS = None
_EMB_MODEL: EmbeddingModel | None = None


def _load_index_cached():
    global _INDEX, _IDS
    if _INDEX is None or _IDS is None:
        _INDEX, _IDS = load_faiss_index(FAISS)
    return _INDEX, _IDS


def _get_emb_model():
    global _EMB_MODEL
    if _EMB_MODEL is None:
        _EMB_MODEL = EmbeddingModel()
    return _EMB_MODEL


@app.on_event('startup')
def _startup_cache():
    # preload index and model to reduce first-request latency
    try:
        _load_index_cached()
    except Exception:
        pass
    try:
        _get_emb_model()
    except Exception:
        pass


@app.get('/health')
def health():
    ok = True
    msgs = []
    try:
        idx, ids = _load_index_cached()
        msgs.append(f'index={len(ids)}')
    except Exception as e:
        ok = False
        msgs.append(f'index_err:{e}')
    try:
        _get_emb_model()
        msgs.append('emb_model=ready')
    except Exception as e:
        ok = False
        msgs.append(f'emb_err:{e}')
    return {'ok': ok, 'msgs': msgs}


def _load_graph():
    p = DATA / 'graph.json'
    if not p.exists():
        return {'nodes': [], 'links': []}
    return json.loads(p.read_text(encoding='utf-8'))


@app.get('/graph')
def get_graph():
    return _load_graph()


@app.get('/doc/{doc_id}')
def get_doc(doc_id: str):
    mpath = RAW_META / f"{doc_id}.json"
    if not mpath.exists():
        raise HTTPException(status_code=404, detail='doc not found')
    try:
        return json.loads(mpath.read_text(encoding='utf-8'))
    except Exception:
        raise HTTPException(status_code=500, detail='failed to read metadata')


@app.post('/search')
def post_search(req: SearchRequest):
    # load index
    try:
        idx, ids = _load_index_cached()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'index load error: {e}')
    # compute enough neighbors to page
    top_k = max(req.k, req.page * req.size)
    model = _get_emb_model()
    emb = model.model.encode([req.q], convert_to_numpy=True)[0]
    # query
    res = query_index(idx, ids, emb, k=top_k)
    # optional threshold
    if req.score_threshold is not None:
        res = [(i, s) for (i, s) in res if s >= req.score_threshold]
    # paging
    start = (req.page - 1) * req.size
    end = start + req.size
    page_items = res[start:end]
    out = []
    for id_, score in page_items:
        meta = {}
        try:
            meta = json.loads((RAW_META / f"{id_}.json").read_text(encoding='utf-8'))
        except Exception:
            meta = {}
        out.append({'id': id_, 'score': score, 'meta': meta})
    return {'total': len(res), 'page': req.page, 'size': req.size, 'results': out}


@app.get('/suggest/{doc_id}')
def suggest(doc_id: str, k: int = 5):
    try:
        idx, ids = _load_index_cached()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'index load error: {e}')
    # load doc text to embed
    # try to load from RAW_META a cached 'summary' or fallback
    meta = {}
    try:
        meta = json.loads((RAW_META / f"{doc_id}.json").read_text(encoding='utf-8'))
    except Exception:
        meta = {}
    text = meta.get('abstractText') or meta.get('title') or ''
    if not text:
        raise HTTPException(status_code=404, detail='no text to embed for doc')
    model = _get_emb_model()
    emb = model.model.encode([text], convert_to_numpy=True)[0]
    res = query_index(idx, ids, emb, k=k+1)
    out = []
    for id_, score in res:
        if id_ == doc_id:
            continue
        out.append({'id': id_, 'score': score})
    return {'suggestions': out}
