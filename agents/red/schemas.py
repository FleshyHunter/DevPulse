"""Persona and SearchLogLine live in contracts/schemas.py — build.md
section 3.2 and 3.3. Re-exported here so this package's own call sites
read `from .schemas import X` like every other module's do.
"""
from __future__ import annotations

from contracts.schemas import (
    Gap,
    IntentCluster,
    NeverSurfaced,
    Persona,
    Product,
    Report,
    SearchLogLine,
    SurfacedButLost,
)

__all__ = [
    "Persona", "SearchLogLine", "Product", "Report", "Gap",
    "IntentCluster", "NeverSurfaced", "SurfacedButLost",
]
