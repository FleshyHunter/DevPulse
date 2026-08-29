"""build.md section 9: "Config in config.yaml, secrets in .env." Reads
this module's own `red:` section from the shared root config.yaml.
Independently reimplemented rather than importing agents/blue/config.py
— same "costs a little performance, buys total independence" trade-off
as agents/blue/paths.py.
"""
from __future__ import annotations

from pathlib import Path

import yaml
from dotenv import load_dotenv

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_CONFIG_PATH = _REPO_ROOT / "config.yaml"
_ENV_PATH = _REPO_ROOT / ".env"

_DEFAULTS: dict = {
    "red": {
        "query_generator": "mechanical",
        "classifier": "mechanical",
        "model": None,
        "search_k": 5,
    }
}


def load_config(config_path: Path | None = None) -> dict:
    if _ENV_PATH.exists():
        load_dotenv(_ENV_PATH, override=False)

    path = config_path or _CONFIG_PATH
    if not path.exists():
        return _DEFAULTS

    with path.open() as f:
        data = yaml.safe_load(f) or {}

    red = {**_DEFAULTS["red"], **data.get("red", {})}
    return {**data, "red": red}
