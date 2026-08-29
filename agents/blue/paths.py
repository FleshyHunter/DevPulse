"""Default file locations for BLUE's inputs/outputs. Independently
reimplements the same "prefer real root data, fall back to local
fixtures" pattern as agents/search/index.py's default_products_dir() —
kept independent on purpose (build.md section 1: "This costs a little
performance and buys total independence").
"""
from __future__ import annotations

from pathlib import Path

_MODULE_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _MODULE_DIR.parent.parent

_ROOT_PRODUCTS_DIR = _REPO_ROOT / "products"
_ROOT_REPORT_PATH = _REPO_ROOT / "report.json"
_ROOT_PROPOSALS_DIR = _REPO_ROOT / "proposals"

_FIXTURE_PRODUCTS_DIR = _MODULE_DIR / "fixtures" / "products"
_FIXTURE_REPORT_PATH = _MODULE_DIR / "fixtures" / "report.json"


def default_products_dir() -> Path:
    if _ROOT_PRODUCTS_DIR.is_dir() and any(_ROOT_PRODUCTS_DIR.glob("*.json")):
        return _ROOT_PRODUCTS_DIR
    return _FIXTURE_PRODUCTS_DIR


def default_report_path() -> Path:
    if _ROOT_REPORT_PATH.is_file():
        return _ROOT_REPORT_PATH
    return _FIXTURE_REPORT_PATH


def default_proposals_dir() -> Path:
    """No fixture fallback — proposals/ is BLUE's own output directory,
    created on demand rather than read."""
    _ROOT_PROPOSALS_DIR.mkdir(exist_ok=True)
    return _ROOT_PROPOSALS_DIR
