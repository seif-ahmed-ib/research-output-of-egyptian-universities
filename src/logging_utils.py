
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

    settings = config["logging"]

    level_name = settings["level"].upper()
    level = getattr(logging, level_name, None)

    if not isinstance(level, int):
        raise ValueError(f"Invalid logging level: {level_name}")

    if settings["timezone"].upper() != "UTC":
        raise ValueError("Logging timezone must be UTC")

    log_path = PROJECT_ROOT / settings["file"]
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    logger.propagate = False

    # Remove existing handlers to prevent duplicate messages.
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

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
    file_handler = logging.FileHandler(
        log_path,
        mode="a",
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    logger.addHandler(console_handler)
    logger.addHandler(file_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a named logger for an individual project module."""

    return logging.getLogger(f"{LOGGER_NAME}.{name}")
