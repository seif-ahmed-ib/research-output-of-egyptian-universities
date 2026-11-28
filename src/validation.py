
"""Data validation utilities for Project 23."""

from dataclasses import dataclass
from datetime import datetime, timezone
import re
import json
from numbers import Integral

import pandas as pd

from src.logging_utils import get_logger


logger = get_logger(__name__)


@dataclass(frozen=True)
class ValidationResult:
    """Represent the result of a single validation check."""

    name: str
    passed: bool
    failing_rows: int
    reason: str
    critical: bool = True


def _missing_mask(series: pd.Series) -> pd.Series:
    """Identify null values and empty or whitespace-only strings."""

    return series.isna() | (
        series.astype("string").str.strip().eq("").fillna(False)
    )


def _build_result(
    name: str,
    failing_rows: int,
    reason: str,
    critical: bool = True,
    passed: bool | None = None,
    log: bool = True,
) -> ValidationResult:
    """Create and log a validation result."""

    if passed is None:
        passed = failing_rows == 0

    result = ValidationResult(
        name=name,
        passed=passed,
        failing_rows=failing_rows,
        reason=reason,
        critical=critical,
    )

    if not log:
        return result

    if result.passed:
        logger.info("Validation passed: %s", name)
    else:
        logger.warning(
            "Validation failed: %s | failing rows: %d",
            name,
            failing_rows,
        )

    return result


def check_required_columns(
    df: pd.DataFrame,
    columns: list[str],
    name: str = "required_columns",
    *,
    log_success: bool = True,
) -> ValidationResult:
    """Check whether all required columns exist."""

    missing = [
        column for column in columns
        if column not in df.columns
    ]

    duplicates = df.columns[df.columns.duplicated()].unique().tolist()
    problems = []
    if missing:
        problems.append(f"Missing columns: {', '.join(missing)}")
    if duplicates:
        problems.append(f"Duplicate column labels: {duplicates}")

    return _build_result(
        name=name,
        failing_rows=len(df) if problems else 0,
        reason="; ".join(problems) if problems else "All required columns exist",
        passed=not problems,
        log=log_success or bool(problems),
    )


def check_not_null(
    df: pd.DataFrame,
    columns: list[str],
    name: str = "not_null",
) -> ValidationResult:
    """Check required values for nulls and blank strings."""

    schema = check_required_columns(df, columns, name, log_success=False)

    if not schema.passed:
        return schema

    mask = pd.Series(False, index=df.index)

    for column in columns:
        mask |= _missing_mask(df[column])

    return _build_result(
        name=name,
        failing_rows=int(mask.sum()),
        reason=f"Required values: {', '.join(columns)}",
    )


def check_unique(
    df: pd.DataFrame,
    columns: list[str],
    name: str = "unique_values",
    ignore_null: bool = False,
) -> ValidationResult:
    """Check uniqueness of single or composite keys."""

    schema = check_required_columns(df, columns, name, log_success=False)

    if not schema.passed:
        return schema

    candidate = df

    if ignore_null:
        mask = pd.Series(False, index=df.index)

        for column in columns:
            mask |= _missing_mask(df[column])

        candidate = df.loc[~mask]

    duplicates = candidate.duplicated(
        subset=columns,
        keep=False,
    )

    return _build_result(
        name=name,
        failing_rows=int(duplicates.sum()),
        reason=f"Unique key: {', '.join(columns)}",
    )


def check_allowed_values(
    df: pd.DataFrame,
    column: str,
    allowed: set[str],
    name: str = "allowed_values",
    nullable: bool = False,
) -> ValidationResult:
    """Check values against an allowed set."""

    schema = check_required_columns(df, [column], name, log_success=False)

    if not schema.passed:
        return schema

    missing = _missing_mask(df[column])

    invalid = ~df[column].isin(allowed)

    if nullable:
        invalid &= ~missing
    else:
        invalid |= missing

    return _build_result(
        name=name,
        failing_rows=int(invalid.sum()),
        reason=f"Allowed values for {column}: {sorted(allowed)}",
    )


def check_non_negative(
    df: pd.DataFrame,
    column: str,
    name: str = "non_negative",
    nullable: bool = True,
    integer_only: bool = False,
) -> ValidationResult:
    """Check numeric values for validity and non-negativity."""

    schema = check_required_columns(df, [column], name, log_success=False)

    if not schema.passed:
        return schema

    missing = _missing_mask(df[column])

    numeric = pd.to_numeric(
        df[column],
        errors="coerce",
    )

    invalid = (
        numeric.isna()
        | numeric.isin([float("inf"), float("-inf")])
        | numeric.lt(0).fillna(False)
        | df[column].map(lambda value: isinstance(value, bool))
    )

    if integer_only:
        invalid |= numeric.mod(1).ne(0).fillna(False)

    if nullable:
        invalid &= ~missing
    else:
        invalid |= missing

    return _build_result(
        name=name,
        failing_rows=int(invalid.sum()),
        reason=f"{column} must be a valid non-negative number",
    )



def check_doi_format(
    df: pd.DataFrame,
    column: str = "doi",
    name: str = "valid_doi_format",
    nullable: bool = True,
) -> ValidationResult:
    """Check the syntax of normalized DOI values."""

    schema = check_required_columns(df, [column], name, log_success=False)

    if not schema.passed:
        return schema

    missing = _missing_mask(df[column])
    values = df[column].astype("string")

    pattern = re.compile(r"10\.[0-9]{4,9}/\S+")

    valid = (values.str.fullmatch(pattern) & values.eq(values.str.lower())).fillna(False)
    invalid = ~valid

    if nullable:
        invalid &= ~missing
    else:
        invalid |= missing

    return _build_result(
        name=name,
        failing_rows=int(invalid.sum()),
        reason="DOI must follow the expected DOI syntax and lowercase form",
    )


def check_publication_year(
    df: pd.DataFrame,
    column: str = "publication_year",
    min_year: int = 1950,
    max_year: int | None = None,
    name: str = "valid_publication_year",
) -> ValidationResult:
    """Check publication years against the permitted range."""

    if max_year is None:
        max_year = datetime.now(timezone.utc).year

    if min_year > max_year:
        raise ValueError("Invalid publication year range")

    schema = check_required_columns(df, [column], name, log_success=False)

    if not schema.passed:
        return schema

    years = pd.to_numeric(
        df[column],
        errors="coerce",
    )

    invalid = (
        _missing_mask(df[column])
        | years.isna()
        | ~years.between(min_year, max_year)
        | years.mod(1).ne(0).fillna(True)
    )

    return _build_result(
        name=name,
        failing_rows=int(invalid.sum()),
        reason=f"Publication year must be between {min_year} and {max_year}",
    )


def check_foreign_key(
    df: pd.DataFrame,
    column: str,
    reference_df: pd.DataFrame,
    reference_column: str,
    name: str = "foreign_key_integrity",
    nullable: bool = False,
) -> ValidationResult:
    """Check whether foreign keys reference existing records."""

    schema = check_required_columns(df, [column], name, log_success=False)

    if not schema.passed:
        return schema

    reference_schema = check_required_columns(
        reference_df,
        [reference_column],
        name,
        log_success=False,
    )

    if not reference_schema.passed:
        return _build_result(
            name=name,
            failing_rows=len(df),
            reason=f"Missing reference column: {reference_column}",
            passed=False,
        )

    reference_values = reference_df.loc[
        ~_missing_mask(reference_df[reference_column]),
        reference_column,
    ]

    missing = _missing_mask(df[column])
    invalid = ~df[column].isin(reference_values)

    if nullable:
        invalid &= ~missing
    else:
        invalid |= missing

    return _build_result(
        name=name,
        failing_rows=int(invalid.sum()),
        reason=f"{column} must reference {reference_column}",
    )



def check_publication_date(
    df: pd.DataFrame,
    name: str = "publication_date_consistency",
    nullable: bool = True,
) -> ValidationResult:
    """Check publication date format, precision, and year consistency."""

    columns = [
        "publication_date",
        "publication_year",
        "date_precision",
    ]

    schema = check_required_columns(df, columns, name, log_success=False)

    if not schema.passed:
        return schema

    patterns = {
        "year": (r"[0-9]{4}", "%Y"),
        "month": (r"[0-9]{4}-[0-9]{2}", "%Y-%m"),
        "day": (r"[0-9]{4}-[0-9]{2}-[0-9]{2}", "%Y-%m-%d"),
    }

    failing_rows = 0

    for date_value, year, precision in df[columns].itertuples(
        index=False,
        name=None,
    ):
        if pd.isna(precision) or precision not in patterns:
            failing_rows += 1
            continue

        if pd.isna(date_value) or not str(date_value).strip():
            if not nullable:
                failing_rows += 1
            continue

        pattern, date_format = patterns[precision]

        if not isinstance(date_value, str):
            failing_rows += 1
            continue

        if re.fullmatch(pattern, date_value) is None:
            failing_rows += 1
            continue

        try:
            parsed_date = datetime.strptime(
                date_value,
                date_format,
            )

            numeric_year = float(year)

            if parsed_date.year != numeric_year:
                failing_rows += 1

        except (ValueError, TypeError, OverflowError):
            failing_rows += 1

    return _build_result(
        name=name,
        failing_rows=failing_rows,
        reason=(
            "Publication date must match its declared "
            "precision and publication year"
        ),
    )


def check_column_equality(
    df: pd.DataFrame,
    first_column: str,
    second_column: str,
    name: str = "column_equality",
) -> ValidationResult:
    """Check that two required columns contain equal values."""

    schema = check_required_columns(
        df,
        [first_column, second_column],
        name,
        log_success=False,
    )

    if not schema.passed:
        return schema

    first = df[first_column]
    second = df[second_column]

    invalid = (
        _missing_mask(first)
        | _missing_mask(second)
        | ~first.eq(second).fillna(False)
    )

    return _build_result(
        name=name,
        failing_rows=int(invalid.sum()),
        reason=f"{first_column} must equal {second_column}",
    )



def _publication_year_bounds(config: dict) -> tuple[int, int]:
    """Apply the configured collection window within the course bounds."""
    minimum = config["validation"]["min_publication_year"]
    maximum = datetime.now(timezone.utc).year
    collection = config.get("collection", {})
    if collection.get("start_year") is not None:
        minimum = max(minimum, collection["start_year"])
    if collection.get("end_year") is not None:
        maximum = min(maximum, collection["end_year"])
    if minimum > maximum:
        raise ValueError("Invalid publication year range")
    return minimum, maximum


def check_provenance_json(df, column, container, name):
    """Require nonempty serialized provenance containers."""
    schema = check_required_columns(df, [column], name, log_success=False)
    if not schema.passed:
        return schema

    def valid(value):
        try:
            parsed = json.loads(value)
            return isinstance(parsed, container) and bool(parsed)
        except (TypeError, ValueError):
            return False

    return _build_result(
        name,
        sum(not valid(value) for value in df[column]),
        f"{column} must contain nonempty JSON {container.__name__}",
    )


def run_validation(
    works: pd.DataFrame,
    universities: pd.DataFrame,
    work_university: pd.DataFrame,
    config: dict,
) -> list[ValidationResult]:
    """Run initial validation checks on the three core datasets."""

    logger.info("Starting core dataset validation")

    results: list[ValidationResult] = []

    min_year, max_year = _publication_year_bounds(config)

    works_columns = [
        "work_id",
        "doi",
        "title",
        "publication_date",
        "publication_year",
        "date_precision",
        "work_type",
        "abstract",
        "citation_count",
        "source_presence",
        "source_refs",
        "field_sources",
        "topics",
    ]

    university_columns = [
        "university_id",
        "ror_id",
        "name_ar",
        "name_en",
        "founding_year",
        "university_group",
        "country_code",
        "raw_ref",
    ]

    link_columns = [
        "work_id",
        "university_id",
    ]

    results.extend([
        check_not_empty(works, "works_not_empty"),
        check_not_empty(universities, "universities_not_empty"),
        check_not_empty(work_university, "links_not_empty"),
    ])

    # 1. Required schema checks.

    results.extend([
        check_required_columns(
            works,
            works_columns,
            "works_required_columns",
        ),
        check_required_columns(
            universities,
            university_columns,
            "universities_required_columns",
        ),
        check_required_columns(
            work_university,
            link_columns,
            "links_required_columns",
        ),
    ])

    # 2. Works validation.

    results.extend([
        check_not_null(
            works,
            [
                "work_id",
                "publication_year",
                "date_precision",
                "source_presence",
                "source_refs",
                "field_sources",
            ],
            "works_required_values",
        ),
        check_unique(
            works,
            ["work_id"],
            "unique_work_ids",
        ),
        check_doi_format(
            works,
            name="valid_doi_format",
            nullable=True,
        ),
        check_unique(
            works,
            ["doi"],
            "unique_non_null_dois",
            ignore_null=True,
        ),
        check_publication_year(
            works,
            min_year=min_year,
            max_year=max_year,
        ),
        check_publication_date(works),
        check_non_negative(
            works,
            "citation_count",
            "valid_citation_counts",
            nullable=True,
            integer_only=True,
        ),
        check_allowed_values(
            works,
            "source_presence",
            {"both", "openalex_only", "crossref_only"},
            "valid_source_presence",
        ),
    ])

    work_types = config.get("collection", {}).get("work_types")
    if work_types is not None:
        results.append(check_allowed_values(
            works, "work_type", set(work_types), "valid_work_types"
        ))

    # 3. Universities validation.

    results.extend([
        check_not_null(
            universities,
            [
                "university_id",
                "ror_id",
                "university_group",
                "country_code",
                "raw_ref",
            ],
            "universities_required_values",
        ),
        check_unique(
            universities,
            ["university_id"],
            "unique_university_ids",
        ),
        check_unique(
            universities,
            ["ror_id"],
            "unique_ror_ids",
        ),
        check_column_equality(
            universities,
            "university_id",
            "ror_id",
            "university_identity_consistency",
        ),
        check_allowed_values(
            universities,
            "university_group",
            {"Public", "Private", "National", "Unknown"},
            "valid_university_groups",
        ),
        check_allowed_values(
            universities,
            "country_code",
            {"EG"},
            "egyptian_universities_only",
        ),
    ])

    name_schema = check_required_columns(
        universities, ["name_ar", "name_en"],
        "university_has_name", log_success=False,
    )
    if not name_schema.passed:
        results.append(name_schema)
    else:
        missing_names = (
            _missing_mask(universities["name_ar"])
            & _missing_mask(universities["name_en"])
        )
        results.append(_build_result(
            name="university_has_name",
            failing_rows=int(missing_names.sum()),
            reason="At least one observed university name is required",
        ))

    results.extend([
        check_provenance_json(works, "source_refs", list, "valid_source_refs"),
        check_provenance_json(works, "field_sources", dict, "valid_field_sources"),
        check_provenance_json(universities, "raw_ref", list, "valid_university_raw_ref"),
    ])

    # 4. Relationship validation.

    results.extend([
        check_not_null(
            work_university,
            link_columns,
            "links_required_values",
        ),
        check_unique(
            work_university,
            link_columns,
            "unique_work_university_pairs",
        ),
        check_foreign_key(
            work_university,
            "work_id",
            works,
            "work_id",
            "valid_work_foreign_keys",
        ),
        check_foreign_key(
            work_university,
            "university_id",
            universities,
            "university_id",
            "valid_university_foreign_keys",
        ),
    ])

    passed_count = sum(result.passed for result in results)
    failed_count = len(results) - passed_count

    logger.info(
        "Core validation completed | checks=%d | passed=%d | failed=%d",
        len(results),
        passed_count,
        failed_count,
    )

    return results



def write_validation_report(
    results: list[ValidationResult],
    output_path: str = "reports/validation_report.md",
    dataset_mode: str = "synthetic",
) -> None:
    """Write validation results to a Markdown report."""

    from pathlib import Path

    if not results:
        raise ValueError("Validation results cannot be empty")

    if dataset_mode not in {"synthetic", "real"}:
        raise ValueError("Invalid dataset mode")

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    total = len(results)
    passed = sum(result.passed for result in results)
    failed = total - passed

    critical_failures = sum(
        not result.passed and result.critical
        for result in results
    )

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S UTC"
    )

    def escape_cell(value):
        """Escape Markdown table separators and line breaks."""

        return (
            str(value)
            .replace("|", "\\|")
            .replace("\r", " ")
            .replace("\n", " ")
        )

    lines = [
        "# Data Validation Report",
        "",
        "## Project Information",
        "",
        "- Project: Research Output of Egyptian Universities",
        "- Project Number: 23",
        f"- Generated at: {timestamp}",
        f"- Dataset mode: {dataset_mode}",
        "",
        "## Validation Summary",
        "",
        f"- Total checks: {total}",
        f"- Passed checks: {passed}",
        f"- Failed checks: {failed}",
        f"- Critical failures: {critical_failures}",
        "",
        "## Detailed Results",
        "",
        "| Check | Passed | Failing Rows | Critical | Reason |",
        "|---|---|---:|---|---|",
    ]

    for result in results:
        lines.append(
            f"| {escape_cell(result.name)} "
            f"| {'PASS' if result.passed else 'FAIL'} "
            f"| {result.failing_rows} "
            f"| {'Yes' if result.critical else 'No'} "
            f"| {escape_cell(result.reason)} |"
        )

    lines.extend([
        "",
        "## Validation Decision",
        "",
    ])

    if critical_failures:
        lines.append(
            "**BLOCKED:** Critical validation failures detected."
        )

    elif failed:
        lines.append(
            "**REVIEW REQUIRED:** Non-critical failures detected."
        )

    else:
        lines.append(
            "**PASSED:** All executed validation checks passed."
        )

    lines.extend([
        "",
        "Passing this report does not independently authorize "
        "final publishing. All required validation, integrity "
        "and reconciliation checks must be completed.",
    ])

    if dataset_mode == "synthetic":
        lines.extend([
            "",
            "> Synthetic test data only. "
            "Not evidence of real research data quality.",
        ])

    path.write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )

    logger.info(
        "Validation report generated | checks=%d | failed=%d",
        total,
        failed,
    )



def check_row_count_reconciliation(
    input_count: int,
    accepted_count: int,
    rejected_count: int,
    name: str = "row_count_reconciliation",
) -> ValidationResult:
    """Check whether all input occurrences are accounted for."""

    counts = {
        "input_count": input_count,
        "accepted_count": accepted_count,
        "rejected_count": rejected_count,
    }

    for field, value in counts.items():
        if not isinstance(value, Integral) or isinstance(value, bool) or value < 0:
            raise ValueError(
                f"{field} must be a non-negative integer"
            )

    accounted_count = accepted_count + rejected_count
    difference = input_count - accounted_count

    if difference == 0:
        status = "All input occurrences accounted for"
    elif difference > 0:
        status = "Unaccounted input occurrences"
    else:
        status = "More occurrences reported than received"

    reason = (
        f"{status}; "
        f"input={input_count}, "
        f"accepted={accepted_count}, "
        f"rejected={rejected_count}, "
        f"difference={difference}"
    )

    return _build_result(
        name=name,
        failing_rows=abs(difference),
        reason=reason,
        passed=difference == 0,
    )



def write_reconciliation_report(
    records: list[dict],
    output_path: str = "reports/row_count_reconciliation.csv",
) -> None:
    """Write row count reconciliation metrics to a CSV report."""

    from pathlib import Path

    columns = [
        "dataset",
        "stage",
        "metric",
        "count",
        "notes",
    ]

    required_fields = columns[:4]

    if not records:
        raise ValueError("Reconciliation records cannot be empty")

    for record in records:

        for field in required_fields:
            if field not in record:
                raise ValueError(
                    f"Missing reconciliation field: {field}"
                )

        for field in ["dataset", "stage", "metric"]:
            value = record[field]

            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"{field} must be a non-empty string"
                )

        count = record["count"]

        if not isinstance(count, Integral) or isinstance(count, bool) or count < 0:
            raise ValueError(
                "Reconciliation count must be a non-negative integer"
            )

    report = pd.DataFrame(records, columns=columns)

    key_columns = [
        "dataset",
        "stage",
        "metric",
    ]

    if report.duplicated(subset=key_columns).any():
        raise ValueError("Duplicate reconciliation metrics")

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    report.to_csv(
        path,
        index=False,
        encoding="utf-8",
    )

    logger.info(
        "Reconciliation report generated | metrics=%d",
        len(report),
    )



def calculate_sha256(file_path: str) -> str:
    """Calculate the SHA256 hash of a file without modifying it."""

    import hashlib
    from pathlib import Path

    path = Path(file_path)
    hasher = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            hasher.update(chunk)

    return hasher.hexdigest()


def check_file_integrity(
    file_path: str,
    expected_hash: str,
    name: str = "raw_file_integrity",
) -> ValidationResult:
    """Compare a raw file against its recorded SHA256 hash."""

    from pathlib import Path

    path = Path(file_path)

    if (
        not isinstance(expected_hash, str)
        or re.fullmatch(r"[0-9a-fA-F]{64}", expected_hash) is None
    ):
        return _build_result(
            name=name,
            failing_rows=1,
            reason="Invalid expected SHA256 hash",
        )

    if not path.is_file():
        return _build_result(
            name=name,
            failing_rows=1,
            reason=f"Raw file missing or not a file: {path.name}",
        )

    try:
        actual_hash = calculate_sha256(file_path)

    except OSError:
        return _build_result(
            name=name,
            failing_rows=1,
            reason=f"Unable to read raw file: {path.name}",
        )

    matches = actual_hash == expected_hash.lower()

    return _build_result(
        name=name,
        failing_rows=0 if matches else 1,
        reason=(
            f"SHA256 verified: {path.name}"
            if matches
            else f"SHA256 mismatch: {path.name}"
        ),
    )



def _is_utc_timestamp(value):
    """Require an ISO timestamp with an explicit zero UTC offset."""
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|\+00:00)", value
    ):
        return False
    try:
        datetime.fromisoformat(value)
        return True
    except ValueError:
        return False


def check_manifest_integrity(
    manifest: pd.DataFrame,
    project_root: str,
) -> list[ValidationResult]:
    """Validate manifest structure and registered raw files."""

    from pathlib import Path, PureWindowsPath

    logger.info("Starting manifest integrity validation")

    required_columns = [
        "file",
        "source_url",
        "retrieved_at_utc",
        "sha256",
        "rows",
        "notes",
    ]

    results = []

    schema = check_required_columns(
        manifest,
        required_columns,
        "manifest_required_columns",
    )

    results.append(schema)

    if not schema.passed:
        return results

    results.append(
        _build_result(
            name="manifest_not_empty",
            failing_rows=0,
            reason=(
                "Manifest contains registered files"
                if not manifest.empty
                else "Manifest contains no registered files"
            ),
            passed=not manifest.empty,
        )
    )

    if manifest.empty:
        return results

    results.extend([
        check_not_null(
            manifest,
            [
                "file",
                "source_url",
                "retrieved_at_utc",
                "sha256",
            ],
            "manifest_required_values",
        ),
        check_unique(
            manifest,
            ["file"],
            "manifest_unique_files",
        ),
        check_non_negative(
            manifest,
            "rows",
            "manifest_valid_row_counts",
            nullable=True,
            integer_only=True,
        ),
    ])

    invalid_times = ~manifest["retrieved_at_utc"].map(_is_utc_timestamp)
    from urllib.parse import unquote_plus

    secret_pattern = re.compile(
        r"\b(?:api[_-]?key|access[_-]?token|token|key|password|client[_-]?secret)\s*[=:]\s*[^\s&]+",
        re.IGNORECASE,
    )
    secret_rows = manifest[["source_url", "notes"]].apply(
        lambda col: col.map(lambda v: isinstance(v, str) and bool(secret_pattern.search(unquote_plus(v))))
    ).any(axis=1)
    results.extend([
        _build_result("manifest_utc_timestamps", int(invalid_times.sum()),
                      "Expected ISO timestamps with explicit UTC offset"),
        _build_result("manifest_secret_parameters", int(secret_rows.sum()),
                      "Potential credential parameters must not be recorded"),
    ])

    root = Path(project_root).resolve()
    raw_root = (root / "data" / "raw").resolve()

    if raw_root != root / "data" / "raw":
        results.append(_build_result("manifest_safe_paths", len(manifest),
                                     "Raw root must not redirect to another directory", passed=False))
        return results
    manifest_path = raw_root / "MANIFEST.csv"

    invalid_paths = 0
    failed_files = 0
    verified_files = 0

    seen_paths = set()
    duplicate_resolved_paths = 0

    for file_value, expected_hash in manifest[
        ["file", "sha256"]
    ].itertuples(index=False, name=None):

        if not isinstance(file_value, str) or not file_value.strip():
            invalid_paths += 1
            continue

        relative_path = Path(file_value)
        windows_path = PureWindowsPath(file_value)

        if (
            relative_path.is_absolute()
            or windows_path.drive
            or windows_path.root
            or ".." in relative_path.parts
            or ".." in windows_path.parts
            or "\\" in file_value
        ):
            invalid_paths += 1
            continue

        try:
            file_path = (root / relative_path).resolve()

        except (OSError, RuntimeError, ValueError):
            invalid_paths += 1
            continue

        if (
            not file_path.is_relative_to(raw_root)
            or not file_path.is_relative_to(root)
            or file_path == raw_root
            or file_path == manifest_path
        ):
            invalid_paths += 1
            continue

        if file_path in seen_paths:
            duplicate_resolved_paths += 1
            continue

        seen_paths.add(file_path)

        result = check_file_integrity(
            str(file_path),
            expected_hash,
        )

        if result.passed:
            verified_files += 1
        else:
            failed_files += 1

    results.extend([
        _build_result(
            name="manifest_safe_paths",
            failing_rows=invalid_paths,
            reason="Files must resolve inside data/raw",
        ),
        _build_result(
            name="manifest_unique_resolved_paths",
            failing_rows=duplicate_resolved_paths,
            reason="Resolved file paths must be unique",
        ),
        _build_result(
            name="manifest_file_integrity",
            failing_rows=(
                failed_files
                + invalid_paths
                + duplicate_resolved_paths
            ),
            reason=(
                f"Verified files={verified_files}; "
                f"failed files={failed_files}; "
                f"invalid paths={invalid_paths}; "
                f"duplicate paths={duplicate_resolved_paths}"
            ),
        ),
    ])

    unregistered = 0
    try:
        for candidate in raw_root.rglob("*"):
            if candidate == manifest_path or candidate.name == ".gitkeep":
                continue
            if candidate.is_symlink() or candidate.is_file():
                if candidate.is_symlink() or candidate.resolve() not in seen_paths:
                    unregistered += 1
        results.append(_build_result("manifest_registered_files", unregistered,
                                    "Raw files must be registered; symlinks are not snapshots"))
    except OSError:
        results.append(_build_result("manifest_registered_files", 0,
                                    "Unable to enumerate raw files", passed=False))

    logger.info(
        "Manifest validation completed | files=%d | verified=%d",
        len(manifest),
        verified_files,
    )

    return results



def check_not_empty(
    df: pd.DataFrame,
    name: str = "dataset_not_empty",
) -> ValidationResult:
    """Check that a required dataset contains at least one row."""

    has_rows = len(df) > 0

    return _build_result(
        name=name,
        failing_rows=0,
        reason=(
            f"Dataset contains {len(df)} rows"
            if has_rows
            else "Required dataset contains no rows"
        ),
        passed=has_rows,
    )



def check_foreign_countries(
    df: pd.DataFrame,
    name: str,
) -> ValidationResult:
    """Check foreign country code format and exclude Egypt."""

    schema = check_required_columns(df, ["country_code"], name, log_success=False)

    if not schema.passed:
        return schema

    codes = df["country_code"].astype("string")

    invalid = (
        ~codes.str.fullmatch(r"[A-Z]{2}").fillna(False)
        | codes.eq("EG").fillna(False)
    )

    return _build_result(
        name=name,
        failing_rows=int(invalid.sum()),
        reason="Expected uppercase foreign country codes excluding EG",
    )


def validate_additional_datasets(
    datasets: dict[str, pd.DataFrame],
    works: pd.DataFrame,
    universities: pd.DataFrame,
    config: dict,
) -> list[ValidationResult]:
    """Validate additional relationship and statistical datasets."""

    schemas = {
        "work_country": ["work_id", "country_code"],
        "work_topic": ["work_id", "topic"],
        "university_yearly_stats": [
            "university_id", "publication_year", "works"
        ],
        "country_collaboration_stats": [
            "country_code", "works"
        ],
        "university_group_stats": ["group", "works"],
        "university_top_terms": [
            "university_id", "term", "frequency"
        ],
    }

    keys = {
        "work_country": ["work_id", "country_code"],
        "work_topic": ["work_id", "topic"],
        "university_yearly_stats": [
            "university_id", "publication_year"
        ],
        "country_collaboration_stats": ["country_code"],
        "university_group_stats": ["group"],
        "university_top_terms": ["university_id", "term"],
    }

    results = []

    for table, columns in schemas.items():

        if table not in datasets:
            results.append(
                _build_result(
                    name=f"{table}_exists",
                    failing_rows=0,
                    reason="Required dataset is missing",
                    passed=False,
                )
            )
            continue

        df = datasets[table]

        schema = check_required_columns(
            df, columns, f"{table}_schema"
        )

        results.append(schema)

        if not schema.passed:
            continue

        results.extend([
            check_not_null(
                df, columns, f"{table}_required_values"
            ),
            check_unique(
                df, keys[table], f"{table}_unique_keys"
            ),
        ])

        if "work_id" in columns:
            results.append(
                check_foreign_key(
                    df, "work_id",
                    works, "work_id",
                    f"{table}_work_fk",
                )
            )

        if "university_id" in columns:
            results.append(
                check_foreign_key(
                    df, "university_id",
                    universities, "university_id",
                    f"{table}_university_fk",
                )
            )

        if "country_code" in columns:
            results.append(
                check_foreign_countries(
                    df, f"{table}_valid_countries"
                )
            )

        if "works" in columns:
            results.append(
                check_non_negative(
                    df, "works",
                    f"{table}_valid_counts",
                    nullable=False,
                    integer_only=True,
                )
            )

        if table == "university_yearly_stats":
            results.append(
                check_publication_year(
                    df,
                    min_year=_publication_year_bounds(config)[0],
                    max_year=_publication_year_bounds(config)[1],
                    name=f"{table}_valid_years",
                )
            )

        if table == "university_group_stats":
            results.append(
                check_allowed_values(
                    df, "group",
                    {"Public", "Private", "National", "Unknown"},
                    f"{table}_valid_groups",
                )
            )

        if table == "university_top_terms":
            results.append(
                check_non_negative(
                    df, "frequency",
                    f"{table}_valid_frequency",
                    nullable=False,
                    integer_only=True,
                )
            )

            frequency = pd.to_numeric(
                df["frequency"], errors="coerce"
            )

            results.append(
                _build_result(
                    name=f"{table}_positive_frequency",
                    failing_rows=int(frequency.eq(0).sum()),
                    reason="Term frequency must be positive",
                )
            )

    return results


def check_aggregate_consistency(
    datasets: dict[str, pd.DataFrame],
    works: pd.DataFrame,
    work_university: pd.DataFrame,
) -> list[ValidationResult]:
    """Independently verify yearly and country counts after structural checks."""
    results = []
    specs = [
        ("university_yearly_stats", ["university_id", "publication_year"]),
        ("country_collaboration_stats", ["country_code"]),
    ]
    for table, keys in specs:
        name = f"{table}_consistent_counts"
        actual = datasets.get(table)
        source = work_university if table == "university_yearly_stats" else datasets.get("work_country")
        source_keys = ["work_id", "university_id"] if table == "university_yearly_stats" else ["work_id", "country_code"]
        inputs = [(actual, keys + ["works"]), (source, source_keys)]
        if table == "university_yearly_stats":
            inputs.append((works, ["work_id", "publication_year"]))
        if any(df is None or not df.columns.is_unique or not set(cols).issubset(df.columns)
               for df, cols in inputs):
            results.append(_build_result(name, 0, "Missing or ambiguous aggregate inputs", passed=False))
            continue

        actual = actual[keys + ["works"]].copy()
        actual["works"] = pd.to_numeric(actual["works"], errors="coerce")
        if table == "university_yearly_stats":
            years = works[["work_id", "publication_year"]].copy()
            years["publication_year"] = pd.to_numeric(years["publication_year"], errors="coerce")
            actual["publication_year"] = pd.to_numeric(actual["publication_year"], errors="coerce")
            if not years["work_id"].is_unique:
                results.append(_build_result(name, 0, "Work IDs must be unique before recomputation", passed=False))
                continue
            source = source[source_keys].merge(years, on="work_id", how="left")
        expected = source.groupby(keys, dropna=False)["work_id"].nunique().reset_index(name="expected")
        comparison = actual.merge(expected, on=keys, how="outer", indicator=True)
        mismatch = comparison["works"].ne(comparison["expected"].fillna(0)).fillna(True)
        mismatch |= comparison["_merge"].eq("right_only")
        if table == "country_collaboration_stats":
            mismatch |= comparison["_merge"].eq("left_only")
        # Yearly zero-only rows are provisionally allowed; coverage is pending.
        mismatch |= comparison.duplicated(keys, keep=False)
        results.append(_build_result(name, int(mismatch.sum()), "Counts must match distinct linked works"))
    return results


def publication_gate(
    results: list[ValidationResult],
    config: dict,
    dataset_mode: str,
    required_check_names: set[str],
) -> tuple[bool, list[str]]:
    """Authorize only real, complete, passing validation results.

    The pipeline must supply its required check names independently of results.
    minimum_checks counts executed checks, not distinct rule types.
    """
    reasons = []
    policy = config["validation"]
    if dataset_mode != "real":
        reasons.append("Only real data may be published")
    names = {result.name for result in results}
    if not results or len(names) < policy["minimum_checks"]:
        reasons.append("Insufficient validation checks")
    if not required_check_names or not required_check_names.issubset(names):
        reasons.append("Required validation checks are missing")
    if len(names) != len(results):
        reasons.append("Duplicate validation check names")
    if not policy["stop_on_critical_failure"]:
        reasons.append("Publishing requires stop_on_critical_failure")
    if any(not result.passed and result.critical for result in results):
        reasons.append("Critical validation failure")
    if any(not result.passed and not result.critical for result in results):
        reasons.append("Non-critical validation failure requires review")
    return not reasons, reasons
