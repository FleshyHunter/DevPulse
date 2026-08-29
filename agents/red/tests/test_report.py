from agents.red.classify import MechanicalClassifier
from agents.red.report import build_report
from agents.red.schemas import Persona, Product, SearchLogLine

PRODUCTS = {
    "sku_001": Product(
        id="sku_001", name="Trail Runner Lite", price_sgd=189,
        specs={"upper": "engineered mesh", "climate_rating": "humid"},
        description="A lightweight trail shoe.",
    ),
    "sku_002": Product(
        id="sku_002", name="City Cruiser", price_sgd=129,
        specs={"cushioning": "high"}, description="An everyday sneaker.",
    ),
    "sku_003": Product(
        id="sku_003", name="Marathon Pro", price_sgd=219,
        specs={"plate": "carbon"}, description="A race-day shoe.",
    ),
}

PERSONAS = {
    "var_001": Persona(
        id="var_001", seed_id="seed_01", origin="variant", set="seen",
        frozen_at="2026-08-29T12:00:00Z", stated_need="need",
        hard_constraints=[], soft_preferences=[], trade_offs_unresolved=[],
        context=["humid climate"], stress_axis="conflicting_constraints",
    ),
    "var_002": Persona(
        id="var_002", seed_id="seed_01", origin="variant", set="seen",
        frozen_at="2026-08-29T12:00:00Z", stated_need="need",
        hard_constraints=[], soft_preferences=[], trade_offs_unresolved=[],
        context=["cushioned"], stress_axis="conflicting_constraints",
    ),
}

LOG_LINES = [
    SearchLogLine(persona_id="var_001", set="seen", phase="before",
                  query="breathable shoe for humid weather",
                  returned=["sku_002"], never_returned=["sku_001", "sku_003"],
                  constraint_matches={}, chosen="sku_002", run=1),
    SearchLogLine(persona_id="var_002", set="seen", phase="before",
                  query="cushioned shoe", returned=["sku_003"], never_returned=["sku_001", "sku_002"],
                  constraint_matches={}, chosen="sku_003", run=1),
    SearchLogLine(persona_id="var_001", set="seen", phase="before",
                  query="humid climate running shoe",
                  returned=["sku_002", "sku_003"], never_returned=["sku_001"],
                  constraint_matches={}, chosen="sku_002", run=1),
]


def test_never_surfaced_is_binary_regardless_of_classifier():
    report = build_report(LOG_LINES, PRODUCTS, PERSONAS, "before", MechanicalClassifier())
    # sku_001 appears in zero returned lists across all three lines
    assert [n.product_id for n in report.never_surfaced] == ["sku_001"]
    assert set(report.never_surfaced[0].missed_intents) == {"humid climate", "cushioned"}


def test_gaps_include_a_derivable_and_an_evidence_required_case():
    report = build_report(LOG_LINES, PRODUCTS, PERSONAS, "before", MechanicalClassifier())
    by_intent = {gap.intent: gap for gap in report.gaps}

    assert by_intent["humid climate"].class_ == "derivable"
    assert by_intent["humid climate"].supporting_specs == ["climate_rating: humid"]

    assert by_intent["cushioned"].class_ == "evidence_required"
    assert by_intent["cushioned"].supporting_specs == []


def test_all_gaps_reference_the_globally_never_surfaced_product():
    report = build_report(LOG_LINES, PRODUCTS, PERSONAS, "before", MechanicalClassifier())
    assert all(gap.product_id == "sku_001" for gap in report.gaps)


def test_intent_clusters_count_and_examples():
    report = build_report(LOG_LINES, PRODUCTS, PERSONAS, "before", MechanicalClassifier())
    by_label = {c.label: c for c in report.intent_clusters}
    assert by_label["humid climate"].count == 2
    assert by_label["cushioned"].count == 1


def test_surfaced_but_lost_records_non_chosen_returned_product():
    report = build_report(LOG_LINES, PRODUCTS, PERSONAS, "before", MechanicalClassifier())
    assert len(report.surfaced_but_lost) == 1
    lost = report.surfaced_but_lost[0]
    assert lost.product_id == "sku_003"
    assert lost.lost_to == "sku_002"
    assert lost.winner_said == PRODUCTS["sku_002"].description


def test_report_phase_is_preserved():
    report = build_report(LOG_LINES, PRODUCTS, PERSONAS, "after", MechanicalClassifier())
    assert report.phase == "after"


def test_empty_log_produces_empty_report():
    report = build_report([], PRODUCTS, {}, "before", MechanicalClassifier())
    assert report.gaps == []
    assert report.never_surfaced == []
    assert report.intent_clusters == []
