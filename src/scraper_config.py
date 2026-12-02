
"""Configuration for the Wikipedia scraper.

Reads the existing team config.yaml schema without changing shared config.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlparse


PAGE_URL = "https://en.wikipedia.org/wiki/List_of_universities_in_Egypt"
ROBOTS_URL = "https://en.wikipedia.org/robots.txt"


class ScraperConfigError(ValueError):
    """Raised when scraper configuration contains invalid values."""


@dataclass(frozen=True)
class ScraperSettings:
    page_url: str = PAGE_URL
    robots_url: str = ROBOTS_URL
    timeout: float = 30.0
    min_interval: float = 1.0
    max_attempts: int = 4
    backoff: float = 2.0
    max_retry_after_seconds: float | None = None


def _section(mapping: Mapping[str, Any], name: str) -> Mapping[str, Any]:
    value = mapping.get(name, {})
    if not isinstance(value, Mapping):
        raise ScraperConfigError(f"'{name}' must be a mapping")
    return value


def _number(value: Any, name: str, *, minimum: float,
            integer: bool = False) -> float | int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ScraperConfigError(f"'{name}' must be a number")

    if integer and not isinstance(value, int):
        raise ScraperConfigError(f"'{name}' must be an integer")

    if not isfinite(value) or value < minimum:
        raise ScraperConfigError(f"'{name}' must be at least {minimum}")

    return value


def _valid_http_url(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ScraperConfigError(f"'{name}' must be a URL string")

    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ScraperConfigError(f"'{name}' must be a valid HTTPS URL")

    return value


def settings_from_mapping(
    config: Mapping[str, Any],
) -> ScraperSettings:
    """Build scraper settings from the team's config.yaml structure."""

    if not isinstance(config, Mapping):
        raise ScraperConfigError("Configuration root must be a mapping")

    sources = _section(config, "sources")
    wikipedia = _section(sources, "wikipedia") if "wikipedia" in sources else {}
    api = _section(config, "api")
    scraping = _section(config, "scraping")

    page_url = _valid_http_url(
        wikipedia.get("url", PAGE_URL),
        "sources.wikipedia.url",
    )

    timeout = _number(
        api.get("timeout_seconds", 30),
        "api.timeout_seconds",
        minimum=0.001,
    )

    delay = _number(
        scraping.get("delay_seconds", 1),
        "scraping.delay_seconds",
        minimum=1.0,
    )

    retries = _number(
        api.get("max_retries", 3),
        "api.max_retries",
        minimum=0,
        integer=True,
    )

    backoff = _number(
        api.get("backoff_seconds", 2),
        "api.backoff_seconds",
        minimum=0,
    )

    retry_after_limit = scraping.get("max_retry_after_seconds")
    if retry_after_limit is not None:
        retry_after_limit = float(_number(retry_after_limit, "scraping.max_retry_after_seconds", minimum=0))

    # max_retries means retries after the first request.
    return ScraperSettings(
        page_url=page_url,
        robots_url=ROBOTS_URL,
        timeout=float(timeout),
        min_interval=float(delay),
        max_attempts=int(retries) + 1,
        backoff=float(backoff),
        max_retry_after_seconds=retry_after_limit,
    )


def load_settings(
    config_path: str | Path | None = None,
) -> ScraperSettings:
    """Load team config.yaml; use safe defaults if it is absent."""

    if config_path is None:
        config_path = Path(__file__).resolve().parents[1] / "config.yaml"
    else:
        config_path = Path(config_path)

    if not config_path.exists():
        return ScraperSettings()

    try:
        import yaml
    except ImportError as exc:
        raise ScraperConfigError(
            "PyYAML is required to read config.yaml"
        ) from exc

    try:
        with config_path.open("r", encoding="utf-8") as file:
            config = yaml.safe_load(file)
    except Exception as exc:
        raise ScraperConfigError(
            f"Could not read configuration file: {config_path}"
        ) from exc

    if config is None:
        return ScraperSettings()

    if not isinstance(config, Mapping):
        raise ScraperConfigError("Configuration root must be a mapping")

    return settings_from_mapping(config)
