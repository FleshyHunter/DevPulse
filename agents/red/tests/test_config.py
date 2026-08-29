from pathlib import Path

from agents.red.config import load_config


def test_load_config_falls_back_to_defaults_when_missing(tmp_path):
    config = load_config(config_path=tmp_path / "does_not_exist.yaml")
    assert config["red"]["query_generator"] == "mechanical"
    assert config["red"]["classifier"] == "mechanical"
    assert config["red"]["search_k"] == 5


def test_load_config_reads_real_root_config_yaml():
    repo_root = Path(__file__).resolve().parent.parent.parent.parent
    config = load_config(config_path=repo_root / "config.yaml")
    assert config["red"]["query_generator"] == "openai"
    assert config["red"]["classifier"] == "openai"
    assert config["red"]["model"] == "gpt-4o-mini"


def test_load_config_partial_file_still_gets_search_k_default(tmp_path):
    partial = tmp_path / "config.yaml"
    partial.write_text("red:\n  classifier: mechanical\n")
    config = load_config(config_path=partial)
    assert config["red"]["classifier"] == "mechanical"
    assert config["red"]["search_k"] == 5
