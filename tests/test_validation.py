
"""Automated validation tests using synthetic datasets."""

from pathlib import Path

import pandas as pd
import pytest
import yaml

from src.validation import run_validation


PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def config():
    """Load the shared project configuration."""

    with (PROJECT_ROOT / "config.yaml").open(
        "r", encoding="utf-8"
    ) as file:
        return yaml.safe_load(file)


@pytest.fixture
def valid_datasets():
    """Create isolated synthetic datasets for validation."""

    works = pd.DataFrame({
        "work_id": ["W001", "W002", "W003"],
        "doi": ["10.1234/paper1", "10.1234/paper2", None],
        "title": ["Test paper 1", "Test paper 2", "Test paper 3"],
        "publication_date": ["2020", "2024-05", "2022-03-15"],
        "publication_year": [2020, 2024, 2022],
        "date_precision": ["year", "month", "day"],
        "work_type": ["article", "article", "article"],
        "abstract": ["Test abstract", None, "Sample abstract"],
        "citation_count": pd.array([10, 5, None], dtype="Int64"),
        "source_presence": [
            "both",
            "openalex_only",
            "openalex_only",
        ],
        "source_refs": ['[{"file":"data/raw/openalex/sample.json","locator":"/0"}]'] * 3,
        "field_sources": ['{"title":"openalex"}'] * 3,
        "topics": ["[]", None, "[]"],
    })

    universities = pd.DataFrame({
        "university_id": ["U001", "U002"],
        "ror_id": ["U001", "U002"],
        "name_ar": ["جامعة القاهرة", "جامعة عين شمس"],
        "name_en": [
            "Cairo University",
            "Ain Shams University",
        ],
        "founding_year": [1908, 1950],
        "university_group": ["Public", "Public"],
        "country_code": ["EG", "EG"],
        "raw_ref": ['[{"file":"data/raw/ror/sample.json","locator":"/0"}]'] * 2,
    })

    work_university = pd.DataFrame({
        "work_id": ["W001", "W001", "W002", "W003"],
        "university_id": ["U001", "U002", "U001", "U002"],
    })

    return works, universities, work_university


def test_valid_datasets(valid_datasets, config):
    """All initial checks should pass on valid test data."""

    results = run_validation(*valid_datasets, config)

    assert len(results) >= config["validation"]["minimum_checks"]
    assert all(result.passed for result in results)


def test_invalid_doi(valid_datasets, config):
    """An invalid DOI must be detected."""

    works, universities, links = valid_datasets

    works.loc[0, "doi"] = "invalid-doi"

    results = run_validation(
        works, universities, links, config
    )

    checks = {result.name: result for result in results}

    assert not checks["valid_doi_format"].passed
    assert checks["valid_doi_format"].failing_rows == 1


def test_invalid_year(valid_datasets, config):
    """A publication year before 1950 must fail."""

    works, universities, links = valid_datasets

    works.loc[0, "publication_year"] = 1940

    results = run_validation(
        works, universities, links, config
    )

    checks = {result.name: result for result in results}

    assert not checks["valid_publication_year"].passed
    assert checks["valid_publication_year"].failing_rows == 1


def test_duplicate_relationship(valid_datasets, config):
    """Duplicate work-university pairs must be detected."""

    works, universities, links = valid_datasets

    links = pd.concat(
        [links, links.iloc[[0]]],
        ignore_index=True,
    )

    results = run_validation(
        works, universities, links, config
    )

    checks = {result.name: result for result in results}

    assert not checks["unique_work_university_pairs"].passed
    assert checks["unique_work_university_pairs"].failing_rows == 2


def test_invalid_foreign_key(valid_datasets, config):
    """A relationship cannot reference an unknown work."""

    works, universities, links = valid_datasets

    links.loc[0, "work_id"] = "W999"

    results = run_validation(
        works, universities, links, config
    )

    checks = {result.name: result for result in results}

    assert not checks["valid_work_foreign_keys"].passed
    assert checks["valid_work_foreign_keys"].failing_rows == 1


def test_missing_required_column(valid_datasets, config):
    """A missing required column must not pass validation."""

    works, universities, links = valid_datasets

    works = works.drop(columns=["doi"])

    results = run_validation(
        works, universities, links, config
    )

    checks = {result.name: result for result in results}

    assert not checks["works_required_columns"].passed
    assert not checks["valid_doi_format"].passed


def test_validation_does_not_modify_data(valid_datasets, config):
    """Validation must not change its input datasets."""

    originals = [
        dataset.copy(deep=True)
        for dataset in valid_datasets
    ]

    run_validation(*valid_datasets, config)

    for original, current in zip(originals, valid_datasets):
        pd.testing.assert_frame_equal(original, current)



def test_validation_report_success(tmp_path, valid_datasets, config):
    """Generate a report when all core checks pass."""

    from src.validation import write_validation_report

    results = run_validation(*valid_datasets, config)
    report_path = tmp_path / "validation_report.md"

    write_validation_report(
        results,
        output_path=str(report_path),
        dataset_mode="synthetic",
        official_reports_dir=tmp_path / "official",
    )

    assert report_path.exists()

    content = report_path.read_text(encoding="utf-8")

    assert "# Data Validation Report" in content
    assert f"Total checks: {len(results)}" in content
    assert f"Passed checks: {len(results)}" in content
    assert "Failed checks: 0" in content
    assert "**PASSED:**" in content
    assert "Synthetic test data only" in content


def test_validation_report_failure(tmp_path, valid_datasets, config):
    """Generate a blocked report when a critical check fails."""

    from src.validation import write_validation_report

    works, universities, links = valid_datasets

    works.loc[0, "doi"] = "invalid-doi"

    results = run_validation(
        works, universities, links, config
    )

    report_path = tmp_path / "validation_report.md"

    write_validation_report(
        results,
        output_path=str(report_path),
        dataset_mode="synthetic",
        official_reports_dir=tmp_path / "official",
    )

    content = report_path.read_text(encoding="utf-8")

    assert "Failed checks: 1" in content
    assert "Critical failures: 1" in content
    assert "| valid_doi_format | FAIL | 1 | Yes |" in content
    assert "**BLOCKED:**" in content


def test_validation_report_empty_results(tmp_path):
    """Reject an empty list of validation results."""

    from src.validation import write_validation_report

    report_path = tmp_path / "validation_report.md"

    with pytest.raises(ValueError, match="cannot be empty"):
        write_validation_report(
            [],
            output_path=str(report_path),
        )

    assert not report_path.exists()


def test_validation_report_invalid_mode(tmp_path):
    """Reject an unsupported dataset mode."""

    from src.validation import (
        ValidationResult,
        write_validation_report,
    )

    results = [
        ValidationResult(
            name="sample_check",
            passed=True,
            failing_rows=0,
            reason="Sample check",
        )
    ]

    with pytest.raises(ValueError, match="Invalid dataset mode"):
        write_validation_report(
            results,
            output_path=str(tmp_path / "validation_report.md"),
            dataset_mode="invalid",
        )



@pytest.mark.parametrize(
    "input_count, accepted, rejected, expected_pass, expected_difference",
    [
        (1000, 800, 200, True, 0),
        (1000, 800, 150, False, 50),
        (1000, 900, 200, False, 100),
        (0, 0, 0, True, 0),
    ],
)
def test_row_count_reconciliation(
    input_count,
    accepted,
    rejected,
    expected_pass,
    expected_difference,
):
    """Check balanced, missing, excess, and empty counts."""

    from src.validation import check_row_count_reconciliation

    result = check_row_count_reconciliation(
        input_count,
        accepted,
        rejected,
    )

    assert result.passed == expected_pass
    assert result.failing_rows == expected_difference


@pytest.mark.parametrize(
    "invalid_count",
    [-1, 1.5, "100", None, True],
)
def test_reconciliation_invalid_counts(invalid_count):
    """Reject invalid count values."""

    from src.validation import check_row_count_reconciliation

    with pytest.raises(ValueError):
        check_row_count_reconciliation(
            invalid_count, 80, 20
        )


@pytest.fixture
def reconciliation_records():
    """Create synthetic reconciliation metrics."""

    return [
        {
            "dataset": "openalex",
            "stage": "cleaning",
            "metric": "input",
            "count": 1000,
            "notes": "Extracted records",
        },
        {
            "dataset": "openalex",
            "stage": "cleaning",
            "metric": "accepted",
            "count": 800,
            "notes": "Retained records",
        },
        {
            "dataset": "openalex",
            "stage": "cleaning",
            "metric": "rejected",
            "count": 200,
            "notes": "Excluded records",
        },
    ]


def test_reconciliation_report_creation(
    tmp_path,
    reconciliation_records,
):
    """Verify CSV creation, schema, and saved counts."""

    from src.validation import write_reconciliation_report

    output_path = (
        tmp_path / "reports" / "row_count_reconciliation.csv"
    )

    write_reconciliation_report(
        reconciliation_records,
        output_path=str(output_path),
        dataset_mode="real",
    )

    assert output_path.exists()

    report = pd.read_csv(output_path)

    assert list(report.columns) == [
        "dataset",
        "stage",
        "metric",
        "count",
        "notes",
    ]

    assert len(report) == 3
    assert report["count"].tolist() == [1000, 800, 200]


def test_reconciliation_report_duplicate_metrics(
    tmp_path,
    reconciliation_records,
):
    """Reject duplicate composite keys."""

    from src.validation import write_reconciliation_report

    reconciliation_records.append(
        reconciliation_records[0].copy()
    )

    with pytest.raises(
        ValueError,
        match="Duplicate reconciliation metrics",
    ):
        write_reconciliation_report(
            reconciliation_records,
            output_path=str(tmp_path / "report.csv"),
        )


def test_reconciliation_report_missing_field(
    tmp_path,
    reconciliation_records,
):
    """Reject records with missing required fields."""

    from src.validation import write_reconciliation_report

    del reconciliation_records[0]["metric"]

    with pytest.raises(
        ValueError,
        match="Missing reconciliation field",
    ):
        write_reconciliation_report(
            reconciliation_records,
            output_path=str(tmp_path / "report.csv"),
        )


def test_reconciliation_report_negative_count(
    tmp_path,
    reconciliation_records,
):
    """Reject negative report counts."""

    from src.validation import write_reconciliation_report

    reconciliation_records[0]["count"] = -100

    with pytest.raises(ValueError):
        write_reconciliation_report(
            reconciliation_records,
            output_path=str(tmp_path / "report.csv"),
        )


def test_reconciliation_report_empty_records(tmp_path):
    """Reject empty reconciliation reports."""

    from src.validation import write_reconciliation_report

    with pytest.raises(
        ValueError,
        match="cannot be empty",
    ):
        write_reconciliation_report(
            [],
            output_path=str(tmp_path / "report.csv"),
        )



def test_calculate_sha256(tmp_path):
    """Verify SHA256 against a known reference hash."""

    from src.validation import calculate_sha256

    raw_file = tmp_path / "sample.txt"
    raw_file.write_bytes(b"abc")

    expected_hash = (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )

    assert calculate_sha256(str(raw_file)) == expected_hash


def test_file_integrity_valid(tmp_path):
    """An unchanged raw file must pass integrity validation."""

    from src.validation import (
        calculate_sha256,
        check_file_integrity,
    )

    raw_file = tmp_path / "sample.json"
    raw_file.write_text('{"id": 1}', encoding="utf-8")

    expected_hash = calculate_sha256(str(raw_file))

    result = check_file_integrity(
        str(raw_file),
        expected_hash,
    )

    assert result.passed
    assert result.failing_rows == 0


def test_file_integrity_modified(tmp_path):
    """Detect modifications made after recording the hash."""

    from src.validation import (
        calculate_sha256,
        check_file_integrity,
    )

    raw_file = tmp_path / "sample.json"
    raw_file.write_text('{"id": 1}', encoding="utf-8")

    original_hash = calculate_sha256(str(raw_file))

    raw_file.write_text('{"id": 2}', encoding="utf-8")

    result = check_file_integrity(
        str(raw_file),
        original_hash,
    )

    assert not result.passed
    assert result.failing_rows == 1
    assert "SHA256 mismatch" in result.reason


def test_file_integrity_missing(tmp_path):
    """Detect missing raw files."""

    from src.validation import check_file_integrity

    result = check_file_integrity(
        str(tmp_path / "missing.json"),
        "a" * 64,
    )

    assert not result.passed
    assert result.failing_rows == 1
    assert "missing" in result.reason.lower()


@pytest.mark.parametrize(
    "invalid_hash",
    ["invalid", "", "g" * 64, "a" * 63, None],
)
def test_file_integrity_invalid_hash(
    tmp_path,
    invalid_hash,
):
    """Reject invalid SHA256 values."""

    from src.validation import check_file_integrity

    raw_file = tmp_path / "sample.txt"
    raw_file.write_bytes(b"abc")

    result = check_file_integrity(
        str(raw_file),
        invalid_hash,
    )

    assert not result.passed
    assert result.failing_rows == 1
    assert "Invalid expected SHA256" in result.reason


def test_file_integrity_uppercase_hash(tmp_path):
    """Accept a valid uppercase hexadecimal hash."""

    from src.validation import (
        calculate_sha256,
        check_file_integrity,
    )

    raw_file = tmp_path / "sample.txt"
    raw_file.write_bytes(b"abc")

    expected_hash = calculate_sha256(str(raw_file)).upper()

    result = check_file_integrity(
        str(raw_file),
        expected_hash,
    )

    assert result.passed
    assert result.failing_rows == 0


def test_file_integrity_no_modification(tmp_path):
    """Ensure integrity validation never modifies raw files."""

    from src.validation import (
        calculate_sha256,
        check_file_integrity,
    )

    raw_file = tmp_path / "sample.txt"
    original_content = b"Original research data"

    raw_file.write_bytes(original_content)

    expected_hash = calculate_sha256(str(raw_file))

    check_file_integrity(str(raw_file), expected_hash)

    assert raw_file.read_bytes() == original_content



@pytest.fixture
def manifest_dataset(tmp_path):
    """Create a synthetic manifest and isolated raw file."""

    from src.validation import calculate_sha256

    raw_file = tmp_path / "data" / "raw" / "ror" / "sample.json"

    raw_file.parent.mkdir(parents=True, exist_ok=True)
    raw_file.write_text('{"id": 1}', encoding="utf-8")

    manifest = pd.DataFrame({
        "file": ["data/raw/ror/sample.json"],
        "source_url": ["https://example.com/sample.json"],
        "retrieved_at_utc": ["2026-01-01T10:00:00Z"],
        "sha256": [calculate_sha256(str(raw_file))],
        "rows": [1],
        "notes": ["Synthetic test file"],
    })

    return manifest, raw_file, tmp_path


def test_manifest_valid(manifest_dataset):
    """All manifest checks should pass for valid input."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    results = check_manifest_integrity(manifest, str(root))

    assert len(results) == 11
    assert all(result.passed for result in results)


def test_manifest_missing_column(manifest_dataset):
    """Reject a manifest with missing required columns."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    manifest = manifest.drop(columns=["sha256"])

    results = check_manifest_integrity(manifest, str(root))

    assert not results[0].passed
    assert "sha256" in results[0].reason


def test_manifest_empty(manifest_dataset):
    """Reject an empty manifest even when headers exist."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    results = check_manifest_integrity(
        manifest.iloc[0:0],
        str(root),
    )

    checks = {result.name: result for result in results}

    assert not checks["manifest_not_empty"].passed


def test_manifest_missing_value(manifest_dataset):
    """Detect missing required manifest values."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    manifest.loc[0, "source_url"] = None

    results = check_manifest_integrity(manifest, str(root))
    checks = {result.name: result for result in results}

    assert not checks["manifest_required_values"].passed
    assert checks["manifest_required_values"].failing_rows == 1


def test_manifest_duplicate_files(manifest_dataset):
    """Detect repeated file paths."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    manifest = pd.concat(
        [manifest, manifest],
        ignore_index=True,
    )

    results = check_manifest_integrity(manifest, str(root))
    checks = {result.name: result for result in results}

    assert not checks["manifest_unique_files"].passed
    assert checks["manifest_unique_files"].failing_rows == 2


def test_manifest_modified_file(manifest_dataset):
    """Detect a raw file modified after hashing."""

    from src.validation import check_manifest_integrity

    manifest, raw_file, root = manifest_dataset

    raw_file.write_text('{"id": 999}', encoding="utf-8")

    results = check_manifest_integrity(manifest, str(root))
    checks = {result.name: result for result in results}

    assert not checks["manifest_file_integrity"].passed
    assert checks["manifest_file_integrity"].failing_rows == 1


def test_manifest_missing_file(manifest_dataset):
    """Detect a registered raw file that no longer exists."""

    from src.validation import check_manifest_integrity

    manifest, raw_file, root = manifest_dataset

    raw_file.unlink()

    results = check_manifest_integrity(manifest, str(root))
    checks = {result.name: result for result in results}

    assert not checks["manifest_file_integrity"].passed
    assert checks["manifest_file_integrity"].failing_rows == 1


@pytest.mark.parametrize(
    "unsafe_path",
    [
        "../../config.yaml",
        "data/raw/../../config.yaml",
        "C:/Users/sample.txt",
        "/etc/passwd",
        "config.yaml",
        "data/raw/MANIFEST.csv",
        "data/raw",
        r"data\raw\ror\sample.json",
    ],
)
def test_manifest_unsafe_paths(
    manifest_dataset,
    unsafe_path,
):
    """Reject paths outside the permitted raw data scope."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    manifest.loc[0, "file"] = unsafe_path

    results = check_manifest_integrity(manifest, str(root))
    checks = {result.name: result for result in results}

    assert not checks["manifest_safe_paths"].passed
    assert checks["manifest_safe_paths"].failing_rows == 1
    assert not checks["manifest_file_integrity"].passed


def test_manifest_negative_rows(manifest_dataset):
    """Reject negative source record counts."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    manifest.loc[0, "rows"] = -1

    results = check_manifest_integrity(manifest, str(root))
    checks = {result.name: result for result in results}

    assert not checks["manifest_valid_row_counts"].passed


def test_manifest_duplicate_resolved_paths(manifest_dataset):
    """Detect different path strings resolving to the same file."""

    from src.validation import check_manifest_integrity

    manifest, _, root = manifest_dataset

    duplicate = manifest.copy()
    duplicate.loc[0, "file"] = "data/raw/ror/./sample.json"

    manifest = pd.concat(
        [manifest, duplicate],
        ignore_index=True,
    )

    results = check_manifest_integrity(manifest, str(root))
    checks = {result.name: result for result in results}

    assert not checks["manifest_unique_resolved_paths"].passed
    assert checks["manifest_unique_resolved_paths"].failing_rows == 1




def test_not_empty():
    """A dataset containing records must pass."""

    from src.validation import check_not_empty

    df = pd.DataFrame({"work_id": ["W001"]})

    assert check_not_empty(df).passed


@pytest.mark.parametrize(
    "dataset_index, check_name",
    [
        (0, "works_not_empty"),
        (1, "universities_not_empty"),
        (2, "links_not_empty"),
    ],
)
def test_empty_core_dataset(
    valid_datasets,
    config,
    dataset_index,
    check_name,
):
    """Empty core datasets must fail validation."""

    datasets = list(valid_datasets)

    datasets[dataset_index] = (
        datasets[dataset_index].iloc[0:0].copy()
    )

    results = run_validation(*datasets, config)
    checks = {result.name: result for result in results}

    assert not checks[check_name].passed
    assert checks[check_name].critical



@pytest.fixture
def additional_datasets():
    """Create synthetic additional project datasets."""

    return {
        "work_country": pd.DataFrame({
            "work_id": ["W001"],
            "country_code": ["US"],
        }),
        "work_topic": pd.DataFrame({
            "work_id": ["W001"],
            "topic": ["Medicine"],
        }),
        "university_yearly_stats": pd.DataFrame({
            "university_id": ["U001", "U002", "U001", "U002"],
            "publication_year": [2020, 2020, 2024, 2022],
            "works": [1, 1, 1, 1],
        }),
        "country_collaboration_stats": pd.DataFrame({
            "country_code": ["US"],
            "works": [1],
        }),
        "university_group_stats": pd.DataFrame({
            "group": ["Public"],
            "works": [3],
        }),
        "university_top_terms": pd.DataFrame({
            "university_id": ["U001"],
            "term": ["research"],
            "frequency": [3],
        }),
    }


def test_additional_datasets_valid(
    additional_datasets, valid_datasets, config
):
    """Valid additional datasets must pass."""

    from src.validation import validate_additional_datasets

    works, universities, _ = valid_datasets

    results = validate_additional_datasets(
        additional_datasets, works, universities, config
    )

    assert results
    assert all(result.passed for result in results)


def test_additional_dataset_missing(
    additional_datasets, valid_datasets, config
):
    """A missing required dataset must fail."""

    from src.validation import validate_additional_datasets

    works, universities, _ = valid_datasets

    del additional_datasets["work_country"]

    results = validate_additional_datasets(
        additional_datasets, works, universities, config
    )

    checks = {result.name: result for result in results}

    assert not checks["work_country_exists"].passed


@pytest.mark.parametrize(
    "table, column, value, check_name",
    [
        (
            "work_country", "country_code", "EG",
            "work_country_valid_countries",
        ),
        (
            "work_topic", "work_id", "W999",
            "work_topic_work_fk",
        ),
        (
            "university_yearly_stats", "publication_year", 1940,
            "university_yearly_stats_valid_years",
        ),
        (
            "country_collaboration_stats", "works", -1,
            "country_collaboration_stats_valid_counts",
        ),
        (
            "university_group_stats", "group", "Invalid",
            "university_group_stats_valid_groups",
        ),
        (
            "university_top_terms", "frequency", 0,
            "university_top_terms_positive_frequency",
        ),
    ],
)
def test_additional_datasets_invalid(
    additional_datasets,
    valid_datasets,
    config,
    table,
    column,
    value,
    check_name,
):
    """Detect invalid records in additional datasets."""

    from src.validation import validate_additional_datasets

    works, universities, _ = valid_datasets

    additional_datasets[table].loc[0, column] = value

    results = validate_additional_datasets(
        additional_datasets, works, universities, config
    )

    checks = {result.name: result for result in results}

    assert not checks[check_name].passed
    assert checks[check_name].failing_rows == 1


def test_empty_collaboration_dataset(
    additional_datasets, valid_datasets, config
):
    """No international collaboration can be a valid outcome."""

    from src.validation import validate_additional_datasets

    works, universities, _ = valid_datasets

    for table in [
        "work_country",
        "country_collaboration_stats",
    ]:
        additional_datasets[table] = (
            additional_datasets[table].iloc[0:0].copy()
        )

    results = validate_additional_datasets(
        additional_datasets, works, universities, config
    )

    assert all(result.passed for result in results)


@pytest.mark.parametrize("scenario, check_name", [
    ("uppercase_doi", "valid_doi_format"),
    ("duplicate_column", "works_required_columns"),
    ("missing_names", "university_has_name"),
    ("window", "valid_publication_year"),
    ("work_type", "valid_work_types"),
])
def test_core_review_regressions(valid_datasets, config, scenario, check_name):
    works, universities, links = valid_datasets
    if scenario == "uppercase_doi":
        works.loc[0, "doi"] = "10.1234/ABC"
    elif scenario == "duplicate_column":
        works = pd.concat([works, works[["work_id"]]], axis=1)
    elif scenario == "missing_names":
        universities.loc[0, ["name_ar", "name_en"]] = None
    elif scenario == "window":
        config["collection"].update(start_year=2021, end_year=2023)
    elif scenario == "work_type":
        config["collection"]["work_types"] = ["article"]
        works.loc[0, "work_type"] = "invalid"
    checks = {r.name: r for r in run_validation(works, universities, links, config)}
    assert not checks[check_name].passed


def test_numpy_reconciliation_counts(tmp_path):
    import numpy as np
    from src.validation import check_row_count_reconciliation, write_reconciliation_report
    assert check_row_count_reconciliation(np.int64(10), np.int64(8), np.int64(2)).passed
    path = tmp_path / "counts.csv"
    write_reconciliation_report([
        dict(dataset="openalex", stage="cleaning", metric="input", count=np.int64(10))
    ], str(path), official_reports_dir=tmp_path / "official")
    assert pd.read_csv(path)["count"].tolist() == [10]


def test_schema_precheck_logging(monkeypatch):
    from src.validation import check_unique, logger
    messages = []
    monkeypatch.setattr(logger, "info", lambda message, *args: messages.append(message % args))
    monkeypatch.setattr(logger, "warning", lambda message, *args: messages.append(message % args))
    result = check_unique(pd.DataFrame({"id": [1, 1]}), ["id"], "duplicate_test")
    assert not result.passed
    assert len(messages) == 1
    assert "Validation failed" in messages[0]


@pytest.mark.parametrize("table,column,value,check", [
    (0, "source_refs", "not json", "valid_source_refs"),
    (0, "field_sources", "[]", "valid_field_sources"),
    (1, "raw_ref", "[]", "valid_university_raw_ref"),
])
def test_invalid_provenance(valid_datasets, config, table, column, value, check):
    valid_datasets[table].loc[0, column] = value
    results = run_validation(*valid_datasets, config)
    assert not {r.name: r for r in results}[check].passed


@pytest.mark.parametrize("timestamp", ["not-a-date", "2026-01-01T10:00:00+02:00", "2026-01-01T10:00:00"])
def test_manifest_invalid_timestamp(manifest_dataset, timestamp):
    from src.validation import check_manifest_integrity
    manifest, _, root = manifest_dataset
    manifest.loc[0, "retrieved_at_utc"] = timestamp
    assert not {r.name: r for r in check_manifest_integrity(manifest, str(root))}["manifest_utc_timestamps"].passed


def test_manifest_registration(manifest_dataset):
    from src.validation import check_manifest_integrity
    manifest, raw, root = manifest_dataset
    (raw.parent / ".gitkeep").touch()
    (root / "data/raw/MANIFEST.csv").touch()
    assert all(r.passed for r in check_manifest_integrity(manifest, str(root)))
    (raw.parent / "extra.json").touch()
    assert not {r.name: r for r in check_manifest_integrity(manifest, str(root))}["manifest_registered_files"].passed


def test_manifest_secret_parameter(manifest_dataset):
    from src.validation import check_manifest_integrity
    manifest, _, root = manifest_dataset
    manifest.loc[0, "source_url"] += "?api_key=synthetic-test-secret"
    result = {r.name: r for r in check_manifest_integrity(manifest, str(root))}["manifest_secret_parameters"]
    assert not result.passed
    assert "synthetic-test-secret" not in result.reason


@pytest.mark.parametrize("scenario", ["valid", "wrong_yearly", "missing_yearly", "wrong_country"])
def test_aggregate_consistency(additional_datasets, valid_datasets, scenario):
    from src.validation import check_aggregate_consistency

    works, _, links = valid_datasets
    if scenario == "wrong_yearly":
        additional_datasets["university_yearly_stats"].loc[0, "works"] = 999
    elif scenario == "missing_yearly":
        additional_datasets["university_yearly_stats"] = additional_datasets["university_yearly_stats"].iloc[1:]
    elif scenario == "wrong_country":
        additional_datasets["country_collaboration_stats"].loc[0, "works"] = 42
    results = check_aggregate_consistency(additional_datasets, works, links)
    assert len(results) == 2
    assert all(r.passed for r in results) == (scenario == "valid")


@pytest.mark.parametrize("scenario", ["valid", "synthetic", "empty", "missing", "critical", "noncritical"])
def test_publication_gate(config, scenario):
    from src.validation import ValidationResult, publication_gate

    required = {f"check_{i}" for i in range(8)}
    results = [ValidationResult(name, True, 0, "ok") for name in sorted(required)]
    mode = "synthetic" if scenario == "synthetic" else "real"
    if scenario == "empty":
        results = []
    elif scenario == "missing":
        results[0] = ValidationResult("unrelated", True, 0, "ok")
    elif scenario in {"critical", "noncritical"}:
        results[0] = ValidationResult(results[0].name, False, 1, "bad", critical=scenario == "critical")
    allowed, reasons = publication_gate(results, config, mode, required)
    assert allowed == (scenario == "valid")
    assert bool(reasons) == (scenario != "valid")



@pytest.mark.parametrize(
    "publication_date,date_precision,publication_year",
    [
        ("2022-02-30", "day", 2022),
        ("2020", "month", 2020),
        ("2020-05-15", "day", 2021),
    ],
)
def test_invalid_publication_date_consistency(
    valid_datasets,
    publication_date,
    date_precision,
    publication_year,
):
    from src.validation import check_publication_date

    works, _, _ = valid_datasets

    works.loc[0, "publication_date"] = publication_date
    works.loc[0, "date_precision"] = date_precision
    works.loc[0, "publication_year"] = publication_year

    result = check_publication_date(works)

    assert not result.passed
    assert result.failing_rows == 1

@pytest.mark.parametrize(
    "passed,failing_rows",
    [
        (True, 15),
        ("false", 0),
        (True, -1),
        (True, "0"),
        (True, False),
    ],
)
def test_publication_gate_rejects_malformed_results(
    config,
    passed,
    failing_rows,
):
    from src.validation import (
        ValidationResult,
        publication_gate,
    )

    required = {f"check_{i}" for i in range(8)}

    results = [
        ValidationResult(name, True, 0, "ok")
        for name in sorted(required)
    ]

    results[0] = ValidationResult(
        results[0].name,
        passed,
        failing_rows,
        "Malformed validation evidence",
    )

    allowed, reasons = publication_gate(
        results,
        config,
        "real",
        required,
    )

    assert not allowed
    assert reasons


def test_synthetic_report_preserves_official_report(tmp_path, monkeypatch):
    from src.validation import ValidationResult, write_validation_report

    monkeypatch.chdir(tmp_path)
    official = tmp_path / "reports" / "validation_report.md"
    official.parent.mkdir()
    official.write_text("Official report", encoding="utf-8")
    results = [ValidationResult("example", True, 0, "ok")]

    write_validation_report(results)

    safe_report = tmp_path / "demo" / "synthetic_reports" / "validation_report.md"
    assert "Synthetic test data only" in safe_report.read_text(encoding="utf-8")
    assert official.read_text(encoding="utf-8") == "Official report"



@pytest.mark.parametrize("mode", ["validation", "reconciliation"])
def test_synthetic_reports_block_custom_official_path(tmp_path, mode):
    from src.validation import ValidationResult, write_validation_report, write_reconciliation_report

    official_dir = tmp_path / "custom_reports"
    official_dir.mkdir()
    filename = "validation_report.md" if mode == "validation" else "row_count_reconciliation.csv"
    target = official_dir / filename
    target.write_text("Official content", encoding="utf-8")

    with pytest.raises(ValueError, match="Synthetic reports"):
        if mode == "validation":
            write_validation_report(
                [ValidationResult("example", True, 0, "ok")],
                output_path=str(target),
                dataset_mode="synthetic",
                official_reports_dir=official_dir,
            )
        else:
            write_reconciliation_report(
                [{"dataset": "openalex", "stage": "cleaning", "metric": "input_count", "count": 10}],
                output_path=str(target),
                dataset_mode="synthetic",
                official_reports_dir=official_dir,
            )

    assert target.read_text(encoding="utf-8") == "Official content"



@pytest.mark.parametrize("scenario", ["numeric_work_id", "invalid_founding_year"])
def test_core_rejects_invalid_handoff_types(valid_datasets, config, scenario):
    works, universities, links = valid_datasets

    if scenario == "numeric_work_id":
        mapping = {value: i + 1 for i, value in enumerate(works["work_id"])}
        works["work_id"] = works["work_id"].map(mapping)
        links["work_id"] = links["work_id"].map(mapping)
    else:
        universities["founding_year"] = universities["founding_year"].astype(object)
        universities.loc[0, "founding_year"] = "unknown"

    expected = (
        {"valid_work_id_type": len(works), "valid_link_work_id_type": len(links)}
        if scenario == "numeric_work_id"
        else {"valid_founding_year": 1}
    )
    checks = {result.name: result for result in run_validation(works, universities, links, config)}
    for name, count in expected.items():
        assert not checks[name].passed
        assert checks[name].failing_rows == count



def test_publication_year_floor_cannot_be_lowered(config):
    from src.validation import _publication_year_bounds

    config["validation"]["min_publication_year"] = 1900
    minimum, maximum = _publication_year_bounds(config)

    assert minimum == 1950
    assert maximum >= minimum



@pytest.mark.parametrize("section,key,value", [("validation", "min_publication_year", "1950"), ("validation", "min_publication_year", True), ("collection", "start_year", 2000.5), ("collection", "end_year", "2025"), ("collection", "end_year", False)])
def test_invalid_year_configuration(config, section, key, value):
    from src.validation import _publication_year_bounds

    config[section][key] = value
    with pytest.raises(ValueError, match=key):
        _publication_year_bounds(config)



@pytest.mark.parametrize("work_types", ["article", [], [123], [" "]])
def test_direct_validation_rejects_invalid_work_types(valid_datasets, config, work_types):
    config["collection"]["work_types"] = work_types
    with pytest.raises(ValueError, match="work_types"):
        run_validation(*valid_datasets, config)



def test_nullable_founding_year_is_accepted(valid_datasets, config):
    works, universities, links = valid_datasets
    universities["founding_year"] = universities["founding_year"].astype("Int64")
    universities.loc[0, "founding_year"] = pd.NA
    results = run_validation(works, universities, links, config)
    result = next(r for r in results if r.name == "valid_founding_year")
    assert result.passed
    assert result.failing_rows == 0


@pytest.mark.parametrize("writer_name,filename,payload", [
    ("write_validation_report", "validation_report.md", "validation"),
    ("write_reconciliation_report", "row_count_reconciliation.csv", "reconciliation"),
])
def test_synthetic_writer_requires_context_for_explicit_path(
    tmp_path, writer_name, filename, payload, reconciliation_records
):
    from src import validation

    writer = getattr(validation, writer_name)
    records = (
        [validation.ValidationResult("example", True, 0, "ok")]
        if payload == "validation"
        else reconciliation_records
    )
    target = tmp_path / "custom_official" / filename
    target.parent.mkdir()
    target.write_text("Official content", encoding="utf-8")

    with pytest.raises(ValueError, match="official_reports_dir"):
        writer(records, output_path=target)

    assert target.read_text(encoding="utf-8") == "Official content"


def test_default_synthetic_reconciliation_report(tmp_path, monkeypatch, reconciliation_records):
    from src.validation import write_reconciliation_report

    monkeypatch.chdir(tmp_path)
    target = tmp_path / "demo" / "synthetic_reports" / "row_count_reconciliation.csv"
    write_reconciliation_report(reconciliation_records)
    assert pd.read_csv(target)["count"].tolist() == [1000, 800, 200]


@pytest.mark.parametrize("table,column,value,check", [
    (0, "title", 23, "valid_title_type"),
    (0, "abstract", False, "valid_abstract_type"),
    (0, "work_type", 7, "valid_work_type_type"),
    (0, "doi", 45, "valid_doi_type"),
    (0, "publication_date", 2020, "valid_publication_date_type"),
    (0, "publication_year", "2020", "valid_publication_year_type"),
    (0, "citation_count", 10.0, "valid_citation_count_type"),
    (1, "name_ar", 12, "valid_name_ar_type"),
    (1, "name_en", 12, "valid_name_en_type"),
    (1, "founding_year", "1908.0", "valid_founding_year"),
    (1, "founding_year", 1908.0, "valid_founding_year"),
    (1, "founding_year", True, "valid_founding_year"),
])
def test_candidate_rejects_invalid_scalar_types(valid_datasets, config, table, column, value, check):
    frame = valid_datasets[table]
    frame[column] = frame[column].astype(object)
    frame.loc[0, column] = value
    checks = {result.name: result for result in run_validation(*valid_datasets, config)}
    assert not checks[check].passed
    assert checks[check].failing_rows == 1


def test_nullable_candidate_text_stays_nullable_with_work_types(valid_datasets, config):
    works, universities, links = valid_datasets
    config["collection"]["work_types"] = ["article"]
    works.loc[0, ["doi", "title", "publication_date", "abstract", "work_type"]] = None
    universities.loc[0, "name_ar"] = None

    assert all(result.passed for result in run_validation(works, universities, links, config))


@pytest.mark.parametrize("section,value,field", [
    ("collection", None, "collection"),
    ("collection", [], "collection"),
    ("validation", [], "validation"),
    ("collection", {"end_year": 9999}, "end_year"),
    ("collection", {"start_year": 0}, "start_year"),
    ("collection", {"start_year": 1949}, "start_year"),
    ("collection", {"start_year": 2000, "end_year": 1999}, "year range"),
    ("collection", {"crossref_strategy": True}, "crossref_strategy"),
])
def test_direct_validators_reject_invalid_configuration(
    valid_datasets, additional_datasets, config, section, value, field
):
    from src.validation import validate_additional_datasets

    config[section] = value
    with pytest.raises(ValueError, match=field):
        run_validation(*valid_datasets, config)
    with pytest.raises(ValueError, match=field):
        validate_additional_datasets(additional_datasets, *valid_datasets[:2], config)


@pytest.mark.parametrize("table,column,value", [
    ("work_topic", "topic", 23),
    ("university_top_terms", "term", True),
    ("university_yearly_stats", "publication_year", "2020"),
    ("country_collaboration_stats", "works", 1.0),
])
def test_additional_candidate_scalar_types(additional_datasets, valid_datasets, config, table, column, value):
    from src.validation import validate_additional_datasets

    frame = additional_datasets[table]
    frame[column] = frame[column].astype(object)
    frame.loc[0, column] = value
    results = validate_additional_datasets(additional_datasets, *valid_datasets[:2], config)
    result = next(result for result in results if result.name == f"{table}_valid_scalar_types")
    assert not result.passed
    assert result.failing_rows == 1
