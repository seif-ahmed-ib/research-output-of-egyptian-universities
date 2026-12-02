from pathlib import Path

import pytest
import yaml


@pytest.fixture
def demo_paths(tmp_path):
    config = tmp_path / "config.yaml"
    config.write_bytes((Path(__file__).resolve().parents[1] / "config.yaml").read_bytes())
    return {"project_root": tmp_path, "config_path": config, "demo_root": tmp_path / "demo" / "run"}


@pytest.fixture
def protect_demo_path(demo_paths):
    def protect(path):
        config = demo_paths["config_path"]
        settings = yaml.safe_load(config.read_text(encoding="utf-8"))
        settings["paths"]["reports"] = str(path)
        config.write_text(yaml.safe_dump(settings), encoding="utf-8")
    return protect
