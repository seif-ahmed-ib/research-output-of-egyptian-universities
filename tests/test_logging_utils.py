
"""Automated tests for shared logging utilities."""

import logging
import time

import pytest
import yaml

from src.logging_utils import (
    LOGGER_NAME,
    get_logger,
    setup_logging,
)


@pytest.fixture
def logging_config(tmp_path):
    """Create an isolated configuration for each test."""

    log_file = tmp_path / "logs" / "test.log"
    config_file = tmp_path / "config.yaml"

    config = {
        "logging": {
            "level": "INFO",
            "timezone": "UTC",
            "file": str(log_file),
        }
    }

    config_file.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )

    yield config_file, log_file

    # Release handlers and file resources after each test.
    logger = logging.getLogger(LOGGER_NAME)

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()


def test_log_file_creation(logging_config):
    config_file, log_file = logging_config

    setup_logging(config_file)

    assert log_file.exists()


def test_console_logging(logging_config, capsys):
    config_file, _ = logging_config

    setup_logging(config_file)
    get_logger("test").info("Console message")

    captured = capsys.readouterr()

    assert "Console message" in captured.err


def test_log_level_filtering(logging_config):
    config_file, log_file = logging_config

    setup_logging(config_file)
    logger = get_logger("test")

    logger.debug("Hidden debug message")
    logger.info("Visible info message")

    content = log_file.read_text(encoding="utf-8")

    assert "Hidden debug message" not in content
    assert "Visible info message" in content


def test_utc_timestamp(logging_config):
    config_file, log_file = logging_config

    setup_logging(config_file)

    before = time.strftime(
        "%Y-%m-%d %H:%M:%S", time.gmtime()
    )

    get_logger("test").info("UTC test")

    after = time.strftime(
        "%Y-%m-%d %H:%M:%S", time.gmtime()
    )

    content = log_file.read_text(encoding="utf-8")
    timestamp = content.split(" UTC | ")[0]

    assert before <= timestamp <= after
    assert " UTC | " in content


def test_no_duplicate_handlers(logging_config):
    config_file, log_file = logging_config

    setup_logging(config_file)
    setup_logging(config_file)
    logger = setup_logging(config_file)

    get_logger("test").info("Unique message")

    content = log_file.read_text(encoding="utf-8")

    assert len(logger.handlers) == 2
    assert content.count("Unique message") == 1


def test_utf8_encoding(logging_config):
    config_file, log_file = logging_config

    setup_logging(config_file)

    message = "جامعة القاهرة - Cairo University"

    get_logger("test").info(message)

    content = log_file.read_text(encoding="utf-8")

    assert message in content


def test_invalid_log_level(logging_config):
    config_file, _ = logging_config

    config = yaml.safe_load(
        config_file.read_text(encoding="utf-8")
    )

    config["logging"]["level"] = "INVALID"

    config_file.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="Invalid logging level"):
        setup_logging(config_file)


def test_invalid_timezone(logging_config):
    config_file, _ = logging_config

    config = yaml.safe_load(
        config_file.read_text(encoding="utf-8")
    )

    config["logging"]["timezone"] = "Africa/Cairo"

    config_file.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="timezone must be UTC"):
        setup_logging(config_file)


def test_append_mode(logging_config):
    config_file, log_file = logging_config

    setup_logging(config_file)
    get_logger("test").info("First message")

    setup_logging(config_file)
    get_logger("test").info("Second message")

    content = log_file.read_text(encoding="utf-8")

    assert "First message" in content
    assert "Second message" in content


def test_logger_name():
    logger = get_logger("cleaning")

    assert logger.name == f"{LOGGER_NAME}.cleaning"



def test_failed_logging_setup_preserves_existing_handlers(logging_config, monkeypatch):
    config_file, log_file = logging_config
    logger = setup_logging(config_file)
    old_handlers = tuple(logger.handlers)
    old_level = logger.level
    old_propagate = logger.propagate

    def fail_file_handler(*args, **kwargs):
        raise OSError("Simulated file handler failure")

    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    config["logging"]["level"] = "DEBUG"
    config_file.write_text(yaml.safe_dump(config), encoding="utf-8")
    monkeypatch.setattr(logging, "FileHandler", fail_file_handler)

    with pytest.raises(OSError, match="Simulated file handler failure"):
        setup_logging(config_file)

    assert tuple(logger.handlers) == old_handlers
    assert logger.level == old_level
    assert logger.propagate == old_propagate
    get_logger("test").info("Logging still operational")
    assert "Logging still operational" in log_file.read_text(encoding="utf-8")



@pytest.mark.parametrize("field,value", [("level", None), ("level", 20), ("timezone", None), ("timezone", 123), ("file", "")])
def test_invalid_logging_setting_types(logging_config, field, value):
    config_file, _ = logging_config
    config = yaml.safe_load(config_file.read_text(encoding="utf-8"))
    config["logging"][field] = value
    config_file.write_text(yaml.safe_dump(config), encoding="utf-8")

    with pytest.raises(ValueError, match=field):
        setup_logging(config_file)


def test_logging_remains_operational_when_old_handler_close_fails(logging_config, monkeypatch):
    config_file, log_file = logging_config
    logger = setup_logging(config_file)
    old_console, old_file = logger.handlers
    close_console = old_console.close

    def fail_after_close():
        close_console()
        raise OSError("Simulated old handler retirement failure")

    monkeypatch.setattr(old_console, "close", fail_after_close)
    with pytest.raises(OSError, match="retirement failure"):
        setup_logging(config_file)

    assert len(logger.handlers) == 2
    assert old_console not in logger.handlers
    assert old_file not in logger.handlers
    assert old_file.stream is None
    get_logger("test").info("Replacement handlers are operational")
    assert log_file.read_text(encoding="utf-8").count("Replacement handlers are operational") == 1
