"""NLP utilities: YAKE keywords and simple extractive summary."""
from typing import List
from pathlib import Path


def extract_keywords(text: str, max_keywords: int = 8) -> List[str]:
    try:
        import yake
    except Exception:
        raise RuntimeError("YAKE required. Install with 'pip install yake'")
    kw_extractor = yake.KeywordExtractor(lan="en", n=2, top=max_keywords)
    kws = [kw for kw, score in kw_extractor.extract_keywords(text)]
    return kws


def extractive_summary(text: str, max_sentences: int = 3) -> str:
    # Very small TF-IDF sentence scorer using sklearn TfidfVectorizer
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    import re

    sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if s.strip()]
    if not sents:
        return ""
    if len(sents) <= max_sentences:
        return "\n".join(sents)
    vect = TfidfVectorizer(stop_words='english')
    X = vect.fit_transform(sents)
    scores = X.sum(axis=1)
    # scores is a matrix; convert to list
    scores = [float(v) for v in scores]
    ranked_idx = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
    chosen = sorted(ranked_idx[:max_sentences])
    return "\n".join([sents[i] for i in chosen])
