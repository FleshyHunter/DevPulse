import json
from types import SimpleNamespace

from agents.blue.drafter import MechanicalDrafter, OpenAIDrafter
from agents.blue.schemas import Gap, Product

PRODUCT = Product(
    id="sku_001",
    name="Trail Runner Lite",
    price_sgd=189,
    specs={"weight_g": 210, "drop_mm": 6, "upper": "engineered mesh"},
    description="A lightweight trail shoe built for long runs.",
)

REAL_GAP = Gap(
    id="gap_001", product_id="sku_001", intent="humidity / breathability",
    class_="derivable", supporting_specs=["upper: engineered mesh"],
)

FABRICATED_GAP = Gap(
    id="gap_002", product_id="sku_001", intent="arch support",
    class_="derivable", supporting_specs=["arch_support: high"],
)


def test_mechanical_drafter_builds_text_from_real_specs():
    drafted = MechanicalDrafter().draft_edit(PRODUCT, REAL_GAP)
    assert "engineered mesh" in drafted.new_text
    assert drafted.derived_from == ["upper: engineered mesh"]


def test_mechanical_drafter_returns_empty_when_supporting_spec_is_absent():
    drafted = MechanicalDrafter().draft_edit(PRODUCT, FABRICATED_GAP)
    assert drafted.new_text == ""
    assert drafted.derived_from == []


def test_mechanical_drafter_evidence_request_mentions_intent_and_product():
    request = MechanicalDrafter().draft_evidence_request(PRODUCT, FABRICATED_GAP)
    assert PRODUCT.id in request
    assert FABRICATED_GAP.intent in request


def _fake_chat_completion(content: str):
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    return SimpleNamespace(choices=[choice])


def test_openai_drafter_parses_json_response(monkeypatch):
    drafter = OpenAIDrafter(model="gpt-4o-mini", api_key="fake-key-not-used")

    payload = json.dumps({
        "new_text": "Built with an engineered mesh upper for breathability.",
        "derived_from": ["upper: engineered mesh"],
    })

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["response_format"] == {"type": "json_object"}
            return _fake_chat_completion(payload)

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    monkeypatch.setattr(drafter, "_client", lambda: fake_client)

    drafted = drafter.draft_edit(PRODUCT, REAL_GAP)
    assert drafted.new_text == "Built with an engineered mesh upper for breathability."
    assert drafted.derived_from == ["upper: engineered mesh"]


def test_openai_drafter_evidence_request_returns_plain_text(monkeypatch):
    drafter = OpenAIDrafter(model="gpt-4o-mini", api_key="fake-key-not-used")

    class FakeCompletions:
        def create(self, **kwargs):
            assert "response_format" not in kwargs
            return _fake_chat_completion("  Please provide a certification for this claim.  ")

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    monkeypatch.setattr(drafter, "_client", lambda: fake_client)

    request = drafter.draft_evidence_request(PRODUCT, FABRICATED_GAP)
    assert request == "Please provide a certification for this claim."


def test_openai_drafter_raises_without_api_key(monkeypatch):
    monkeypatch.delenv("OPEN_AI_API_KEY", raising=False)
    drafter = OpenAIDrafter(model="gpt-4o-mini", api_key=None)
    try:
        drafter._client()
        assert False, "expected RuntimeError"
    except RuntimeError:
        pass
