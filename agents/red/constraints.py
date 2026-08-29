"""build.md Module C task 3: "Constraint checking against specs —
mechanical, not model-judged, wherever possible." project_spec.md 3
Measurement: "Constraint match rate — do returned products satisfy the
stated hard constraints, checked against specs rather than model
opinion."

A hard_constraint that can't be mechanically parsed is simply not
checked — excluded from consideration, never guessed at by an LLM. A
product only fails a constraint check when a parseable constraint
explicitly says so.
"""
from __future__ import annotations

import re

from .schemas import Product

_COMPARATORS = {
    "<=": lambda actual, expected: actual <= expected,
    ">=": lambda actual, expected: actual >= expected,
    "<": lambda actual, expected: actual < expected,
    ">": lambda actual, expected: actual > expected,
    "=": lambda actual, expected: actual == expected,
}
_OP_PATTERN = r"(<=|>=|<|>|=)"

_BUDGET_RE = re.compile(rf"budget\s*{_OP_PATTERN}\s*(\d+(?:\.\d+)?)", re.I)
_WEIGHT_RE = re.compile(rf"weight\s*{_OP_PATTERN}\s*(\d+(?:\.\d+)?)\s*g?", re.I)


def check_constraint(constraint: str, product: Product) -> bool | None:
    """True/False if mechanically checkable against this product; None
    if the constraint text isn't a pattern this module recognizes."""
    if match := _BUDGET_RE.search(constraint):
        op, value = match.group(1), float(match.group(2))
        return _COMPARATORS[op](product.price_sgd, value)

    if match := _WEIGHT_RE.search(constraint):
        op, value = match.group(1), float(match.group(2))
        weight = product.specs.get("weight_g")
        if weight is None:
            return None
        return _COMPARATORS[op](float(weight), value)

    return None


def satisfies_all(hard_constraints: list[str], product: Product) -> bool:
    """A product passes only if no parseable constraint explicitly fails.
    Unparseable constraints are excluded, not treated as automatic passes
    or failures."""
    for constraint in hard_constraints:
        if check_constraint(constraint, product) is False:
            return False
    return True


def constraint_matches(hard_constraints: list[str], products: list[Product]) -> dict[str, bool]:
    return {product.id: satisfies_all(hard_constraints, product) for product in products}
