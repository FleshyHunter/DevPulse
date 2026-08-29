import json
import shutil
from pathlib import Path

from agents.blue.apply import apply_approved, apply_proposal
from agents.blue.schemas import Product, Proposal

FIXTURE_PRODUCTS = Path(__file__).resolve().parent.parent / "fixtures" / "products"

PRODUCT = Product(
    id="sku_001",
    name="Trail Runner Lite",
    price_sgd=189,
    specs={"weight_g": 210, "drop_mm": 6, "upper": "engineered mesh"},
    description="A lightweight trail shoe built for long runs.",
)

EDIT_PROPOSAL = Proposal(
    id="prop_001", gap_id="gap_001", product_id="sku_001", action="edit",
    new_text="Built with an engineered mesh upper for breathability.",
    derived_from=["upper: engineered mesh"], status="approved",
)


def test_apply_proposal_appends_text_and_edit_log_entry():
    updated = apply_proposal(EDIT_PROPOSAL, PRODUCT)
    assert updated.description == (
        "A lightweight trail shoe built for long runs. "
        "Built with an engineered mesh upper for breathability."
    )
    assert len(updated.edit_log) == 1
    entry = updated.edit_log[0]
    assert entry.added == EDIT_PROPOSAL.new_text
    assert entry.derived_from == ["upper: engineered mesh"]
    assert entry.proposal_id == "prop_001"


def _make_workspace(tmp_path) -> tuple[Path, Path]:
    products_dir = tmp_path / "products"
    shutil.copytree(FIXTURE_PRODUCTS, products_dir)
    proposals_dir = tmp_path / "proposals"
    proposals_dir.mkdir()
    return products_dir, proposals_dir


def _write_proposal(proposals_dir: Path, proposal: Proposal) -> None:
    (proposals_dir / f"{proposal.id}.json").write_text(proposal.model_dump_json(indent=2))


def test_apply_approved_updates_description_and_edit_log(tmp_path):
    products_dir, proposals_dir = _make_workspace(tmp_path)
    _write_proposal(proposals_dir, EDIT_PROPOSAL)

    applied = apply_approved(proposals_dir, products_dir, reindex_fn=lambda: "noop")

    assert applied == ["prop_001"]
    updated = Product.model_validate(json.loads((products_dir / "sku_001.json").read_text()))
    assert "engineered mesh upper for breathability" in updated.description
    assert len(updated.edit_log) == 1


def test_apply_approved_ignores_pending_proposals(tmp_path):
    products_dir, proposals_dir = _make_workspace(tmp_path)
    pending = EDIT_PROPOSAL.model_copy(update={"status": "pending"})
    _write_proposal(proposals_dir, pending)

    applied = apply_approved(proposals_dir, products_dir, reindex_fn=lambda: "noop")

    assert applied == []
    original = Product.model_validate(json.loads((products_dir / "sku_001.json").read_text()))
    assert original.edit_log == []


def test_apply_approved_ignores_evidence_request_even_if_marked_approved(tmp_path):
    products_dir, proposals_dir = _make_workspace(tmp_path)
    evidence = Proposal(
        id="prop_002", gap_id="gap_002", product_id="sku_001",
        action="evidence_request", request="need proof", status="approved",
    )
    _write_proposal(proposals_dir, evidence)

    applied = apply_approved(proposals_dir, products_dir, reindex_fn=lambda: "noop")

    assert applied == []


def test_apply_approved_calls_reindex_only_when_something_changed(tmp_path):
    products_dir, proposals_dir = _make_workspace(tmp_path)
    calls = []

    apply_approved(proposals_dir, products_dir, reindex_fn=lambda: calls.append(1))
    assert calls == []  # no proposals at all

    _write_proposal(proposals_dir, EDIT_PROPOSAL)
    apply_approved(proposals_dir, products_dir, reindex_fn=lambda: calls.append(1))
    assert calls == [1]
