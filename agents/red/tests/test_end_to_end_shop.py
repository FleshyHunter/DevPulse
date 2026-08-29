"""Real search, real fixture personas, offline query generator/classifier
(deterministic, no network — the automated-suite equivalent of build.md
Phase 2's "wire C to A's real search" integration moment). A separate,
non-automated CLI run (see the module summary) does the same thing with
real OpenAI calls in the loop.
"""
import json
from pathlib import Path

from agents.search.index import SearchIndex

from agents.red.classify import MechanicalClassifier
from agents.red.query_gen import MechanicalQueryGenerator
from agents.red.report import build_report
from agents.red.schemas import Persona
from agents.red.shopper import run_shop

RED_FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
SEARCH_FIXTURES = Path(__file__).resolve().parent.parent.parent / "search" / "fixtures" / "products"


def load_personas() -> list[Persona]:
    return [
        Persona.model_validate(json.loads(path.read_text()))
        for path in sorted((RED_FIXTURES / "personas").glob("*.json"))
    ]


def test_real_search_produces_a_structurally_valid_report():
    personas = load_personas()
    assert len(personas) == 8
    assert sum(p.set == "seen" for p in personas) == 6
    assert sum(p.set == "held_out" for p in personas) == 2

    index = SearchIndex(products_dir=SEARCH_FIXTURES)
    seen_personas = [p for p in personas if p.set == "seen"]
    log_lines = run_shop(seen_personas, index, MechanicalQueryGenerator(), phase="before")

    assert len(log_lines) == len(seen_personas)
    for line in log_lines:
        assert set(line.returned) | set(line.never_returned) == {p.id for p in index.products}

    personas_by_id = {p.id: p for p in personas}
    products_by_id = {p.id: p for p in index.products}
    report = build_report(log_lines, products_by_id, personas_by_id, "before", MechanicalClassifier())

    assert report.phase == "before"
    assert len(report.intent_clusters) >= 1
    # every gap must reference a real product and a class the contract allows
    for gap in report.gaps:
        assert gap.product_id in products_by_id
        assert gap.class_ in ("derivable", "evidence_required", "not_applicable")
