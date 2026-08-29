from agents.blue.guardrail import enforce, spec_actually_supports, text_reflects_specs, verified_specs
from agents.blue.schemas import DraftedEdit, Gap, Product

PRODUCT = Product(
    id="sku_001",
    name="Trail Runner Lite",
    price_sgd=189,
    specs={"weight_g": 210, "drop_mm": 6, "upper": "engineered mesh"},
    description="A lightweight trail shoe built for long runs.",
)

GAP = Gap(
    id="gap_001",
    product_id="sku_001",
    intent="humidity / breathability",
    class_="derivable",
    supporting_specs=["upper: engineered mesh"],
)


def test_spec_actually_supports_accepts_real_matching_spec():
    assert spec_actually_supports(PRODUCT, "upper: engineered mesh") == "upper: engineered mesh"


def test_spec_actually_supports_rejects_absent_key():
    assert spec_actually_supports(PRODUCT, "arch_support: high") is None


def test_spec_actually_supports_rejects_mismatched_value():
    assert spec_actually_supports(PRODUCT, "upper: knit") is None


def test_verified_specs_filters_to_only_real_matches():
    claimed = ["upper: engineered mesh", "arch_support: high", "weight_g: 210"]
    assert verified_specs(PRODUCT, claimed) == ["upper: engineered mesh", "weight_g: 210"]


def test_text_reflects_specs_requires_value_tokens_present():
    verified = ["upper: engineered mesh"]
    assert text_reflects_specs("Built with an engineered mesh upper.", verified) is True
    assert text_reflects_specs("Now with built-in GPS tracking!", verified) is False


def test_text_reflects_specs_false_when_no_text_or_no_verified():
    assert text_reflects_specs(None, ["upper: engineered mesh"]) is False
    assert text_reflects_specs("some text", []) is False


def test_enforce_keeps_edit_when_derivation_is_real():
    drafted = DraftedEdit(
        new_text="Built with an engineered mesh upper for breathability.",
        derived_from=["upper: engineered mesh"],
    )
    result = enforce(GAP, PRODUCT, drafted)
    assert result.action == "edit"
    assert result.downgraded is False
    assert result.new_text == drafted.new_text
    assert result.derived_from == ["upper: engineered mesh"]
    assert result.request is None


def test_enforce_downgrades_when_claimed_spec_is_absent():
    drafted = DraftedEdit(
        new_text="Designed with arch support for plantar fasciitis relief.",
        derived_from=["arch_support: high"],  # PRODUCT has no such spec
    )
    result = enforce(GAP, PRODUCT, drafted)
    assert result.action == "evidence_request"
    assert result.downgraded is True
    assert result.new_text is None
    assert result.derived_from == []
    assert result.request is not None


def test_enforce_downgrades_fabricated_text_even_with_real_derived_from():
    """The headline guardrail test: the drafter cites a REAL, verifiable
    spec, but the drafted text doesn't actually incorporate it — it talks
    about something else entirely. This must still be caught mechanically,
    proving enforcement doesn't just trust whatever derived_from a drafter
    (or an LLM) claims."""
    drafted = DraftedEdit(
        new_text="Now with built-in GPS tracking and a companion app!",
        derived_from=["upper: engineered mesh"],  # real spec, but unrelated to the text
    )
    result = enforce(GAP, PRODUCT, drafted)
    assert result.action == "evidence_request"
    assert result.downgraded is True
    assert result.new_text is None


def test_enforce_downgrades_empty_draft():
    drafted = DraftedEdit(new_text="", derived_from=[])
    result = enforce(GAP, PRODUCT, drafted)
    assert result.action == "evidence_request"
    assert result.downgraded is True
