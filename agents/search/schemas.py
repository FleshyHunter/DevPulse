"""Product/EditLogEntry now live in contracts/schemas.py (the canonical
version this module's own docstring once said to switch to once it
existed). Re-exported here so existing `from .schemas import Product`
call sites in this package don't need to change.
"""
from __future__ import annotations

from pydantic import BaseModel

from contracts.schemas import EditLogEntry, Product

__all__ = ["EditLogEntry", "Product", "SearchResult", "SearchResponse"]


class SearchResult(BaseModel):
    product_id: str
    score: float
    matched_keywords: list[str] = []


class SearchResponse(BaseModel):
    query: str
    keywords: list[str]
    constraints: dict[str, float]
    results: list[SearchResult]
