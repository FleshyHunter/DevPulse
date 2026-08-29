"""Minimal TF-IDF vectorizer, pure numpy.

Not swapped for sentence-transformers embeddings here on purpose — the
spec (project_spec.md 2.3) only requires embedding *similarity*, and
build.md's own tech table lists "numpy cosine" as an accepted alternative
to FAISS/sentence-transformers. Keyword decomposition (see keywords.py)
is the point of this module; TF-IDF keeps ranking local and instant with
no model download in the hot loop.

If a semantic embedding backend is wanted later, swap it in behind the
same fit()/transform() interface — index.py doesn't need to change.
"""
from __future__ import annotations

from collections import Counter

import numpy as np

from .keywords import extract_keywords


class TfidfVectorizer:
    def __init__(self) -> None:
        self.vocab: dict[str, int] = {}
        self.idf: np.ndarray | None = None

    def fit(self, documents: list[str]) -> "TfidfVectorizer":
        doc_token_sets = [set(extract_keywords(doc)) for doc in documents]

        vocab: dict[str, int] = {}
        for tokens in doc_token_sets:
            for token in tokens:
                if token not in vocab:
                    vocab[token] = len(vocab)
        self.vocab = vocab

        n_docs = len(documents)
        doc_freq = np.zeros(len(vocab), dtype=np.float64)
        for tokens in doc_token_sets:
            for token in tokens:
                doc_freq[vocab[token]] += 1

        # smoothed idf, always positive
        self.idf = np.log((1 + n_docs) / (1 + doc_freq)) + 1.0
        return self

    def transform(self, text: str) -> np.ndarray:
        if self.idf is None:
            raise RuntimeError("TfidfVectorizer.fit() must be called before transform()")

        vec = np.zeros(len(self.vocab), dtype=np.float64)
        counts = Counter(extract_keywords(text))
        if not counts:
            return vec

        max_count = max(counts.values())
        for token, count in counts.items():
            idx = self.vocab.get(token)
            if idx is None:
                continue
            tf = 0.5 + 0.5 * (count / max_count)  # smoothed term frequency
            vec[idx] = tf * self.idf[idx]

        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec


def cosine_sim_matrix(query_vec: np.ndarray, doc_matrix: np.ndarray) -> np.ndarray:
    """query_vec: (D,), doc_matrix: (N, D), both expected pre-normalized.

    Returns (N,) similarity scores.
    """
    if doc_matrix.size == 0:
        return np.zeros(0)
    return doc_matrix @ query_vec
