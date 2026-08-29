"""The search index — this is Module A's search() contract from build.md
section 4: "search takes a string and returns a ranked list of product
ids. Nothing else. Red must not need to know how it works."

Ranking is pure lexical/TF-IDF similarity over each product's searchable
text (name + description + spec values). Deliberately NOT folding query
constraints (price, weight) into the ranking score — see keywords.py's
docstring and the module README notes: constraint matching against specs
is RED's mechanical check (project_spec.md 2.4), not search's job. Search
answers "what did the catalog's words match", which is exactly the
discoverability signal RED needs to log never_returned correctly.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .keywords import extract_constraints, extract_keywords
from .schemas import Product, SearchResponse, SearchResult
from .vectorizer import TfidfVectorizer, cosine_sim_matrix

_MODULE_DIR = Path(__file__).resolve().parent
_ROOT_PRODUCTS_DIR = _MODULE_DIR.parent.parent / "products"
_FIXTURE_PRODUCTS_DIR = _MODULE_DIR / "fixtures" / "products"


def default_products_dir() -> Path:
    """Prefer the real catalog (root products/, owned by the site module)
    once it exists; fall back to local fixtures so this module runs
    standalone before that lands (build.md Phase 1)."""
    if _ROOT_PRODUCTS_DIR.is_dir() and any(_ROOT_PRODUCTS_DIR.glob("*.json")):
        return _ROOT_PRODUCTS_DIR
    return _FIXTURE_PRODUCTS_DIR


def load_products(products_dir: Path) -> list[Product]:
    products: list[Product] = []
    for path in sorted(products_dir.glob("*.json")):
        with path.open() as f:
            data = json.load(f)
        products.append(Product.model_validate(data))
    return products


def searchable_text(product: Product) -> str:
    """Name + description only — deliberately excludes specs.

    project_spec.md 2.3: "the description is the mutable surface — what
    the adapter edits and what search matches against." If specs leaked
    into the index, a product would already be discoverable via its raw
    spec fields before Blue ever writes anything, and there would be no
    before/after delta to measure (build.md's "Search too good already"
    failure mode).
    """
    return f"{product.name} {product.description}"


class SearchIndex:
    def __init__(self, products_dir: Path | None = None) -> None:
        self.products_dir = products_dir or default_products_dir()
        self.products: list[Product] = []
        self.vectorizer = TfidfVectorizer()
        self.doc_matrix: np.ndarray = np.zeros((0, 0))
        self.build()

    def build(self) -> None:
        """(Re)load every product file and refit the index. Call this
        after products/ changes on disk — this is the re-index trigger
        Module D calls after applying an approved edit (build.md 4.D.5)."""
        self.products = load_products(self.products_dir)
        texts = [searchable_text(p) for p in self.products]
        self.vectorizer.fit(texts)
        self.doc_matrix = np.stack(
            [self.vectorizer.transform(t) for t in texts]
        ) if texts else np.zeros((0, 0))

    reindex = build  # alias matching the Makefile target name in build.md

    def search(self, query: str, k: int = 5) -> list[str]:
        """The contract: string in, ranked product ids out. Nothing else."""
        return [r.product_id for r in self.search_detailed(query, k).results]

    def search_detailed(self, query: str, k: int = 5) -> SearchResponse:
        keywords = extract_keywords(query)
        constraints = extract_constraints(query)

        if not self.products:
            return SearchResponse(query=query, keywords=keywords, constraints=constraints, results=[])

        query_vec = self.vectorizer.transform(query)
        scores = cosine_sim_matrix(query_vec, self.doc_matrix)

        ranked_idx = np.argsort(-scores)[:k]
        results = [
            SearchResult(
                product_id=self.products[i].id,
                score=float(scores[i]),
                matched_keywords=sorted(set(keywords) & set(extract_keywords(searchable_text(self.products[i])))),
            )
            for i in ranked_idx
            if scores[i] > 0
        ]
        return SearchResponse(query=query, keywords=keywords, constraints=constraints, results=results)

    def never_returned(self, all_queries: list[str], k: int = 5) -> list[str]:
        """Convenience for sanity-checking locally: which product ids never
        appear across a batch of queries. RED owns the real version of this
        against logged searches (contracts 3.4) — this is a local smoke test,
        not the report pipeline."""
        seen: set[str] = set()
        for query in all_queries:
            seen.update(self.search(query, k))
        return [p.id for p in self.products if p.id not in seen]
