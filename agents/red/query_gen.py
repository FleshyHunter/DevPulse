"""build.md Module C task 1: "Persona -> natural-language query
generation." project_spec.md 2.4: "Takes a persona, issues a
natural-language query... Shops the public page content only."

Must draw only from the persona's own fields — never from product or
catalog data. project_spec.md 4's "Watch for" section names this trap
for persona SPAWNING ("Variants derived from the catalog... the adapter
finds nothing, and there is no before/after") and the same discipline
applies here: a query already shaped around the catalog's vocabulary
isn't probing for a gap, it's echoing one.
"""
from __future__ import annotations

import os
from typing import Protocol

from .schemas import Persona


class QueryGenerator(Protocol):
    def generate(self, persona: Persona) -> str: ...


class MechanicalQueryGenerator:
    """Deterministic, offline, no network — used by default in tests
    and as the config fallback if no API key is available. Concatenates
    the persona's own stated fields; not natural prose, but it's built
    from nothing but the persona, same discipline the real generator
    must follow."""

    def generate(self, persona: Persona) -> str:
        parts = [persona.stated_need, *persona.soft_preferences, *persona.context]
        constraint_text = " ".join(persona.hard_constraints)
        return " ".join(p for p in [*parts, constraint_text] if p).strip()


_PROMPT = """You are simulating a real online shopper searching a store's product
search box. Based ONLY on the shopper profile below, write ONE natural-language
search query they would type. You do not know what the store sells — do not
mention specific product names, brands, or catalog terms you weren't given.

Stated need: {stated_need}
Hard constraints: {hard_constraints}
Soft preferences: {soft_preferences}
Unresolved trade-offs: {trade_offs_unresolved}
Context: {context}

Respond with the query text only — no quotes, no explanation, one line."""


class OpenAIQueryGenerator:
    """Real backend. Lazily imports `openai` so its absence never breaks
    the mechanical default path or the test suite."""

    def __init__(self, model: str, api_key: str | None = None) -> None:
        self.model = model
        self._api_key = api_key or os.environ.get("OPEN_AI_API_KEY")

    def _client(self):
        from openai import OpenAI

        if not self._api_key:
            raise RuntimeError("OPEN_AI_API_KEY not set; cannot use OpenAIQueryGenerator")
        return OpenAI(api_key=self._api_key)

    def generate(self, persona: Persona) -> str:
        prompt = _PROMPT.format(
            stated_need=persona.stated_need,
            hard_constraints=persona.hard_constraints,
            soft_preferences=persona.soft_preferences,
            trade_offs_unresolved=persona.trade_offs_unresolved,
            context=persona.context,
        )
        response = self._client().chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content.strip()


def get_query_generator(config: dict) -> QueryGenerator:
    kind = config.get("red", {}).get("query_generator", "mechanical")
    if kind == "openai":
        return OpenAIQueryGenerator(model=config["red"]["model"])
    return MechanicalQueryGenerator()
