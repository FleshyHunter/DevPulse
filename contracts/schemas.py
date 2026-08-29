"""The canonical contract shapes — build.md section 3. Every module
(agents/search/, agents/blue/, agents/red/) imports from here for the
frozen cross-module types instead of maintaining its own copy.

This file didn't exist when agents/search/ and agents/blue/ were first
built, so each duplicated Product/EditLogEntry (and blue additionally
duplicated Report/Gap/Proposal) locally — both of those modules' own
docstrings said "if contracts/schemas.py lands later with a canonical
version, switch imports to that one instead of maintaining two copies."
agents/red/ needing the same Persona/Report/Proposal shapes a third
module over is that trigger. Changing this file is a contract change —
per build.md section 9, announce it and update fixtures in the same
commit.
"""
from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


# --- 3.1 Product ---

class EditLogEntry(BaseModel):
    at: str
    added: str
    derived_from: list[str] = []
    proposal_id: str | None = None


class Product(BaseModel):
    id: str
    name: str
    price_sgd: float
    specs: dict[str, str | int | float]
    description: str
    edit_log: list[EditLogEntry] = []


# --- 3.2 Persona ---

class Persona(BaseModel):
    id: str
    seed_id: str
    origin: Literal["real", "variant"]
    set: Literal["seen", "held_out"]
    frozen_at: str
    stated_need: str
    hard_constraints: list[str] = []
    soft_preferences: list[str] = []
    trade_offs_unresolved: list[str] = []
    context: list[str] = []
    stress_axis: str


# --- 3.3 Search log line ---

class SearchLogLine(BaseModel):
    persona_id: str
    set: Literal["seen", "held_out"]
    phase: Literal["before", "after"]
    query: str
    returned: list[str]
    never_returned: list[str]
    constraint_matches: dict[str, bool] = {}
    chosen: str | None = None
    run: int = 1


# --- 3.4 Report ---

class IntentCluster(BaseModel):
    label: str
    count: int
    example_queries: list[str] = []


class NeverSurfaced(BaseModel):
    product_id: str
    missed_intents: list[str]


class SurfacedButLost(BaseModel):
    product_id: str
    lost_to: str
    winner_said: str


class Gap(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    product_id: str
    intent: str
    class_: Literal["derivable", "evidence_required", "not_applicable"] = Field(alias="class")
    supporting_specs: list[str] = []


class Report(BaseModel):
    generated_at: str
    phase: Literal["before", "after"]
    intent_clusters: list[IntentCluster] = []
    never_surfaced: list[NeverSurfaced] = []
    surfaced_but_lost: list[SurfacedButLost] = []
    gaps: list[Gap]


# --- 3.5 Proposal ---

class Proposal(BaseModel):
    id: str
    gap_id: str
    product_id: str
    action: Literal["edit", "evidence_request", "no_action"]
    new_text: str | None = None
    derived_from: list[str] = []
    request: str | None = None
    status: Literal["pending", "approved", "rejected"] = "pending"
