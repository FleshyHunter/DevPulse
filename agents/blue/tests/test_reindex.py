from agents.blue.reindex import trigger_reindex


def test_trigger_reindex_returns_skipped_when_no_server_listening():
    # Port 8099 is not used by anything in this project — deterministically
    # unreachable, so this proves the "no server running" path never raises.
    result = trigger_reindex(server_url="http://127.0.0.1:8099", timeout_seconds=0.2)
    assert result.startswith("skipped")
