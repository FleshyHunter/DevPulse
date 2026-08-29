"""Report and Proposal shapes now live in contracts/schemas.py — the
canonical version this module's own docstring once said to switch to
once it existed. Re-exported here so existing `from .schemas import X`
call sites in this package don't need to change. DraftedEdit stays
local — it's not a build.md contract type, just an internal candidate a
Drafter produces before guardrail.enforce() verifies it.
"""
from __future__ import annotations

from pydantic import BaseModel

from contracts.schemas import (
    EditLogEntry,
    Gap,
    IntentCluster,
    NeverSurfaced,
    Product,
    Proposal,
    Report,
    SurfacedButLost,
)

__all__ = [
    "EditLogEntry", "Product", "Gap", "IntentCluster", "NeverSurfaced",
    "SurfacedButLost", "Report", "Proposal", "DraftedEdit",
]


class DraftedEdit(BaseModel):
    new_text: str
    derived_from: list[str] = []
