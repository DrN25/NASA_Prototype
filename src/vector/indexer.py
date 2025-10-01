"""Build and query a FAISS index for embeddings."""
from pathlib import Path
import json
from typing import List, Tuple


def build_faiss_index(embeddings: List[List[float]], ids: List[str], dim: int, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    # lazy import faiss
    import faiss
    import numpy as np

    xb = np.array(embeddings, dtype='float32')
    index = faiss.IndexFlatIP(dim) if True else faiss.IndexFlatL2(dim)
    faiss.normalize_L2(xb)
    index.add(xb)
    idx_path = out_dir / 'index.faiss'
    faiss.write_index(index, str(idx_path))
    # save id map
    (out_dir / 'id_map.json').write_text(json.dumps(ids, ensure_ascii=False), encoding='utf-8')
    return idx_path


def load_faiss_index(out_dir: Path):
    import faiss
    idx_path = out_dir / 'index.faiss'
    index = faiss.read_index(str(idx_path))
    ids = json.loads((out_dir / 'id_map.json').read_text(encoding='utf-8'))
    return index, ids


def query_index(index, ids: List[str], embedding, k: int = 5) -> List[Tuple[str, float]]:
    import numpy as np
    import faiss
    vec = np.array([embedding], dtype='float32')
    faiss.normalize_L2(vec)
    D, I = index.search(vec, k)
    res = []
    for dist, idx in zip(D[0], I[0]):
        if idx < 0:
            continue
        res.append((ids[idx], float(dist)))
    return res
