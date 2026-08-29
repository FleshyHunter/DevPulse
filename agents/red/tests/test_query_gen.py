from types import SimpleNamespace

from agents.red.query_gen import MechanicalQueryGenerator, OpenAIQueryGenerator
from agents.red.schemas import Persona

PERSONA = Persona(
    id="var_001", seed_id="seed_01", origin="variant", set="seen",
    frozen_at="2026-08-29T12:00:00Z",
    stated_need="A running shoe for humid training.",
    hard_constraints=["budget <= 180 SGD"],
    soft_preferences=["prefers lighter"],
    trade_offs_unresolved=[],
    context=["humid climate"],
    stress_axis="conflicting_constraints",
)


def test_mechanical_query_generator_uses_only_persona_fields():
    query = MechanicalQueryGenerator().generate(PERSONA)
    assert "humid" in query.lower()
    assert "running shoe" in query.lower()


def test_mechanical_query_generator_never_mentions_catalog_ids():
    query = MechanicalQueryGenerator().generate(PERSONA)
    assert "sku_" not in query.lower()


def _fake_completion(content: str):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def test_openai_query_generator_returns_stripped_text(monkeypatch):
    generator = OpenAIQueryGenerator(model="gpt-4o-mini", api_key="fake-key")

    class FakeCompletions:
        def create(self, **kwargs):
            assert "response_format" not in kwargs
            return _fake_completion("  breathable shoe for humid runs under 180 sgd  ")

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    monkeypatch.setattr(generator, "_client", lambda: fake_client)

    assert generator.generate(PERSONA) == "breathable shoe for humid runs under 180 sgd"


def test_openai_query_generator_raises_without_api_key(monkeypatch):
    monkeypatch.delenv("OPEN_AI_API_KEY", raising=False)
    generator = OpenAIQueryGenerator(model="gpt-4o-mini", api_key=None)
    try:
        generator._client()
        assert False, "expected RuntimeError"
    except RuntimeError:
        pass
