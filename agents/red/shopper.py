"""build.md Module C tasks 2 and 4, and the interfaces table's one
explicitly sanctioned cross-module import: "A | C | search(query, k) ->
[product_id], HTTP or import." Every other cross-module boundary in this
project is file-only; this is the one pair build.md carves out an
exception for, since search's contract is exactly a pure function.

Shops the public page content only (project_spec.md 2.4) — uses
SearchIndex.products (the same Product records search() ranked against)
for the never_returned set-difference and constraint checking, never a
separate read of products/*.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from agents.search.index import SearchIndex

from .constraints import constraint_matches
from .query_gen import QueryGenerator
from .schemas import Persona, SearchLogLine


def _choose(returned: list[str], matches: dict[str, bool]) -> str | None:
    """Mechanical, not model-judged: the shopper picks the highest-ranked
    result that satisfies every hard constraint; if none do, they settle
    for the top-ranked result anyway (a real shopper doesn't walk away
    empty-handed just because nothing was perfect)."""
    if not returned:
        return None
    for product_id in returned:
        if matches.get(product_id):
            return product_id
    return returned[0]


def shop_one(
    persona: Persona,
    query: str,
    index: SearchIndex,
    phase: Literal["before", "after"],
    k: int = 5,
) -> SearchLogLine:
    returned = index.search(query, k)
    all_ids = [p.id for p in index.products]
    never_returned = [pid for pid in all_ids if pid not in returned]

    products_by_id = {p.id: p for p in index.products}
    returned_products = [products_by_id[pid] for pid in returned]
    matches = constraint_matches(persona.hard_constraints, returned_products)

    return SearchLogLine(
        persona_id=persona.id,
        set=persona.set,
        phase=phase,
        query=query,
        returned=returned,
        never_returned=never_returned,
        constraint_matches=matches,
        chosen=_choose(returned, matches),
        run=1,
    )


def run_shop(
    personas: list[Persona],
    index: SearchIndex,
    query_generator: QueryGenerator,
    phase: Literal["before", "after"],
    k: int = 5,
) -> list[SearchLogLine]:
    """Batch entry point: build.md `make shop PHASE=before SET=seen`."""
    log_lines: list[SearchLogLine] = []
    for persona in personas:
        query = query_generator.generate(persona)
        log_lines.append(shop_one(persona, query, index, phase, k))
    return log_lines


def append_log(log_lines: list[SearchLogLine], log_path: Path) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a") as f:
        for line in log_lines:
            f.write(line.model_dump_json() + "\n")


def load_log(log_path: Path) -> list[SearchLogLine]:
    if not log_path.exists():
        return []
    lines = []
    with log_path.open() as f:
        for raw in f:
            raw = raw.strip()
            if raw:
                lines.append(SearchLogLine.model_validate(json.loads(raw)))
    return lines
