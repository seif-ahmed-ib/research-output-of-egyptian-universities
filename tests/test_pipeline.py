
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
        },
        "crossref": {
            "input_count": 50,
            "accepted_count": 40,
            "rejected_count": 10,
        },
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
    assert len(records) == 6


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
            results, records, tmp_path, "synthetic", config=config
        )
    )

    assert validation_path.is_file()
    assert reconciliation_path.is_file()

    content = validation_path.read_text(encoding="utf-8")

    assert "synthetic" in content
    assert "openalex_cleaning_reconciliation" in content
    assert len(pd.read_csv(reconciliation_path)) == 6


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



def test_pipeline_protects_configured_reports(tmp_path, candidate_datasets, source_counts, config):
    results, records = run_combined_validation(candidate_datasets, source_counts, config)
    official = tmp_path / "official_reports"
    official.mkdir()
    validation = official / "validation_report.md"
    reconciliation = official / "row_count_reconciliation.csv"
    validation.write_text("Official validation", encoding="utf-8")
    reconciliation.write_text("Official reconciliation", encoding="utf-8")
    config["paths"]["reports"] = str(official)

    with pytest.raises(ValueError, match="Synthetic reports"):
        generate_validation_reports(results, records, official, "synthetic", config=config)

    assert validation.read_text(encoding="utf-8") == "Official validation"
    assert reconciliation.read_text(encoding="utf-8") == "Official reconciliation"



def test_publication_requires_all_cleaning_reconciliations(candidate_datasets, source_counts, config):
    source_counts["crossref"] = {
        "input_count": 50,
        "accepted_count": 40,
        "rejected_count": 10,
    }
    results, _ = run_combined_validation(candidate_datasets, source_counts, config)
    required = get_required_validation_checks(config)

    enforce_publication_gate(results, config, "real", required)

    incomplete = [
        result for result in results
        if result.name != "crossref_cleaning_reconciliation"
    ]

    with pytest.raises(RuntimeError, match="Required validation checks"):
        enforce_publication_gate(incomplete, config, "real", required)



@pytest.mark.parametrize("missing_source", ["openalex", "crossref"])
def test_reconciliation_rejects_missing_sources(source_counts, missing_source):
    from src.pipeline import reconcile_cleaning_counts

    del source_counts[missing_source]

    with pytest.raises(ValueError, match="Missing required cleaning sources"):
        reconcile_cleaning_counts(source_counts)



def test_manifest_rejects_registered_placeholder(tmp_path, manifest_config):
    manifest = create_manifest(tmp_path, ["ror", "openalex", "crossref", "wikipedia"])
    raw_dir = tmp_path / "data" / "raw"
    original = raw_dir / "crossref" / "sample.json"
    original.unlink()
    placeholder = raw_dir / "crossref" / ".gitkeep"
    placeholder.write_bytes(b"")
    mask = manifest["file"].eq("data/raw/crossref/sample.json")
    manifest.loc[mask, "file"] = "data/raw/crossref/.gitkeep"
    manifest.loc[mask, "sha256"] = hashlib.sha256(b"").hexdigest()
    manifest.loc[mask, "rows"] = 0
    manifest.to_csv(raw_dir / "MANIFEST.csv", index=False, encoding="utf-8")

    with pytest.raises(RuntimeError, match="Manifest verification failed"):
        verify_raw_data(manifest_config, tmp_path)



def test_manifest_rejects_duplicate_csv_headers(tmp_path, manifest_config):
    manifest = create_manifest(tmp_path, ["ror", "openalex", "crossref", "wikipedia"])
    manifest["duplicate_hash"] = "0" * 64
    manifest = manifest.rename(columns={"duplicate_hash": "sha256"})
    manifest.to_csv(tmp_path / "data" / "raw" / "MANIFEST.csv", index=False, encoding="utf-8")

    with pytest.raises(ValueError, match="Duplicate manifest headers"):
        verify_raw_data(manifest_config, tmp_path)



@pytest.mark.parametrize("mode", ["offline", "online"])
def test_mode_config_rejects_scalar_work_types(config, mode):
    from src.pipeline import validate_mode_config

    config["api"]["contact_email"] = "test@example.org"
    config["collection"].update({
        "start_year": 1950,
        "end_year": 2025,
        "work_types": "article",
        "crossref_strategy": "doi_lookup",
    })

    with pytest.raises(ValueError, match="work_types"):
        validate_mode_config(config, mode)


def test_pipeline_rejects_explicit_synthetic_destination_without_config(
    tmp_path, candidate_datasets, source_counts, config
):
    results, records = run_combined_validation(candidate_datasets, source_counts, config)
    official = tmp_path / "custom_official"
    official.mkdir()
    paths = [official / "validation_report.md", official / "row_count_reconciliation.csv"]
    for path in paths:
        path.write_text("Official content", encoding="utf-8")

    with pytest.raises(ValueError, match="official_reports_dir"):
        generate_validation_reports(results, records, official, "synthetic")

    assert [path.read_text(encoding="utf-8") for path in paths] == ["Official content"] * 2


@pytest.mark.parametrize("leading", ["\n", "  \t\n"])
@pytest.mark.parametrize("duplicate", [False, True])
def test_manifest_preface_uses_same_logical_header(tmp_path, manifest_config, leading, duplicate):
    manifest = create_manifest(tmp_path, ["ror", "openalex", "crossref", "wikipedia"])
    if duplicate:
        manifest["duplicate_hash"] = "0" * 64
        manifest = manifest.rename(columns={"duplicate_hash": "sha256"})
    path = tmp_path / "data" / "raw" / "MANIFEST.csv"
    path.write_text(leading + manifest.to_csv(index=False), encoding="utf-8")

    if duplicate:
        with pytest.raises(ValueError, match="Duplicate manifest headers"):
            verify_raw_data(manifest_config, tmp_path)
    else:
        assert len(verify_raw_data(manifest_config, tmp_path)) == 4


@pytest.mark.parametrize("invalid,field", [
    ({"end_year": 9999}, "end_year"),
    ({"crossref_strategy": True}, "crossref_strategy"),
])
def test_cli_rejects_invalid_collection_before_stages(tmp_path, monkeypatch, config, invalid, field, capsys):
    import yaml
    from src import logging_utils, pipeline

    config["api"]["contact_email"] = "test@example.org"
    config["collection"].update(
        start_year=1950, end_year=2025, work_types=["article"], crossref_strategy="doi_lookup"
    )
    config["collection"].update(invalid)
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")
    monkeypatch.setattr(logging_utils, "setup_logging", lambda *_: None)

    assert pipeline.main(["--config", str(config_path), "--mode", "online"]) == 2
    assert field in capsys.readouterr().out


def test_required_roster_includes_candidate_type_checks(config):
    assert {
        "valid_title_type", "valid_abstract_type", "valid_work_type_type",
        "valid_founding_year", "work_topic_valid_scalar_types",
        "university_yearly_stats_valid_scalar_types",
    } <= get_required_validation_checks(config)


def test_pipeline_default_synthetic_destination_preserves_existing_reports(
    tmp_path, monkeypatch, candidate_datasets, source_counts, config
):
    monkeypatch.chdir(tmp_path)
    results, records = run_combined_validation(candidate_datasets, source_counts, config)

    validation, reconciliation = generate_validation_reports(results, records, None, "synthetic")
    safe_dir = tmp_path / "demo" / "synthetic_reports"
    assert validation == safe_dir / "validation_report.md"
    assert reconciliation == safe_dir / "row_count_reconciliation.csv"

    original = (validation.read_bytes(), reconciliation.read_bytes())
    with pytest.raises(FileExistsError):
        generate_validation_reports(results, records, None, "synthetic")

    assert (validation.read_bytes(), reconciliation.read_bytes()) == original
