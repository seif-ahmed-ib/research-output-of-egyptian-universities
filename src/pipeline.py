
"""Main orchestration pipeline for Project 23."""

import argparse
from pathlib import Path

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = PROJECT_ROOT / "config.yaml"

STAGES = (
    "verify_raw",
    "extract",
    "clean_and_text",
    "integrate",
    "transform",
    "aggregate_and_visualize",
    "validate",
    "publish",
)


def parse_args(argv=None):
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(
        description="Research Output of Egyptian Universities"
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG,
        help="Path to the YAML configuration file",
    )

    parser.add_argument(
        "--mode",
        choices=["offline", "online"],
        default=None,
        help="Override the configured execution mode",
    )

    parser.add_argument(
        "--sample-size",
        type=int,
        default=None,
        help="Collect an isolated sample in online mode",
    )

    parser.add_argument(
        "--stage",
        choices=STAGES,
        default=None,
        help="Run a single stage using saved inputs",
    )

    return parser.parse_args(argv)


def load_config(config_path):
    """Load the project configuration."""

    config_path = Path(config_path)

    if not config_path.is_absolute():
        config_path = PROJECT_ROOT / config_path

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError("Configuration must be a YAML mapping")

    required_sections = (
        "project",
        "paths",
        "sources",
        "collection",
        "api",
        "validation",
        "pipeline",
        "logging",
    )

    for section in required_sections:
        if not isinstance(config.get(section), dict):
            raise ValueError(
                f"Missing or invalid configuration section: {section}"
            )

    return config



def resolve_execution_options(args, config):
    """Resolve CLI overrides and validate execution options."""

    mode = (
        args.mode
        if args.mode is not None
        else config["pipeline"].get("mode", "offline")
    )

    if mode not in {"offline", "online"}:
        raise ValueError("Invalid execution mode")

    if args.sample_size is not None:
        if args.sample_size <= 0:
            raise ValueError("Sample size must be positive")

    if args.stage is not None:
        if mode != "offline" or args.sample_size is not None:
            raise ValueError(
                "Single-stage execution requires offline mode"
            )

    return mode, args.sample_size, args.stage



def initialize_pipeline(config_path):
    """Load configuration and initialize shared logging."""

    from src.logging_utils import setup_logging, get_logger

    config_path = Path(config_path)

    if not config_path.is_absolute():
        config_path = PROJECT_ROOT / config_path

    config = load_config(config_path)

    setup_logging(config_path)

    logger = get_logger("pipeline")

    logger.info("Pipeline initialized successfully")

    return config, logger



ONLINE_STAGES = (
    "acquire_ror",
    "acquire_sources",
) + STAGES


def get_execution_plan(mode, sample_size=None, stage=None):
    """Determine the ordered stages for the selected mode."""

    if sample_size is not None:
        return ("collect_sample",)

    if stage == "publish":
        return ("verify_raw", "validate", "publish")

    if stage is not None:
        return (stage,)

    if mode == "online":
        return ONLINE_STAGES

    return STAGES


def execute_stages(plan, registry, config, logger):
    """Execute registered stages sequentially."""

    for stage_name in plan:
        logger.info("Starting stage: %s", stage_name)

        try:
            handler = registry.get(stage_name)

            if handler is None:
                raise NotImplementedError(
                    f"Stage '{stage_name}' is not implemented yet"
                )

            handler(config)

        except Exception:
            logger.exception("Stage failed: %s", stage_name)
            raise

        logger.info("Completed stage: %s", stage_name)



REQUIRED_SOURCES = (
    "ror",
    "openalex",
    "crossref",
    "wikipedia",
)


def verify_raw_data(config, project_root=None):
    """Verify raw snapshots before processing."""

    import pandas as pd
    from src.validation import check_manifest_integrity
    from src.logging_utils import get_logger


    logger = get_logger("pipeline")
    root = Path(PROJECT_ROOT if project_root is None else project_root).resolve()


    raw_path = (root / config["paths"]["raw"]).resolve()
    manifest_path = (
        root / config["paths"]["manifest"]
    ).resolve()

    if (
        raw_path != root / "data" / "raw"
        or manifest_path != raw_path / "MANIFEST.csv"
    ):
        raise ValueError(
            "Unsupported raw or manifest path"
        )

    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"Manifest not found: {manifest_path}"
        )

    import csv

    with manifest_path.open(encoding="utf-8-sig", newline="") as handle:
        # Start both parsers at the same record, including when a preface is blank.
        while True:
            header_start = handle.tell()
            line = handle.readline()
            if not line:
                raise ValueError("Manifest header cannot be empty")
            if line.strip():
                break

        handle.seek(header_start)
        header = next(csv.reader(handle))
        if len(header) != len(set(header)):
            raise ValueError("Duplicate manifest headers")

        handle.seek(header_start)
        manifest = pd.read_csv(handle, dtype=str, keep_default_na=False)

    results = check_manifest_integrity(
        manifest, str(root)
    )

    failed = [result for result in results if not result.passed]

    if not results or failed:
        failed_names = ", ".join(
            result.name for result in failed
        )
        raise RuntimeError(
            f"Manifest verification failed: "
            f"{failed_names or 'No validation results'}"
        )

    registered_files = manifest["file"].astype(str)

    missing_sources = [
        source
        for source in REQUIRED_SOURCES
        if not registered_files.str.startswith(
            f"data/raw/{source}/"
        ).any()
    ]

    if missing_sources:
        raise RuntimeError(
            "Missing required sources: "
            + ", ".join(missing_sources)
        )

    logger.info(
        "Raw data integrity and source coverage verified"
    )

    return manifest



# Reserved for future collect_sample integration; isolation is not wired yet.
SAMPLE_OUTPUT_DIR = PROJECT_ROOT / "demo" / "sample_collection"


def validate_mode_config(config, mode, sample_size=None):
    """Validate configuration requirements for the execution mode."""

    from src.validation import validate_collection_config

    validate_collection_config(config)

    if mode == "offline":
        if sample_size is not None:
            raise ValueError(
                "Sample collection requires online mode"
            )
        return

    if mode != "online":
        raise ValueError("Invalid execution mode")

    api = config.get("api")
    if not isinstance(api, dict):
        raise ValueError("api configuration must be a mapping")
    email = api.get("contact_email")

    if not isinstance(email, str) or not email.strip():
        raise ValueError(
            "Online mode requires api.contact_email"
        )

    collection = config["collection"]

    required_settings = (
        "start_year",
        "end_year",
        "work_types",
        "crossref_strategy",
    )

    missing = [
        key
        for key in required_settings
        if not collection.get(key)
    ]

    if missing:
        raise ValueError(
            "Missing collection settings: "
            + ", ".join(missing)
        )



def enforce_publication_gate(
    results,
    config,
    dataset_mode,
    required_check_names,
):
    """Stop execution when publication is not authorized."""

    from src.validation import publication_gate
    from src.logging_utils import get_logger

    logger = get_logger("pipeline")

    allowed, reasons = publication_gate(
        results,
        config,
        dataset_mode,
        required_check_names,
    )

    if not allowed:
        message = "; ".join(reasons)
        logger.error("Publication blocked: %s", message)
        raise RuntimeError(
            f"Publication blocked: {message}"
        )

    logger.info("Publication gate passed")



CORE_REQUIRED_CHECKS = frozenset({
    "works_not_empty",
    "universities_not_empty",
    "links_not_empty",
    "works_required_columns",
    "universities_required_columns",
    "links_required_columns",
    "works_required_values",
    "unique_work_ids",
    "valid_doi_format",
    "unique_non_null_dois",
    "valid_publication_year",
    "publication_date_consistency",
    "valid_citation_counts",
    "valid_source_presence",
    "universities_required_values",
    "unique_university_ids",
    "unique_ror_ids",
    "university_identity_consistency",
    "valid_university_groups",
    "egyptian_universities_only",
    "university_has_name",
    "valid_source_refs",
    "valid_field_sources",
    "valid_university_raw_ref",
    "links_required_values",
    "unique_work_university_pairs",
    "valid_work_foreign_keys",
    "valid_university_foreign_keys",
})


def get_required_core_checks(config):
    """Return independently defined mandatory core checks."""

    required = set(CORE_REQUIRED_CHECKS)

    required.update({
        "valid_work_id_type",
        "valid_university_id_type",
        "valid_ror_id_type",
        "valid_link_work_id_type",
        "valid_link_university_id_type",
        "valid_founding_year",
        "valid_doi_type",
        "valid_title_type",
        "valid_publication_date_type",
        "valid_publication_year_type",
        "valid_work_type_type",
        "valid_abstract_type",
        "valid_citation_count_type",
        "valid_name_ar_type",
        "valid_name_en_type",
    })

    if config["collection"].get("work_types") is not None:
        required.add("valid_work_types")

    return required


def validate_core_datasets(
    works,
    universities,
    work_university,
    config,
):
    """Run core validation without publishing datasets."""

    from src.validation import run_validation

    return run_validation(
        works,
        universities,
        work_university,
        config,
    )



ADDITIONAL_REQUIRED_CHECKS = frozenset({
    "work_country_schema",
    "work_country_valid_scalar_types",
    "work_country_required_values",
    "work_country_unique_keys",
    "work_country_work_fk",
    "work_country_valid_countries",

    "work_topic_schema",
    "work_topic_valid_scalar_types",
    "work_topic_required_values",
    "work_topic_unique_keys",
    "work_topic_work_fk",

    "university_yearly_stats_schema",
    "university_yearly_stats_valid_scalar_types",
    "university_yearly_stats_required_values",
    "university_yearly_stats_unique_keys",
    "university_yearly_stats_university_fk",
    "university_yearly_stats_valid_counts",
    "university_yearly_stats_valid_years",

    "country_collaboration_stats_schema",
    "country_collaboration_stats_valid_scalar_types",
    "country_collaboration_stats_required_values",
    "country_collaboration_stats_unique_keys",
    "country_collaboration_stats_valid_countries",
    "country_collaboration_stats_valid_counts",

    "university_group_stats_schema",
    "university_group_stats_valid_scalar_types",
    "university_group_stats_required_values",
    "university_group_stats_unique_keys",
    "university_group_stats_valid_counts",
    "university_group_stats_valid_groups",

    "university_top_terms_schema",
    "university_top_terms_valid_scalar_types",
    "university_top_terms_required_values",
    "university_top_terms_unique_keys",
    "university_top_terms_university_fk",
    "university_top_terms_valid_frequency",
    "university_top_terms_positive_frequency",
})


def get_required_dataset_checks(config):
    """Return mandatory core and additional dataset checks."""

    return (
        get_required_core_checks(config)
        | ADDITIONAL_REQUIRED_CHECKS
    )


def validate_candidate_datasets(
    datasets,
    config,
):
    """Validate candidate datasets without publishing."""

    from src.validation import validate_additional_datasets

    works = datasets["works"]
    universities = datasets["universities"]
    work_university = datasets["work_university"]

    results = validate_core_datasets(
        works,
        universities,
        work_university,
        config,
    )

    results.extend(
        validate_additional_datasets(
            datasets,
            works,
            universities,
            config,
        )
    )

    return results


REQUIRED_CLEANING_SOURCES = frozenset({"openalex", "crossref"})


def reconcile_cleaning_counts(source_counts):
    """Validate and prepare per-source cleaning metrics."""

    from src.validation import check_row_count_reconciliation

    if not source_counts:
        raise ValueError("Cleaning counts cannot be empty")

    missing_sources = REQUIRED_CLEANING_SOURCES - set(source_counts)
    if missing_sources:
        raise ValueError(
            "Missing required cleaning sources: "
            + ", ".join(sorted(missing_sources))
        )

    results = []
    records = []

    for source, counts in sorted(source_counts.items()):
        input_count = counts["input_count"]
        accepted_count = counts["accepted_count"]
        rejected_count = counts["rejected_count"]

        result = check_row_count_reconciliation(
            input_count,
            accepted_count,
            rejected_count,
            name=f"{source}_cleaning_reconciliation",
        )

        results.append(result)

        for metric, count in (
            ("input_count", input_count),
            ("accepted_count", accepted_count),
            ("rejected_count", rejected_count),
        ):
            records.append({
                "dataset": source,
                "stage": "cleaning",
                "metric": metric,
                "count": count,
                "notes": result.reason,
            })

    return results, records




def generate_validation_reports(
    results,
    reconciliation_records,
    output_dir,
    dataset_mode,
    config=None,
):
    """Generate validation and reconciliation reports."""

    from src.validation import (
        _resolve_report_path,
        write_validation_report,
        write_reconciliation_report,
    )

    if dataset_mode not in {"real", "synthetic"}:
        raise ValueError("Invalid dataset mode")

    if not results or not reconciliation_records:
        raise ValueError("Incomplete validation report inputs")

    reports_dir = None
    if config is not None:
        paths = config.get("paths") if isinstance(config, dict) else None
        reports_setting = paths.get("reports") if isinstance(paths, dict) else None
        if not isinstance(reports_setting, (str, Path)) or not str(reports_setting).strip():
            raise ValueError("paths.reports must identify the official reports directory")
        reports_dir = PROJECT_ROOT / reports_setting

    names = ("validation_report.md", "row_count_reconciliation.csv")
    destinations = [
        None if output_dir is None else Path(output_dir) / name for name in names
    ]
    validation_path, reconciliation_path = [
        _resolve_report_path(destination, dataset_mode, name, reports_dir)
        for destination, name in zip(destinations, names)
    ]

    write_validation_report(
        results,
        output_path=destinations[0],
        dataset_mode=dataset_mode,
        official_reports_dir=reports_dir,
    )
    write_reconciliation_report(
        reconciliation_records,
        output_path=destinations[1],
        dataset_mode=dataset_mode,
        official_reports_dir=reports_dir,
    )

    return validation_path, reconciliation_path



CONSISTENCY_REQUIRED_CHECKS = frozenset({
    "university_yearly_stats_consistent_counts",
    "country_collaboration_stats_consistent_counts",
})


def get_required_validation_checks(config):
    """Return mandatory dataset and consistency checks."""

    return (
        get_required_dataset_checks(config)
        | CONSISTENCY_REQUIRED_CHECKS
        | {f"{source}_cleaning_reconciliation" for source in REQUIRED_CLEANING_SOURCES}
    )


def run_combined_validation(
    datasets,
    source_counts,
    config,
):
    """Combine dataset, aggregate and reconciliation checks."""

    from src.validation import check_aggregate_consistency

    results = validate_candidate_datasets(
        datasets,
        config,
    )

    results.extend(
        check_aggregate_consistency(
            datasets,
            datasets["works"],
            datasets["work_university"],
        )
    )

    reconciliation_results, records = (
        reconcile_cleaning_counts(source_counts)
    )

    results.extend(reconciliation_results)

    return results, records



def main(argv=None):
    """Run the pipeline from the command line."""

    args = parse_args(argv)

    try:
        config, logger = initialize_pipeline(args.config)

        mode, sample_size, stage = resolve_execution_options(
            args, config
        )

        validate_mode_config(config, mode, sample_size)

    except (ValueError, OSError, KeyError, TypeError, yaml.YAMLError) as exc:
        print(f"Configuration error: {exc}")
        return 2

    logger.info("Execution mode: %s", mode)

    plan = get_execution_plan(
        mode, sample_size, stage
    )

    logger.info("Execution plan: %s", " -> ".join(plan))

    registry = {
        "verify_raw": verify_raw_data,
    }

    try:
        execute_stages(plan, registry, config, logger)

    except Exception:
        logger.error("Pipeline stopped before completion")
        return 1

    logger.info("Requested execution completed successfully")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
