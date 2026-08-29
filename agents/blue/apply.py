"""build.md Module D task 5 + interfaces table "D | A | edited
products/*.json + re-index trigger" + failure-mode table "Two people
edit products/ | Only A creates, only D modifies, and only via approved
proposals." Only status == 'approved' AND action == 'edit' proposals
ever touch a product file — an approved evidence_request/no_action
proposal (e.g. a dashboard bug) must be a no-op here.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .reindex import trigger_reindex
from .schemas import EditLogEntry, Product, Proposal


def load_proposals(proposals_dir: Path) -> list[Proposal]:
    return [
        Proposal.model_validate_json(path.read_text())
        for path in sorted(proposals_dir.glob("prop_*.json"))
    ]


def apply_proposal(proposal: Proposal, product: Product) -> Product:
    entry = EditLogEntry(
        at=datetime.now(timezone.utc).isoformat(),
        added=proposal.new_text or "",
        derived_from=proposal.derived_from,
        proposal_id=proposal.id,
    )
    new_description = (product.description.rstrip() + " " + (proposal.new_text or "")).strip()
    return product.model_copy(update={
        "description": new_description,
        "edit_log": [*product.edit_log, entry],
    })


def apply_approved(
    proposals_dir: Path,
    products_dir: Path,
    reindex_fn: Callable[[], str] = trigger_reindex,
) -> list[str]:
    to_apply = [
        p for p in load_proposals(proposals_dir)
        if p.status == "approved" and p.action == "edit"
    ]

    applied: list[str] = []
    for proposal in to_apply:
        path = products_dir / f"{proposal.product_id}.json"
        product = Product.model_validate(json.loads(path.read_text()))
        updated = apply_proposal(proposal, product)
        path.write_text(json.dumps(updated.model_dump(), indent=2))
        applied.append(proposal.id)

    if applied:
        reindex_fn()

    return applied
