"""Local HTTP endpoint for search, per build.md Module A task 3:
"expose search(query, k) as both a Python function and a local HTTP
endpoint."

Run: python -m agents.search.server  (or: uvicorn agents.search.server:app)
"""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel

from .index import SearchIndex
from .schemas import SearchResponse

app = FastAPI(title="DevPulse Search")
_index = SearchIndex()


class SearchRequest(BaseModel):
    query: str
    k: int = 5


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "products_indexed": len(_index.products)}


@app.post("/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    return _index.search_detailed(req.query, req.k)


@app.post("/reindex")
def reindex() -> dict:
    _index.build()
    return {"status": "ok", "products_indexed": len(_index.products)}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
