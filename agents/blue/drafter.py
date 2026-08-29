"""Pluggable drafting backends. project_spec.md 2.6: for derivable gaps
"write it into the description, log the source spec fields." build.md
section 9: "Pin model names in config... A silent model change mid-build
will produce a variance bug that costs hours to find" — so
OpenAIDrafter's model name is always read from config.yaml, never
hardcoded here.

Whichever Drafter produces a candidate, guardrail.enforce() re-checks it
before it becomes a Proposal — this file has no authority to make an
edit stick.
"""
from __future__ import annotations

import json
import os
from typing import Protocol

from .guardrail import verified_specs
from .schemas import DraftedEdit, Gap, Product


class Drafter(Protocol):
    def draft_edit(self, product: Product, gap: Gap) -> DraftedEdit: ...

    def draft_evidence_request(self, product: Product, gap: Gap) -> str: ...


def _humanize(spec_line: str) -> str:
    key, _, value = spec_line.partition(":")
    key_h = key.strip().replace("_", " ")
    value_h = value.strip()
    article = "an" if value_h[:1].lower() in "aeiou" else "a"
    return f"{article} {value_h} {key_h}"


class MechanicalDrafter:
    """Deterministic, dependency-free, no network. build.md Phase 5:
    "everything must be replayable from cache with no live model calls."
    It only ever drafts from specs it has independently verified against
    the product — a claimed spec that doesn't actually exist yields no
    text, so it can't fabricate on its own (the guardrail's downgrade
    fires naturally in that case, same as it would for any drafter)."""

    def draft_edit(self, product: Product, gap: Gap) -> DraftedEdit:
        verified = verified_specs(product, gap.supporting_specs)
        if not verified:
            return DraftedEdit(new_text="", derived_from=[])
        clauses = ", ".join(_humanize(spec) for spec in verified)
        text = f"Built with {clauses}, addressing {gap.intent}."
        return DraftedEdit(new_text=text, derived_from=verified)

    def draft_evidence_request(self, product: Product, gap: Gap) -> str:
        return (
            f"Does {product.name} ({product.id}) address '{gap.intent}'? "
            "No current spec field supports this claim — provide a spec, "
            "certification, or test result before it can be added to the description."
        )


_DRAFT_EDIT_PROMPT = """Product: {name}
Existing description: {description}
Gap to address (a shopper intent this product never surfaces for): {intent}

You may ONLY use these verified spec facts, cited exactly as given: {supporting_specs}

Write one short additional sentence for the product description that addresses
the intent using only the facts above. Do not invent any claim not covered by
those facts. Respond with JSON only, no other text:
{{"new_text": "...", "derived_from": ["<one or more of the exact spec strings above>"]}}"""

_DRAFT_EVIDENCE_PROMPT = """Product: {name}
Gap to address (a shopper intent this product never surfaces for): {intent}

No spec field on this product supports this intent. Write one short, specific
evidence request a human reviewer could act on (e.g. what spec, certification,
or test result would need to be added). Respond with plain text only, one or
two sentences, no JSON."""


class OpenAIDrafter:
    """Real backend. Lazily imports `openai` inside _client() so its
    absence never breaks the mechanical default path or the test suite.
    Whatever it returns still passes through guardrail.enforce()
    unmodified — this class has no authority of its own."""

    def __init__(self, model: str, api_key: str | None = None) -> None:
        self.model = model
        self._api_key = api_key or os.environ.get("OPEN_AI_API_KEY")

    def _client(self):
        from openai import OpenAI

        if not self._api_key:
            raise RuntimeError("OPEN_AI_API_KEY not set; cannot use OpenAIDrafter")
        return OpenAI(api_key=self._api_key)

    def draft_edit(self, product: Product, gap: Gap) -> DraftedEdit:
        prompt = _DRAFT_EDIT_PROMPT.format(
            name=product.name,
            description=product.description,
            intent=gap.intent,
            supporting_specs=gap.supporting_specs,
        )
        response = self._client().chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content)
        return DraftedEdit(
            new_text=data.get("new_text", ""),
            derived_from=data.get("derived_from", []),
        )

    def draft_evidence_request(self, product: Product, gap: Gap) -> str:
        prompt = _DRAFT_EVIDENCE_PROMPT.format(name=product.name, intent=gap.intent)
        response = self._client().chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content.strip()


def get_drafter(config: dict) -> Drafter:
    kind = config.get("blue", {}).get("drafter", "mechanical")
    if kind == "openai":
        return OpenAIDrafter(model=config["blue"]["model"])
    return MechanicalDrafter()
