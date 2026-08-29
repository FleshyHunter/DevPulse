from pathlib import Path

from agents.blue.config import load_config

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


def test_load_config_falls_back_to_defaults_when_missing(tmp_path):
    config = load_config(config_path=tmp_path / "does_not_exist.yaml")
    assert config["blue"]["drafter"] == "mechanical"
    assert "reindex" in config["blue"]


def test_load_config_reads_real_root_config_yaml():
    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    config = load_config(config_path=repo_root / "config.yaml")
    assert config["blue"]["drafter"] == "openai"
    assert config["blue"]["model"] == "gpt-4o-mini"


def test_load_config_partial_file_still_gets_reindex_defaults(tmp_path):
    partial = tmp_path / "config.yaml"
    partial.write_text("blue:\n  drafter: mechanical\n")
    config = load_config(config_path=partial)
    assert config["blue"]["drafter"] == "mechanical"
    assert config["blue"]["reindex"]["server_url"] == "http://127.0.0.1:8000"
