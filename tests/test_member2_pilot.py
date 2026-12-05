from __future__ import annotations

from pathlib import Path

import pytest

from scripts.member2 import pilot


def _config(tmp_path: Path) -> Path:
    path = tmp_path / "config.yaml"
    path.write_text(
        "api:\n  timeout_seconds: 30\n  max_retries: 3\n  backoff_seconds: 2\n",
        encoding="utf-8",
    )
    return path


def test_exploration_caps_ror_count_before_network(tmp_path):
    with pytest.raises(ValueError, match="1-2"):
        pilot.run_pilot(
            ror_ids=["R1", "R2", "R3"],
            years=[2024],
            limit=10,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


def test_exploration_caps_records_before_network(tmp_path):
    with pytest.raises(ValueError, match="1-10"):
        pilot.run_pilot(
            ror_ids=["R1"],
            years=[2024],
            limit=11,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


@pytest.mark.parametrize("year", [2015, 2026])
def test_only_complete_proposed_years_are_allowed(tmp_path, year):
    with pytest.raises(ValueError, match="2016-2025"):
        pilot.run_pilot(
            ror_ids=["R1"],
            years=[year],
            limit=5,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


def test_missing_openalex_key_stops_before_files_or_network(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    monkeypatch.setenv("CONTACT_EMAIL", "member@example.org")
    with pytest.raises(RuntimeError, match="OPENALEX_API_KEY"):
        pilot.run_pilot(
            ror_ids=["R1"],
            years=[2024],
            limit=5,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )


def test_missing_contact_email_stops_before_files_or_network(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENALEX_API_KEY", "not-a-real-key")
    monkeypatch.delenv("CONTACT_EMAIL", raising=False)
    with pytest.raises(RuntimeError, match="CONTACT_EMAIL"):
        pilot.run_pilot(
            ror_ids=["R1"],
            years=[2024],
            limit=5,
            approved_bounded_pilot=False,
            work_types=[],
            config_path=_config(tmp_path),
        )
