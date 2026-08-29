"""build.md Module D tasks 1-4: batch trigger reading the whole report
(never a single search — "this is the anti-cloaking property; do not
add a per-query path even as a convenience"), three-case triage per gap.
"""
from __future__ import annotations

from pathlib import Path

from . import guardrail
from .drafter import Drafter
from .schemas import Gap, Product, Proposal, Report


def next_proposal_id(existing_ids: set[str]) -> str:
    n = 1
    while f"prop_{n:03d}" in existing_ids:
        n += 1
    return f"prop_{n:03d}"


def load_existing_by_gap(proposals_dir: Path) -> dict[str, Proposal]:
    if not proposals_dir.is_dir():
        return {}
    by_gap: dict[str, Proposal] = {}
    for path in sorted(proposals_dir.glob("prop_*.json")):
        proposal = Proposal.model_validate_json(path.read_text())
        by_gap[proposal.gap_id] = proposal
    return by_gap


def build_proposal(proposal_id: str, gap: Gap, product: Product, drafter: Drafter) -> Proposal:
    if gap.class_ == "not_applicable":
        return Proposal(id=proposal_id, gap_id=gap.id, product_id=product.id, action="no_action")

    if gap.class_ == "evidence_required":
        request = drafter.draft_evidence_request(product, gap)
        return Proposal(
            id=proposal_id, gap_id=gap.id, product_id=product.id,
            action="evidence_request", request=request,
        )

    # gap.class_ == "derivable" — draft, then MECHANICALLY VERIFY. A
    # fabricated claim here silently becomes an evidence_request
    # proposal instead, regardless of what the report or the drafter said.
    drafted = drafter.draft_edit(product, gap)
    result = guardrail.enforce(gap, product, drafted)
    return Proposal(
        id=proposal_id, gap_id=gap.id, product_id=product.id,
        action=result.action, new_text=result.new_text,
        derived_from=result.derived_from, request=result.request,
    )


def run_triage(
    report: Report,
    products: dict[str, Product],
    drafter: Drafter,
    existing: dict[str, Proposal] | None = None,
) -> list[Proposal]:
    existing = existing or {}
    existing_ids = {p.id for p in existing.values()}
    proposals: list[Proposal] = []

    for gap in report.gaps:
        prior = existing.get(gap.id)
        if prior is not None and prior.status != "pending":
            proposals.append(prior)  # never clobber a reviewed decision
            continue

        proposal_id = prior.id if prior else next_proposal_id(existing_ids)
        existing_ids.add(proposal_id)
        proposals.append(build_proposal(proposal_id, gap, products[gap.product_id], drafter))

    return proposals
