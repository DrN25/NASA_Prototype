"""Embedding utilities using sentence-transformers."""
from pathlib import Path
from typing import List


class EmbeddingModel:
    def __init__(self, model_name: str = 'all-MiniLM-L6-v2'):
        # lazy import to avoid heavy imports at module import time
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model_name)

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return self.model.encode(texts, show_progress_bar=False, convert_to_numpy=True).tolist()


def load_and_embed(docs: List[dict], model_name: str = 'all-MiniLM-L6-v2') -> List[List[float]]:
    """Given list of docs with 'id' and 'text' keys, return embeddings in same order."""
    texts = [d.get('text', '') for d in docs]
    m = EmbeddingModel(model_name)
    return m.embed_texts(texts)
