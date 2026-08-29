"""build.md Module C task 5 — the report builder. project_spec.md 2.5:
"Must read as a standalone document for a human who never sees the
adapter." project_spec.md 3: "Primary: Products never returned to
anyone. Binary, visible, no judgement call."

That last line matters for how this is built: never_surfaced membership
is pure log aggregation (a product either appears in some returned list
or it doesn't) and never goes through the classifier. Only the *gaps*
list — the actionability judgment BLUE consumes — uses the classifier,
and that judgment doesn't feed back into who counts as never-surfaced.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from .classify import Classifier
from .schemas import Gap, NeverSurfaced, Persona, Product, Report, SearchLogLine, SurfacedButLost


def _never_surfaced_ids(log_lines: list[SearchLogLine], all_product_ids: set[str]) -> set[str]:
    """The primary metric: zero appearances in any returned list for
    this phase's log. Binary, no judgement call — computed before the
    classifier ever runs."""
    globally_returned = {pid for line in log_lines for pid in line.returned}
    return all_product_ids - globally_returned


def _surfaced_but_lost(log_lines: list[SearchLogLine], products: dict[str, Product]) -> list[SurfacedButLost]:
    seen: set[str] = set()
    results: list[SurfacedButLost] = []
    for line in log_lines:
        if not line.chosen or len(line.returned) < 2:
            continue
        for product_id in line.returned:
            if product_id == line.chosen or product_id in seen:
                continue
            seen.add(product_id)
            winner = products.get(line.chosen)
            results.append(SurfacedButLost(
                product_id=product_id,
                lost_to=line.chosen,
                winner_said=winner.description if winner else "",
            ))
    return results


def build_report(
    log_lines: list[SearchLogLine],
    products: dict[str, Product],
    personas: dict[str, Persona],
    phase: Literal["before", "after"],
    classifier: Classifier,
) -> Report:
    all_product_ids = set(products.keys())
    never_surfaced_ids = _never_surfaced_ids(log_lines, all_product_ids)

    clustered = classifier.cluster_intents(log_lines, personas)
    intent_clusters = [c.cluster for c in clustered]

    missed_intents_by_product: dict[str, list[str]] = {pid: [] for pid in never_surfaced_ids}
    gaps: list[Gap] = []
    gap_n = 0

    for clustered_intent in clustered:
        label = clustered_intent.cluster.label
        lines = [log_lines[i] for i in clustered_intent.line_indices]

        # never returned for EVERY query under this intent, AND globally
        # never-surfaced (a product returned under a different intent's
        # query doesn't belong here even if this intent missed it)
        candidates = set.intersection(*(set(line.never_returned) for line in lines))
        candidates &= never_surfaced_ids

        for product_id in sorted(candidates):
            missed_intents_by_product[product_id].append(label)
            gap_n += 1
            result = classifier.classify_gap(
                products[product_id], label, clustered_intent.cluster.example_queries
            )
            gaps.append(Gap(
                id=f"gap_{gap_n:03d}",
                product_id=product_id,
                intent=label,
                class_=result.class_,
                supporting_specs=result.supporting_specs,
            ))

    never_surfaced = [
        NeverSurfaced(product_id=pid, missed_intents=intents)
        for pid, intents in missed_intents_by_product.items()
        if intents
    ]

    return Report(
        generated_at=datetime.now(timezone.utc).isoformat(),
        phase=phase,
        intent_clusters=intent_clusters,
        never_surfaced=never_surfaced,
        surfaced_but_lost=_surfaced_but_lost(log_lines, products),
        gaps=gaps,
    )
