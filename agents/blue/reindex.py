"""build.md interfaces table: "D | A | edited products/*.json + re-index
trigger." The only thing that can actually go stale is a *running*
agents/search/server.py process's in-memory SearchIndex singleton —
every other consumer (a fresh SearchIndex(), the CLI, tests) always
reads current disk state, since Module A has no persisted index file
(confirmed by reading agents/search/index.py: TF-IDF is refit from
scratch on every construction). So this does exactly one thing: poke a
running server if there is one. No subprocess fallback, no import of
agents.search — a "fallback" that shells out to `make index` wouldn't
actually persist anything a later process would read, so it isn't a
real fallback, just a misleading no-op.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request


def trigger_reindex(server_url: str = "http://127.0.0.1:8000", timeout_seconds: float = 1.5) -> str:
    request = urllib.request.Request(f"{server_url}/reindex", method="POST", data=b"")
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            body = json.loads(response.read())
            return f"reindexed: {body}"
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return "skipped: no running search server to notify (nothing else caches the index)"
