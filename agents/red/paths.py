"""Default file locations for RED's inputs/outputs. Same "prefer real
root data, fall back to local fixtures" pattern as
agents/search/index.py and agents/blue/paths.py — independently
reimplemented, not imported, per build.md's module-independence rule.
"""
from __future__ import annotations

from pathlib import Path

_MODULE_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _MODULE_DIR.parent.parent

_ROOT_PERSONAS_DIR = _REPO_ROOT / "personas"
_ROOT_LOGS_DIR = _REPO_ROOT / "logs"
_ROOT_REPORT_PATH = _REPO_ROOT / "report.json"

_FIXTURE_PERSONAS_DIR = _MODULE_DIR / "fixtures" / "personas"


def default_personas_dir() -> Path:
    if _ROOT_PERSONAS_DIR.is_dir() and any(_ROOT_PERSONAS_DIR.glob("*.json")):
        return _ROOT_PERSONAS_DIR
    return _FIXTURE_PERSONAS_DIR


def default_logs_dir() -> Path:
    _ROOT_LOGS_DIR.mkdir(exist_ok=True)
    return _ROOT_LOGS_DIR


def default_report_path() -> Path:
    return _ROOT_REPORT_PATH
