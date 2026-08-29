import json
from pathlib import Path

from agents.blue.drafter import MechanicalDrafter
from agents.blue.schemas import Product, Proposal, Report
from agents.blue.triage import run_triage

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def load_fixture_report() -> Report:
    return Report.model_validate(json.loads((FIXTURES / "report.json").read_text()))


def load_fixture_products() -> dict[str, Product]:
    products = {}
    for path in (FIXTURES / "products").glob("*.json"):
        product = Product.model_validate(json.loads(path.read_text()))
        products[product.id] = product
    return products


def run() -> list[Proposal]:
    return run_triage(load_fixture_report(), load_fixture_products(), MechanicalDrafter())


def test_run_triage_produces_one_proposal_per_gap():
    proposals = run()
    assert len(proposals) == 4
    assert {p.gap_id for p in proposals} == {"gap_001", "gap_002", "gap_003", "gap_004"}


def test_run_triage_derivable_gap_with_real_spec_yields_edit_action():
    proposal = next(p for p in run() if p.gap_id == "gap_001")
    assert proposal.action == "edit"
    assert proposal.product_id == "sku_001"
    assert "engineered mesh" in proposal.new_text
    assert proposal.derived_from == ["upper: engineered mesh"]


def test_run_triage_derivable_gap_with_fabricated_spec_yields_evidence_request():
    proposal = next(p for p in run() if p.gap_id == "gap_002")
    assert proposal.action == "evidence_request"
    assert proposal.new_text is None
    assert proposal.request is not None


def test_run_triage_evidence_required_gap_yields_evidence_request_action():
    proposal = next(p for p in run() if p.gap_id == "gap_003")
    assert proposal.action == "evidence_request"
    assert proposal.product_id == "sku_005"
    assert proposal.request is not None
    assert proposal.new_text is None


def test_run_triage_not_applicable_gap_yields_no_action():
    proposal = next(p for p in run() if p.gap_id == "gap_004")
    assert proposal.action == "no_action"
    assert proposal.new_text is None
    assert proposal.request is None


def test_run_triage_all_proposals_start_pending():
    assert all(p.status == "pending" for p in run())


def test_run_triage_does_not_reissue_already_reviewed_proposal():
    report = load_fixture_report()
    products = load_fixture_products()
    drafter = MechanicalDrafter()

    first_pass = run_triage(report, products, drafter)
    gap_001_proposal = next(p for p in first_pass if p.gap_id == "gap_001")
    gap_001_proposal.status = "approved"
    existing = {p.gap_id: p for p in first_pass}
    existing["gap_001"] = gap_001_proposal

    second_pass = run_triage(report, products, drafter, existing)
    reissued = next(p for p in second_pass if p.gap_id == "gap_001")
    assert reissued is gap_001_proposal
    assert reissued.status == "approved"
