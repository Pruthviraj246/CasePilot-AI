"""Small, inspectable cosine index over token counts."""

import re
from collections import Counter
from functools import lru_cache

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter

try:
    import faiss
except (ImportError, OSError):
    faiss = None

BACKEND = "FAISS" if faiss else "NumPy"


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower())


@lru_cache(maxsize=12)
def build(rows):
    splitter = RecursiveCharacterTextSplitter(chunk_size=95, chunk_overlap=16)
    chunks = [
        (i, words(title + " " + title + " " + part))
        for i, title, body in rows
        for part in splitter.split_text(body)
    ]
    vocab = sorted({w for _, tokens in chunks for w in tokens})

    def vector(tokens):
        counts = Counter(tokens)
        return [counts[w] for w in vocab]

    matrix = np.array([vector(tokens) for _, tokens in chunks], dtype="float32")
    if not faiss or not vocab:
        return (
            matrix / np.maximum(np.linalg.norm(matrix, axis=1, keepdims=True), 1),
            vector,
            chunks,
        )
    faiss.normalize_L2(matrix)
    index = faiss.IndexFlatIP(len(vocab))
    index.add(matrix)
    return index, vector, chunks


def search(rows, query, k=3):
    if not rows:
        return []
    index, vector, chunks = build(tuple((r["id"], r["title"], r["body"]) for r in rows))
    q = np.array([vector(words(query))], dtype="float32")
    if isinstance(index, np.ndarray):
        raw = (q / max(1, np.linalg.norm(q))) @ index.T
        ids = np.argsort(-raw, axis=1)
        scores = np.take_along_axis(raw, ids, axis=1)
    else:
        faiss.normalize_L2(q)
        scores, ids = index.search(q, len(chunks))
    found = {}
    lookup = {r["id"]: r for r in rows}
    for score, j in zip(scores[0], ids[0], strict=False):
        key = chunks[j][0]
        if score > 0.08:
            found.setdefault(key, dict(lookup[key], score=round(float(score), 4)))
    return list(found.values())[:k]
