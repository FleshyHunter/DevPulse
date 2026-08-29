from pathlib import Path

from agents.search.index import SearchIndex, searchable_text
from agents.search.keywords import extract_constraints, extract_keywords

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "products"


def make_index() -> SearchIndex:
    return SearchIndex(products_dir=FIXTURES)


def test_extract_keywords_drops_stopwords_and_numbers():
    keywords = extract_keywords("I need a waterproof shoe under 150 dollars")
    assert "waterproof" in keywords
    assert "shoe" in keywords
    assert "150" not in keywords
    assert "a" not in keywords
    assert "need" not in keywords


def test_extract_constraints_parses_budget():
    assert extract_constraints("something under 150 sgd")["max_price_sgd"] == 150.0
    assert extract_constraints("budget of 200")["max_price_sgd"] == 200.0
    assert extract_constraints("at least 100")["min_price_sgd"] == 100.0


def test_extract_constraints_parses_weight_unit():
    constraints = extract_constraints("looking for something under 250g")
    assert constraints["max_weight_g"] == 250.0


def test_search_returns_ranked_product_ids():
    index = make_index()
    results = index.search("waterproof trail shoe for muddy terrain", k=3)
    assert isinstance(results, list)
    assert all(isinstance(r, str) for r in results)
    assert results[0] == "sku_005"  # Trail Guard Waterproof


def test_search_finds_lexical_match_over_irrelevant_products():
    index = make_index()
    results = index.search("carbon plate marathon racing shoe", k=2)
    assert "sku_003" in results  # Marathon Pro


def test_search_empty_query_returns_no_crash():
    index = make_index()
    results = index.search("", k=5)
    assert results == []


def test_searchable_text_excludes_specs():
    # project_spec.md 2.3: search must match against the description, not
    # the raw spec fields — otherwise every product is discoverable via
    # its specs before Blue ever edits anything, and there's no
    # before/after delta to measure (build.md's "search too good already"
    # failure mode).
    index = make_index()
    product = next(p for p in index.products if p.id == "sku_001")
    text = searchable_text(product).lower()
    assert "engineered" not in text
    assert "mesh" not in text


def test_never_returned_flags_products_with_no_lexical_overlap():
    index = make_index()
    # no fixture description contains any of these words, so every
    # product should be flagged as never surfaced for this query — this
    # is exactly the kind of gap a derivable proposal (build.md 3.5)
    # would later fix by writing spec-backed text into the description.
    missed = index.never_returned(["breathability in humid weather"], k=3)
    assert set(missed) == {p.id for p in index.products}


def test_search_detailed_reports_keywords_and_constraints():
    index = make_index()
    response = index.search_detailed("lightweight shoe under 150 sgd", k=3)
    assert "lightweight" in response.keywords
    assert response.constraints.get("max_price_sgd") == 150.0
    assert len(response.results) <= 3
