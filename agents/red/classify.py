"""build.md Module C task 5, "Report builder — cluster intents, aggregate
never-surfaced, classify gaps into the three classes." project_spec.md
2.5: gaps sort into derivable / evidence_required / not_applicable.

Unlike agents/blue/guardrail.py, nothing here needs to mechanically
re-verify its own output. BLUE already does that independently before
acting on any gap (agents/blue/guardrail.py: "Nothing here trusts
gap.supporting_specs... as fact"). RED's classification is a good-faith
first-pass signal for the report, not the enforcement point — that
separation of concerns is why this module can lean on real LLM judgment
for clustering/classification without duplicating BLUE's guardrail.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Literal, Protocol

from agents.search.keywords import extract_keywords

from .schemas import IntentCluster, Persona, Product, SearchLogLine


@dataclass
class ClusteredIntent:
    cluster: IntentCluster
    line_indices: list[int]  # indices into the log_lines list passed to cluster_intents


@dataclass
class GapClassification:
    class_: Literal["derivable", "evidence_required", "not_applicable"]
    supporting_specs: list[str]


class Classifier(Protocol):
    def cluster_intents(
        self, log_lines: list[SearchLogLine], personas: dict[str, Persona]
    ) -> list[ClusteredIntent]: ...

    def classify_gap(
        self, product: Product, intent: str, example_queries: list[str]
    ) -> GapClassification: ...


def _mechanical_label(log_line: SearchLogLine, persona: Persona | None) -> str:
    if persona and persona.context:
        return persona.context[0]
    keywords = extract_keywords(log_line.query)
    return keywords[0] if keywords else "general"


class MechanicalClassifier:
    """Deterministic, offline, no network — build.md Phase 5's "no live
    calls" path and what tests use by default. Clusters by the querying
    persona's own first context tag (falling back to the query's first
    keyword), and can only ever emit "derivable" or "evidence_required"
    — telling "not_applicable" apart from a genuine gap requires
    judgment this simple token-overlap heuristic doesn't have. That's a
    known, documented limitation of the offline path, not a correctness
    bug: a real run should use OpenAIClassifier for that distinction."""

    def cluster_intents(
        self, log_lines: list[SearchLogLine], personas: dict[str, Persona]
    ) -> list[ClusteredIntent]:
        groups: dict[str, list[int]] = {}
        for i, line in enumerate(log_lines):
            label = _mechanical_label(line, personas.get(line.persona_id))
            groups.setdefault(label, []).append(i)

        return [
            ClusteredIntent(
                cluster=IntentCluster(
                    label=label,
                    count=len(indices),
                    example_queries=[log_lines[i].query for i in indices][:3],
                ),
                line_indices=indices,
            )
            for label, indices in groups.items()
        ]

    def classify_gap(self, product: Product, intent: str, example_queries: list[str]) -> GapClassification:
        intent_tokens = set(extract_keywords(intent))
        for key, value in product.specs.items():
            spec_tokens = set(extract_keywords(f"{key} {value}"))
            if intent_tokens & spec_tokens:
                return GapClassification(class_="derivable", supporting_specs=[f"{key}: {value}"])
        return GapClassification(class_="evidence_required", supporting_specs=[])


_CLUSTER_PROMPT = """Group these {n} shopper search queries into intent clusters —
queries asking for fundamentally the same underlying need should share a
cluster even if worded differently. Use short, human-readable labels (e.g.
"humidity / breathability", "arch support for plantar fasciitis").

Queries:
{numbered_queries}

Respond with JSON only, no other text:
{{"clusters": [{{"label": "...", "query_indices": [0, 3]}}]}}
Every query index 0..{max_index} must appear in exactly one cluster."""

_GAP_PROMPT = """Product: {name}
Description: {description}
Specs: {specs}

Shopper intent this product never surfaced for: "{intent}"
Example queries that expressed this intent: {example_queries}

Classify this gap:
- "derivable": the specs above already support this intent, it's just missing from the description
- "evidence_required": plausible, but nothing in the specs supports it
- "not_applicable": this product genuinely does not fit this intent — a product fact, not a content gap

Respond with JSON only, no other text:
{{"class": "derivable|evidence_required|not_applicable", "supporting_specs": ["key: value", ...]}}
supporting_specs must cite only fields that literally appear in Specs above; empty list if none apply."""


class OpenAIClassifier:
    """Real backend. Lazily imports `openai` so its absence never breaks
    the mechanical default path or the test suite. classify_gap's output
    is a candidate for the report only — BLUE re-verifies independently
    before ever acting on it, so a bad classification here costs report
    quality, not correctness of what actually gets written to a product."""

    def __init__(self, model: str, api_key: str | None = None) -> None:
        self.model = model
        self._api_key = api_key or os.environ.get("OPEN_AI_API_KEY")

    def _client(self):
        from openai import OpenAI

        if not self._api_key:
            raise RuntimeError("OPEN_AI_API_KEY not set; cannot use OpenAIClassifier")
        return OpenAI(api_key=self._api_key)

    def cluster_intents(
        self, log_lines: list[SearchLogLine], personas: dict[str, Persona]
    ) -> list[ClusteredIntent]:
        if not log_lines:
            return []

        numbered = "\n".join(f"{i}: {line.query}" for i, line in enumerate(log_lines))
        prompt = _CLUSTER_PROMPT.format(
            n=len(log_lines), numbered_queries=numbered, max_index=len(log_lines) - 1
        )
        response = self._client().chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content)

        clustered: list[ClusteredIntent] = []
        for raw_cluster in data.get("clusters", []):
            indices = [i for i in raw_cluster.get("query_indices", []) if 0 <= i < len(log_lines)]
            if not indices:
                continue
            cluster = IntentCluster(
                label=raw_cluster["label"],
                count=len(indices),
                example_queries=[log_lines[i].query for i in indices][:3],
            )
            clustered.append(ClusteredIntent(cluster=cluster, line_indices=indices))
        return clustered

    def classify_gap(self, product: Product, intent: str, example_queries: list[str]) -> GapClassification:
        prompt = _GAP_PROMPT.format(
            name=product.name,
            description=product.description,
            specs=dict(product.specs),
            intent=intent,
            example_queries=example_queries,
        )
        response = self._client().chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
        )
        data = json.loads(response.choices[0].message.content)
        return GapClassification(
            class_=data.get("class", "evidence_required"),
            supporting_specs=data.get("supporting_specs", []),
        )


def get_classifier(config: dict) -> Classifier:
    kind = config.get("red", {}).get("classifier", "mechanical")
    if kind == "openai":
        return OpenAIClassifier(model=config["red"]["model"])
    return MechanicalClassifier()
