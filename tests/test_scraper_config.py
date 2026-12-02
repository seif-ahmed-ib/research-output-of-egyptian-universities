
"""Tests for config.yaml-driven scraper settings."""

from __future__ import annotations

import pytest

from src.scraper_config import (
    ScraperConfigError,
    ScraperSettings,
    load_settings,
    settings_from_mapping,
)


def test_defaults_when_file_missing(tmp_path):
    assert load_settings(tmp_path / "nope.yaml") == ScraperSettings()


def test_defaults_when_config_sections_missing():
    assert settings_from_mapping({}) == ScraperSettings()


def test_values_are_read_from_team_config():
    config = {
        "sources": {
            "wikipedia": {
                "url": "https://en.wikipedia.org/wiki/List_of_universities_in_Egypt"
            }
        },
        "api": {
            "timeout_seconds": 20,
            "max_retries": 3,
            "backoff_seconds": 4,
        },
        "scraping": {
            "delay_seconds": 2,
            "max_retry_after_seconds": 60,
        },
    }

    cfg = settings_from_mapping(config)

    assert cfg.page_url == config["sources"]["wikipedia"]["url"]
    assert cfg.timeout == 20.0
    assert cfg.min_interval == 2.0
    assert cfg.max_attempts == 4
    assert cfg.backoff == 4.0
    assert cfg.max_retry_after_seconds == 60


@pytest.mark.parametrize(
    "config",
    [
        {"sources": {"wikipedia": {"url": "http://example.com"}}},
        {"api": {"timeout_seconds": 0}},
        {"api": {"timeout_seconds": True}},
        {"api": {"max_retries": -1}},
        {"api": {"max_retries": 2.5}},
        {"api": {"max_retries": True}},
        {"api": {"backoff_seconds": -1}},
        {"scraping": {"delay_seconds": 0.5}},
        {"scraping": {"delay_seconds": True}},
        {"api": "invalid"},
        {"scraping": "invalid"},
        {"sources": "invalid"},
    ],
)
def test_invalid_values_are_rejected(config):
    with pytest.raises(ScraperConfigError):
        settings_from_mapping(config)


def test_yaml_file_is_loaded(tmp_path):
    pytest.importorskip("yaml")

    path = tmp_path / "config.yaml"
    path.write_text(
        "sources:\n"
        "  wikipedia:\n"
        "    url: https://en.wikipedia.org/wiki/List_of_universities_in_Egypt\n"
        "api:\n"
        "  timeout_seconds: 15\n"
        "  max_retries: 2\n"
        "  backoff_seconds: 3\n"
        "scraping:\n"
        "  delay_seconds: 1.5\n",
        encoding="utf-8",
    )

    cfg = load_settings(path)

    assert cfg.timeout == 15.0
    assert cfg.max_attempts == 3
    assert cfg.backoff == 3.0
    assert cfg.min_interval == 1.5


def test_invalid_yaml_is_rejected(tmp_path):
    pytest.importorskip("yaml")

    path = tmp_path / "config.yaml"
    path.write_text("sources: [unclosed", encoding="utf-8")

    with pytest.raises(ScraperConfigError):
        load_settings(path)


def test_missing_wikipedia_url_uses_default():
    cfg = settings_from_mapping(
        {
            "sources": {},
            "api": {},
            "scraping": {},
        }
    )

    assert cfg.page_url == ScraperSettings().page_url
