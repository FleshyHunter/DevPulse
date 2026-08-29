"""build.md, Module D task list: "Guardrail to implement, not just
intend: if a proposed sentence cannot be traced to a spec field, the
module must downgrade it to evidence_request automatically. Do not rely
on the prompt alone." Reinforced by the failure-mode table: "Adapter
fabricates claims | Automatic downgrade to evidence_request when no spec
field traces. Code, not prompt."

Nothing here trusts gap.supporting_specs (the report's claim) or a
drafter's derived_from (the drafter's claim) as fact — both are checked
against product.specs, the one ground-truth source. This is what makes
enforcement work the same whether the candidate text came from the
offline MechanicalDrafter or a real LLM that might hallucinate.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .schemas import DraftedEdit, Gap, Product

_VALUE_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+")


def spec_actually_supports(product: Product, claimed: str) -> str | None:
    """'upper: engineered mesh' -> canonical 'upper: engineered mesh' iff
    product.specs really has that key with that value; else None."""
    if ":" not in claimed:
        return None
    key, _, value = claimed.partition(":")
    key, value = key.strip(), value.strip()
    if key not in product.specs:
        return None
    if str(product.specs[key]).strip().lower() != value.lower():
        return None
    return f"{key}: {product.specs[key]}"


def verified_specs(product: Product, claimed_specs: list[str]) -> list[str]:
    verified: list[str] = []
    for claim in claimed_specs:
        match = spec_actually_supports(product, claim)
        if match:
            verified.append(match)
    return verified


def text_reflects_specs(new_text: str | None, verified: list[str]) -> bool:
    """Every verified spec must contribute at least one value token
    (len > 2, to skip noise like 'a'/'of') that literally appears in the
    drafted text. Mechanical, not model self-report."""
    if not new_text or not verified:
        return False
    lowered = new_text.lower()
    for spec in verified:
        _, _, value = spec.partition(":")
        tokens = [t for t in _VALUE_TOKEN_RE.findall(value.lower()) if len(t) > 2]
        if tokens and not any(token in lowered for token in tokens):
            return False
    return True


@dataclass
class GuardrailResult:
    action: Literal["edit", "evidence_request"]
    new_text: str | None
    derived_from: list[str]
    request: str | None
    downgraded: bool


def enforce(gap: Gap, product: Product, drafted: DraftedEdit) -> GuardrailResult:
    """Only meaningful for class == 'derivable'. Independently
    re-verifies the drafter's output; forces evidence_request if
    verification fails, regardless of what the report classified or the
    drafter produced."""
    verified = verified_specs(product, drafted.derived_from)
    if verified and text_reflects_specs(drafted.new_text, verified):
        return GuardrailResult(
            action="edit", new_text=drafted.new_text, derived_from=verified,
            request=None, downgraded=False,
        )

    request = (
        f"Claimed spec support for '{gap.intent}' on {product.id} could not be "
        f"verified against its real spec data ({dict(product.specs)}); downgraded "
        f"from a proposed edit to an evidence request by BLUE's guardrail."
    )
    return GuardrailResult(
        action="evidence_request", new_text=None, derived_from=[],
        request=request, downgraded=True,
    )
