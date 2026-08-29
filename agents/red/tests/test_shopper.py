import json
from pathlib import Path

from agents.search.index import SearchIndex

from agents.red.schemas import Persona
from agents.red.shopper import append_log, load_log, run_shop, shop_one

SEARCH_FIXTURES = Path(__file__).resolve().parent.parent.parent / "search" / "fixtures" / "products"

PERSONA = Persona(
    id="var_001", seed_id="seed_01", origin="variant", set="seen",
    frozen_at="2026-08-29T12:00:00Z",
    stated_need="A running shoe for humid training.",
    hard_constraints=["budget <= 150 SGD"],
    soft_preferences=[],
    trade_offs_unresolved=[],
    context=["humid climate"],
    stress_axis="conflicting_constraints",
)


class FixedQueryGenerator:
    def __init__(self, query: str):
        self.query = query

    def generate(self, persona):
        return self.query


def make_index() -> SearchIndex:
    return SearchIndex(products_dir=SEARCH_FIXTURES)


def test_shop_one_returns_ranked_results_and_never_returned_complement():
    index = make_index()
    line = shop_one(PERSONA, "waterproof trail shoe", index, phase="before", k=3)
    assert set(line.returned) | set(line.never_returned) == {p.id for p in index.products}
    assert set(line.returned) & set(line.never_returned) == set()


def test_shop_one_constraint_matches_only_covers_returned_products():
    index = make_index()
    line = shop_one(PERSONA, "waterproof trail shoe", index, phase="before", k=3)
    assert set(line.constraint_matches.keys()) == set(line.returned)


def test_shop_one_chosen_prefers_constraint_satisfying_product_over_a_higher_ranked_failure():
    index = make_index()
    # query "shoe" ranks sku_001 (189 SGD) top, but a generous budget makes
    # every returned product satisfy — chosen should still be the top-ranked one.
    generous = PERSONA.model_copy(update={"hard_constraints": ["budget <= 500 SGD"]})
    line = shop_one(generous, "shoe", index, phase="before", k=6)
    assert line.chosen == line.returned[0]
    assert line.constraint_matches[line.chosen] is True


def test_shop_one_chosen_settles_for_top_result_when_nothing_satisfies_constraints():
    index = make_index()
    # query "shoe" only ever returns sku_001/sku_005/sku_003, all priced
    # above this persona's 150 SGD cap — nobody satisfies, so the shopper
    # still settles for the top-ranked result rather than walking away.
    line = shop_one(PERSONA, "shoe", index, phase="before", k=6)
    assert all(v is False for v in line.constraint_matches.values())
    assert line.chosen == line.returned[0]


def test_shop_one_no_results_yields_none_chosen():
    index = make_index()
    line = shop_one(PERSONA, "zzz nonexistent gibberish query zzz", index, phase="before", k=3)
    assert line.returned == []
    assert line.chosen is None


def test_run_shop_produces_one_line_per_persona():
    index = make_index()
    personas = [PERSONA]
    lines = run_shop(personas, index, FixedQueryGenerator("waterproof trail shoe"), phase="before")
    assert len(lines) == 1
    assert lines[0].query == "waterproof trail shoe"


def test_append_and_load_log_roundtrip(tmp_path):
    index = make_index()
    lines = run_shop([PERSONA], index, FixedQueryGenerator("waterproof trail shoe"), phase="before")
    log_path = tmp_path / "before.jsonl"

    append_log(lines, log_path)
    loaded = load_log(log_path)

    assert len(loaded) == 1
    assert loaded[0].persona_id == "var_001"
    assert loaded[0].query == "waterproof trail shoe"


def test_append_log_appends_not_overwrites(tmp_path):
    index = make_index()
    log_path = tmp_path / "before.jsonl"
    append_log(run_shop([PERSONA], index, FixedQueryGenerator("query one"), phase="before"), log_path)
    append_log(run_shop([PERSONA], index, FixedQueryGenerator("query two"), phase="before"), log_path)

    loaded = load_log(log_path)
    assert [line.query for line in loaded] == ["query one", "query two"]


def test_load_log_missing_file_returns_empty_list(tmp_path):
    assert load_log(tmp_path / "does_not_exist.jsonl") == []
