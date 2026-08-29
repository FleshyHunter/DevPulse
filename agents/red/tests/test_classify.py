import json
from types import SimpleNamespace

from agents.red.classify import MechanicalClassifier, OpenAIClassifier
from agents.red.schemas import Persona, Product, SearchLogLine

PRODUCT = Product(
    id="sku_001", name="Trail Runner Lite", price_sgd=189,
    specs={"weight_g": 210, "upper": "engineered mesh"},
    description="A lightweight trail shoe built for long runs.",
)

PERSONA = Persona(
    id="var_001", seed_id="seed_01", origin="variant", set="seen",
    frozen_at="2026-08-29T12:00:00Z", stated_need="need",
    hard_constraints=[], soft_preferences=[], trade_offs_unresolved=[],
    context=["humid climate"], stress_axis="conflicting_constraints",
)

LOG_LINES = [
    SearchLogLine(persona_id="var_001", set="seen", phase="before",
                  query="breathable shoe for humid weather", returned=[], never_returned=["sku_001"],
                  constraint_matches={}, chosen=None, run=1),
]


def test_mechanical_classifier_clusters_by_persona_context():
    clusters = MechanicalClassifier().cluster_intents(LOG_LINES, {"var_001": PERSONA})
    assert len(clusters) == 1
    assert clusters[0].cluster.label == "humid climate"
    assert clusters[0].cluster.count == 1
    assert clusters[0].line_indices == [0]


def test_mechanical_classifier_falls_back_to_query_keyword_without_persona():
    clusters = MechanicalClassifier().cluster_intents(LOG_LINES, {})
    assert clusters[0].cluster.label != ""


def test_mechanical_classifier_classify_gap_derivable_on_token_overlap():
    result = MechanicalClassifier().classify_gap(PRODUCT, "engineered mesh breathability", [])
    assert result.class_ == "derivable"
    assert result.supporting_specs == ["upper: engineered mesh"]


def test_mechanical_classifier_classify_gap_evidence_required_without_overlap():
    result = MechanicalClassifier().classify_gap(PRODUCT, "vegan certified materials", [])
    assert result.class_ == "evidence_required"
    assert result.supporting_specs == []


def _fake_completion(content: str):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def test_openai_classifier_cluster_intents_parses_json(monkeypatch):
    classifier = OpenAIClassifier(model="gpt-4o-mini", api_key="fake-key")
    payload = json.dumps({"clusters": [{"label": "humidity / breathability", "query_indices": [0]}]})

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["response_format"] == {"type": "json_object"}
            return _fake_completion(payload)

    monkeypatch.setattr(classifier, "_client", lambda: SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions())))

    clusters = classifier.cluster_intents(LOG_LINES, {"var_001": PERSONA})
    assert len(clusters) == 1
    assert clusters[0].cluster.label == "humidity / breathability"
    assert clusters[0].line_indices == [0]


def test_openai_classifier_classify_gap_parses_json(monkeypatch):
    classifier = OpenAIClassifier(model="gpt-4o-mini", api_key="fake-key")
    payload = json.dumps({"class": "derivable", "supporting_specs": ["upper: engineered mesh"]})

    class FakeCompletions:
        def create(self, **kwargs):
            return _fake_completion(payload)

    monkeypatch.setattr(classifier, "_client", lambda: SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions())))

    result = classifier.classify_gap(PRODUCT, "humidity / breathability", ["breathable shoe for humid weather"])
    assert result.class_ == "derivable"
    assert result.supporting_specs == ["upper: engineered mesh"]


def test_openai_classifier_cluster_intents_empty_log_returns_empty():
    classifier = OpenAIClassifier(model="gpt-4o-mini", api_key="fake-key")
    assert classifier.cluster_intents([], {}) == []
