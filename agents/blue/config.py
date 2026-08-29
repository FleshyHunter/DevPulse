"""build.md section 9: "Config in config.yaml, secrets in .env. No model
names or counts hardcoded in module files." Also section 2: "Config:
Single config.yaml. One place for model names, counts, thresholds."

config.yaml doesn't exist until this module creates it (first one that
needs model-name pinning) — if it's ever missing, load_config() falls
back to a safe, offline default (mechanical drafter) rather than
guessing at a real backend, so the module never surprise-spends money
because a file went missing.
"""
from __future__ import annotations

from pathlib import Path

import yaml
from dotenv import load_dotenv

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_CONFIG_PATH = _REPO_ROOT / "config.yaml"
_ENV_PATH = _REPO_ROOT / ".env"

_DEFAULTS: dict = {
    "blue": {
        "drafter": "mechanical",
        "model": None,
        "reindex": {"server_url": "http://127.0.0.1:8000", "timeout_seconds": 1.5},
    }
}


def load_config(config_path: Path | None = None) -> dict:
    """Loads .env (for OPEN_AI_API_KEY etc.) as a side effect, then
    returns config.yaml's contents, or _DEFAULTS if the file is absent.
    """
    if _ENV_PATH.exists():
        load_dotenv(_ENV_PATH, override=False)

    path = config_path or _CONFIG_PATH
    if not path.exists():
        return _DEFAULTS

    with path.open() as f:
        data = yaml.safe_load(f) or {}

    # shallow-merge under "blue" so a partial config.yaml still gets safe
    # defaults for whatever it omits
    blue = {**_DEFAULTS["blue"], **data.get("blue", {})}
    return {**data, "blue": blue}
