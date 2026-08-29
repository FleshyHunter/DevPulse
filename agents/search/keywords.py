"""Breaks a natural-language shopper query into search keywords and
mechanical constraints.

Deliberately boring: regex + a stopword list, no NLP framework. Per
build.md ("Do not over-engineer it") and project_spec.md 2.3.
"""
from __future__ import annotations

import re

# Small, hand-picked — not a full stopword corpus. Extend as real queries
# from RED's persona shoppers surface gaps.
STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "i", "me", "my", "you", "your", "it", "its", "we", "us", "our",
    "for", "of", "in", "on", "at", "to", "with", "and", "or", "but",
    "not", "no", "do", "does", "did", "have", "has", "had", "as",
    "this", "that", "these", "those", "want", "need", "looking",
    "something", "some", "any", "im", "i'm", "would", "like", "please",
    "can", "could", "should", "will", "just", "get", "find", "show",
    # constraint syntax — captured structurally by extract_constraints(),
    # not useful as lexical match content
    "under", "over", "below", "above", "least", "most", "than", "budget",
    "sgd", "usd", "dollar", "dollars",
}

# unit -> canonical spec-field-ish name, used to build structured
# constraints out of numbers embedded in the query.
_UNIT_MAP = {
    "g": "weight_g", "gram": "weight_g", "grams": "weight_g",
    "gsm": "weight_g",
    "mm": "drop_mm",
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9']+")

_BUDGET_PATTERNS = [
    # "under $200", "below 200 sgd", "budget of 150", "<= 200", "max 200"
    re.compile(r"(?:under|below|less than|max(?:imum)?|budget(?: of)?|<=?)\s*\$?\s*(\d+(?:\.\d+)?)", re.I),
]

_MIN_BUDGET_PATTERNS = [
    re.compile(r"(?:over|above|at least|min(?:imum)?|>=?)\s*\$?\s*(\d+(?:\.\d+)?)", re.I),
]

_UNIT_QUANTITY_RE = re.compile(
    r"(under|below|less than|max(?:imum)?|<=?)\s*(\d+(?:\.\d+)?)\s*(g|gram|grams|gsm|mm)\b",
    re.I,
)


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


def extract_keywords(query: str) -> list[str]:
    """Query -> ordered, de-duplicated list of meaningful keywords.

    Strips stopwords and pure numbers (numbers are handled separately by
    extract_constraints so they don't dilute the lexical match).
    """
    seen: set[str] = set()
    keywords: list[str] = []
    for token in tokenize(query):
        if token in STOPWORDS or token.isdigit() or len(token) <= 1:
            continue
        if token in seen:
            continue
        seen.add(token)
        keywords.append(token)
    return keywords


def extract_constraints(query: str) -> dict[str, float]:
    """Query -> mechanical numeric constraints, e.g. {"max_price_sgd": 200}.

    Best-effort regex extraction. Anything not matched is simply absent —
    callers should not treat a missing key as "no constraint", only as
    "not mechanically detected from this phrasing".
    """
    constraints: dict[str, float] = {}

    for pattern in _BUDGET_PATTERNS:
        match = pattern.search(query)
        if match:
            constraints["max_price_sgd"] = float(match.group(1))
            break

    for pattern in _MIN_BUDGET_PATTERNS:
        match = pattern.search(query)
        if match:
            constraints["min_price_sgd"] = float(match.group(1))
            break

    for match in _UNIT_QUANTITY_RE.finditer(query):
        _, value, unit = match.groups()
        field = _UNIT_MAP.get(unit.lower())
        if field:
            constraints[f"max_{field}"] = float(value)

    return constraints
