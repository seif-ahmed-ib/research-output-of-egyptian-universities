
"""Shared logging utilities for all project phases."""

import logging
import time
from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGGER_NAME = "research_output"


def setup_logging(
    config_path: str | Path = PROJECT_ROOT / "config.yaml",
) -> logging.Logger:
    """Configure console and file logging using project settings."""

    with Path(config_path).open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict) or not isinstance(config.get("logging"), dict):
        raise ValueError("Invalid logging configuration")

    settings = config["logging"]

    for field in ("level", "timezone", "file"):
        value = settings.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"logging.{field} must be a non-empty string")

    level_name = settings["level"].upper()
    level = getattr(logging, level_name, None)

    if not isinstance(level, int):
        raise ValueError(f"Invalid logging level: {level_name}")

    if settings["timezone"].upper() != "UTC":
        raise ValueError("Logging timezone must be UTC")

    log_path = PROJECT_ROOT / settings["file"]
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    formatter = logging.Formatter(
        fmt="%(asctime)s UTC | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    formatter.converter = time.gmtime

    # Display logs in the console.
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    # Save logs to a UTF-8 file.
    file_handler = None
    try:
        file_handler = logging.FileHandler(
            log_path,
            mode="a",
            encoding="utf-8",
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
    except Exception:
        console_handler.close()
        if file_handler is not None:
            file_handler.close()
        raise

    # Replace existing handlers only after successful preparation.
    old_handlers = logger.handlers[:]
    logger.setLevel(level)
    logger.propagate = False

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    for handler in old_handlers:
        logger.removeHandler(handler)

    retirement_error = None
    for handler in old_handlers:
        try:
            handler.close()
        except Exception as exc:
            if retirement_error is None:
                retirement_error = exc

    if retirement_error is not None:
        raise retirement_error
    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a named logger for an individual project module."""

    return logging.getLogger(f"{LOGGER_NAME}.{name}")
