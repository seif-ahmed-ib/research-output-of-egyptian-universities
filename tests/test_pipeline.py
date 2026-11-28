
"""Essential pipeline integration tests."""

import hashlib

import pandas as pd
import pytest

from src.pipeline import verify_raw_data


@pytest.fixture
def manifest_config():
    return {
        "paths": {
            "raw": "data/raw",
            "manifest": "data/raw/MANIFEST.csv",
        }
    }


def create_manifest(root, sources):
    """Create temporary raw snapshots and their manifest."""

    raw_dir = root / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    records = []

    for source in sources:
        file_path = raw_dir / source / "sample.json"
        file_path.parent.mkdir(parents=True, exist_ok=True)

        content = b'{"id": 1}'
        file_path.write_bytes(content)

        records.append({
            "file": file_path.relative_to(root).as_posix(),
            "source_url": f"https://example.org/{source}",
            "retrieved_at_utc": "2026-11-28T10:00:00Z",
            "sha256": hashlib.sha256(content).hexdigest(),
            "rows": 1,
            "notes": "Synthetic test fixture",
        })

    manifest = pd.DataFrame(records)

    manifest.to_csv(
        raw_dir / "MANIFEST.csv",
        index=False,
        encoding="utf-8",
    )

    return manifest


def test_missing_manifest(tmp_path, manifest_config):
    with pytest.raises(FileNotFoundError):
        verify_raw_data(manifest_config, tmp_path)


def test_valid_manifest(tmp_path, manifest_config):
    create_manifest(
        tmp_path,
        ["ror", "openalex", "crossref", "wikipedia"],
    )

    result = verify_raw_data(manifest_config, tmp_path)

    assert len(result) == 4


def test_missing_required_source(tmp_path, manifest_config):
    create_manifest(
        tmp_path,
        ["ror", "openalex", "wikipedia"],
    )

    with pytest.raises(
        RuntimeError, match="Missing required sources: crossref"
    ):
        verify_raw_data(manifest_config, tmp_path)


def test_modified_raw_file(tmp_path, manifest_config):
    create_manifest(
        tmp_path,
        ["ror", "openalex", "crossref", "wikipedia"],
    )

    raw_file = (
        tmp_path / "data" / "raw" / "ror" / "sample.json"
    )

    raw_file.write_bytes(b'{"id": 999}')

    with pytest.raises(
        RuntimeError, match="Manifest verification failed"
    ):
        verify_raw_data(manifest_config, tmp_path)



import logging

from test_validation import (
    config,
    valid_datasets,
    additional_datasets,
)

from src.pipeline import (
    get_execution_plan,
    execute_stages,
    get_required_validation_checks,
    run_combined_validation,
    generate_validation_reports,
    enforce_publication_gate,
)


@pytest.fixture
def candidate_datasets(valid_datasets, additional_datasets):
    works, universities, links = valid_datasets

    return {
        "works": works,
        "universities": universities,
        "work_university": links,
        **additional_datasets,
    }


@pytest.fixture
def source_counts():
    return {
        "openalex": {
            "input_count": 100,
            "accepted_count": 80,
            "rejected_count": 20,
        }
    }


def test_combined_validation(
    candidate_datasets, source_counts, config
):
    results, records = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    names = {result.name for result in results}
    required = get_required_validation_checks(config)

    assert required.issubset(names)
    assert len(names) == len(results)
    assert all(result.passed for result in results)
    assert len(records) == 3


def test_combined_reconciliation_failure(
    candidate_datasets, source_counts, config
):
    source_counts["openalex"]["rejected_count"] = 10

    results, _ = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    result = next(
        result for result in results
        if result.name == "openalex_cleaning_reconciliation"
    )

    assert not result.passed
    assert result.failing_rows == 10


def test_pipeline_report_generation(
    tmp_path, candidate_datasets, source_counts, config
):
    results, records = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    validation_path, reconciliation_path = (
        generate_validation_reports(
            results, records, tmp_path, "synthetic"
        )
    )

    assert validation_path.is_file()
    assert reconciliation_path.is_file()

    content = validation_path.read_text(encoding="utf-8")

    assert "synthetic" in content
    assert "openalex_cleaning_reconciliation" in content
    assert len(pd.read_csv(reconciliation_path)) == 3


def test_pipeline_blocks_synthetic_publication(
    candidate_datasets, source_counts, config
):
    results, _ = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    with pytest.raises(RuntimeError, match="Only real data"):
        enforce_publication_gate(
            results,
            config,
            "synthetic",
            get_required_validation_checks(config),
        )


def test_pipeline_blocks_missing_checks(
    candidate_datasets, source_counts, config
):
    results, _ = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    results = [
        result for result in results
        if result.name != "valid_doi_format"
    ]

    with pytest.raises(
        RuntimeError, match="Required validation checks"
    ):
        enforce_publication_gate(
            results,
            config,
            "real",
            get_required_validation_checks(config),
        )


def test_pipeline_blocks_failed_validation(
    candidate_datasets, source_counts, config
):
    source_counts["openalex"]["rejected_count"] = 10

    results, _ = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    with pytest.raises(
        RuntimeError, match="Critical validation failure"
    ):
        enforce_publication_gate(
            results,
            config,
            "real",
            get_required_validation_checks(config),
        )


def test_sample_execution_isolation():
    plan = get_execution_plan(
        "online", sample_size=10
    )

    assert plan == ("collect_sample",)


def test_pipeline_stops_on_failure():
    executed = []

    def failing_stage(config):
        raise RuntimeError("Expected test failure")

    def publish_stage(config):
        executed.append("publish")

    registry = {
        "validate": failing_stage,
        "publish": publish_stage,
    }

    with pytest.raises(
        RuntimeError, match="Expected test failure"
    ):
        execute_stages(
            ("validate", "publish"),
            registry,
            {},
            logging.getLogger("test_pipeline"),
        )

    assert executed == []



def test_execution_plan_order():
    offline = get_execution_plan("offline")
    online = get_execution_plan("online")

    assert offline == (
        "verify_raw",
        "extract",
        "clean_and_text",
        "integrate",
        "transform",
        "aggregate_and_visualize",
        "validate",
        "publish",
    )

    assert online == (
        "acquire_ror",
        "acquire_sources",
        *offline,
    )

    assert get_execution_plan(
        "offline", stage="publish"
    ) == ("verify_raw", "validate", "publish")


def test_main_exit_codes(tmp_path, monkeypatch, config):
    import yaml
    import src.pipeline as pipeline
    import src.logging_utils as logging_utils

    monkeypatch.setattr(
        pipeline, "PROJECT_ROOT", tmp_path
    )

    monkeypatch.setattr(
        logging_utils,
        "setup_logging",
        lambda *args, **kwargs: None,
    )

    config_path = tmp_path / "config.yaml"

    config_path.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )

    args = ["--config", str(config_path)]

    assert pipeline.main(
        args + ["--mode", "online"]
    ) == 2

    assert pipeline.main(
        args + ["--mode", "offline", "--sample-size", "10"]
    ) == 2

    assert pipeline.main(
        args + ["--mode", "offline", "--stage", "verify_raw"]
    ) == 1

    create_manifest(
        tmp_path,
        ["ror", "openalex", "crossref", "wikipedia"],
    )

    assert pipeline.main(
        args + ["--mode", "offline", "--stage", "verify_raw"]
    ) == 0


def test_required_checks_conditional_work_types(
    candidate_datasets, source_counts, config
):
    config["collection"]["work_types"] = None

    results, _ = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    assert "valid_work_types" not in (
        get_required_validation_checks(config)
    )

    assert "valid_work_types" not in {
        result.name for result in results
    }

    config["collection"]["work_types"] = ["article"]

    results, _ = run_combined_validation(
        candidate_datasets, source_counts, config
    )

    assert "valid_work_types" in (
        get_required_validation_checks(config)
    )

    result = next(
        result for result in results
        if result.name == "valid_work_types"
    )

    assert result.passed
