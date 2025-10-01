from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse
from pathlib import Path
import re
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
import numpy as np

BASE = Path(__file__).parent.parent
DATA_DIR = BASE / "data" / "articles"

app = FastAPI()
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


def load_articles():
    articles = []
    for p in sorted(DATA_DIR.glob("*.txt")):
        text = p.read_text(encoding="utf-8")
        articles.append({
            "id": p.stem,
            "path": str(p),
            "text": text,
        })
    return articles


def clean_text(t: str) -> str:
    t = t.replace("\n", " ")
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def summarize_basic(t: str, n_sentences=2) -> str:
    # trivial summarization: take the first n sentences
    sents = re.split(r'(?<=[.!?]) +', t)
    return " ".join(sents[:n_sentences]).strip()


@app.get("/graph")
def graph():
    articles = load_articles()
    for a in articles:
        a["clean"] = clean_text(a["text"]).lower()
        a["summary"] = summarize_basic(a["clean"], 2)

    corpus = [a["clean"] for a in articles]
    if len(corpus) == 0:
        return JSONResponse({"nodes": [], "links": []})

    # TF-IDF vectorizer for keywords and vectors
    vectorizer = TfidfVectorizer(stop_words='english', max_features=2000)
    X = vectorizer.fit_transform(corpus)

    # keywords: top terms by tf-idf for each doc
    feature_names = np.array(vectorizer.get_feature_names_out())
    nodes = []
    for i, a in enumerate(articles):
        row = X[i].toarray().ravel()
        top_idx = row.argsort()[::-1][:8]
        keywords = feature_names[top_idx][row[top_idx] > 0].tolist()
        nodes.append({
            "id": a["id"],
            "title": a["id"],
            "summary": a["summary"],
            "keywords": keywords,
        })

    # clustering to create links between similar docs
    n_clusters = min(8, max(1, len(articles) // 2))
    km = KMeans(n_clusters=n_clusters, random_state=42)
    labels = km.fit_predict(X)

    links = []
    # link documents within the same cluster and also nearest neighbors by cosine
    from sklearn.metrics.pairwise import cosine_similarity
    sim = cosine_similarity(X)
    for i in range(len(articles)):
        # link to top 3 similar docs (excluding self)
        idxs = np.argsort(sim[i])[::-1]
        count = 0
        for j in idxs:
            if i == j:
                continue
            links.append({"source": articles[i]["id"], "target": articles[j]["id"], "weight": float(sim[i, j])})
            count += 1
            if count >= 3:
                break

    return JSONResponse({"nodes": nodes, "links": links})


@app.get("/")
def root():
    index_path = BASE / "static" / "index.html"
    return FileResponse(index_path)
