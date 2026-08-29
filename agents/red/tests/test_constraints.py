from agents.red.constraints import check_constraint, constraint_matches, satisfies_all
from agents.red.schemas import Product

CHEAP = Product(id="sku_a", name="Cheap", price_sgd=99, specs={"weight_g": 300}, description="")
EXPENSIVE = Product(id="sku_b", name="Expensive", price_sgd=250, specs={"weight_g": 180}, description="")
NO_WEIGHT = Product(id="sku_c", name="Unknown weight", price_sgd=150, specs={}, description="")


def test_check_constraint_budget_le():
    assert check_constraint("budget <= 200 SGD", CHEAP) is True
    assert check_constraint("budget <= 200 SGD", EXPENSIVE) is False


def test_check_constraint_budget_ge():
    assert check_constraint("budget >= 200 SGD", EXPENSIVE) is True
    assert check_constraint("budget >= 200 SGD", CHEAP) is False


def test_check_constraint_weight():
    assert check_constraint("weight <= 250g", EXPENSIVE) is True
    assert check_constraint("weight <= 250g", CHEAP) is False


def test_check_constraint_weight_absent_spec_is_unparseable_result():
    assert check_constraint("weight <= 250g", NO_WEIGHT) is None


def test_check_constraint_unrecognized_pattern_returns_none():
    assert check_constraint("must be vegan leather", CHEAP) is None


def test_satisfies_all_true_when_all_checkable_constraints_pass():
    assert satisfies_all(["budget <= 200 SGD"], CHEAP) is True


def test_satisfies_all_false_when_any_checkable_constraint_fails():
    assert satisfies_all(["budget <= 200 SGD", "weight <= 250g"], CHEAP) is False


def test_satisfies_all_true_when_constraint_unparseable():
    # unparseable constraints are excluded, not treated as failures
    assert satisfies_all(["must be vegan leather"], CHEAP) is True


def test_constraint_matches_builds_dict_per_product():
    matches = constraint_matches(["budget <= 200 SGD"], [CHEAP, EXPENSIVE])
    assert matches == {"sku_a": True, "sku_b": False}
