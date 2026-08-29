"""The one file in agents/blue/ permitted to import agents.search — a
deliberate, documented exception. It's a test, not shipped runtime code,
standing in for Module C (RED) and Module E (dashboard), which don't
exist yet. It uses search's own public search(query, k) contract exactly
as build.md's interfaces table sanctions for any consumer:
"A | C | search(query, k) -> [product_id], HTTP or import."

This proves the project's actual thesis end to end: report -> triage ->
guardrail-passed edit -> approval -> apply -> reindex -> a previously
invisible product surfaces.
"""
import json
import shutil
from pathlib import Path

from agents.search.index import SearchIndex

from agents.blue.apply import apply_approved
from agents.blue.drafter import MechanicalDrafter
from agents.blue.schemas import Product, Report
from agents.blue.triage import run_triage

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_sku_001_before_after_search_delta(tmp_path):
    products_dir = tmp_path / "products"
    shutil.copytree(FIXTURES / "products", products_dir)
    proposals_dir = tmp_path / "proposals"
    proposals_dir.mkdir()

    # BEFORE — mirrors agents/search/tests/test_search.py::
    # test_never_returned_flags_products_with_no_lexical_overlap
    before = SearchIndex(products_dir=products_dir)
    assert "sku_001" in before.never_returned(["breathability in humid weather"], k=3)

    report = Report.model_validate(json.loads((FIXTURES / "report.json").read_text()))
    products = {}
    for path in products_dir.glob("*.json"):
        product = Product.model_validate(json.loads(path.read_text()))
        products[product.id] = product
    proposals = run_triage(report, products, MechanicalDrafter())

    edit = next(p for p in proposals if p.gap_id == "gap_001")
    assert edit.action == "edit"
    edit.status = "approved"  # simulates Module E flipping status
    (proposals_dir / f"{edit.id}.json").write_text(edit.model_dump_json(indent=2))

    applied = apply_approved(proposals_dir, products_dir, reindex_fn=lambda: "noop")
    assert applied == [edit.id]

    # AFTER — same query, same directory, re-read fresh from disk
    after = SearchIndex(products_dir=products_dir)
    assert "sku_001" in after.search("breathability in humid weather", k=3)
