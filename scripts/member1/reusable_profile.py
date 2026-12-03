"""Reusable offline profiler for ROR and synthetic or future team datasets.

Run as: python -m scripts.member1.reusable_profile --input path.csv
    --label source --stage before --output-dir path/to/new_output
    --keys ror_id --numeric citation_count --dates publication_date
    --json-cols relationships --after path/to/same-source_after.csv
"""
import argparse
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from src.profiling import profile_columns, profile_json_arrays, profile_dataset_structure


def _json_safe(value):
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "item") and not isinstance(value, (int, float, str, bool)):
        return _json_safe(value.item())
    if pd.isna(value):
        return None
    if isinstance(value, (int, float, str, bool)):
        return value
    return str(value)


def _profile(df, label, stage, keys=(), numeric=(), dates=(), json_cols=(), synthetic=False):
    if not df.columns.is_unique:
        raise ValueError("Duplicate columns")
    requested = set(keys) | set(numeric) | set(dates) | set(json_cols)
    missing_columns = requested - set(df.columns)
    if missing_columns:
        raise ValueError(f"Requested columns absent: {sorted(missing_columns)}")
    structure = profile_dataset_structure(df, key_column=keys[0] if len(keys) == 1 else None)
    columns = profile_columns(df).to_dict("records")
    duplicate_keys = int(df.duplicated(subset=list(keys)).sum()) if keys else None
    missing_keys = int(df[list(keys)].isna().any(axis=1).sum()) if keys else None
    metrics = {"schema_version": "member1.profile.v1", "label": label, "stage": stage,
        "synthetic": synthetic,
        "row_count": len(df), "column_count": len(df.columns),
        "duplicate_rows": int(df.duplicated().sum()), "duplicate_keys": duplicate_keys,
        "missing_key_rows": missing_keys, "keys": list(keys), "columns": columns,
        "types": {str(k): str(v) for k, v in df.dtypes.items()}, "numeric": {}, "dates": {}, "json_arrays": {}}
    for col in numeric:
        parsed = pd.to_numeric(df[col], errors="coerce")
        finite = parsed.map(lambda value: pd.notna(value) and math.isfinite(float(value)))
        invalid = int((df[col].notna() & ~finite).sum())
        valid = parsed.loc[finite]
        metrics["numeric"][col] = {"invalid": invalid, "count": int(valid.size),
            "min": None if valid.empty else float(valid.min()),
            "max": None if valid.empty else float(valid.max()),
            "mean": None if valid.empty else float(valid.mean())}
    for col in dates:
        # ISO-8601 dates, ISO-8601 datetimes with Z/offset, and mixed forms.
        # Naive calendar dates are interpreted as midnight UTC.
        parsed = pd.to_datetime(df[col], format="mixed", errors="coerce", utc=True)
        valid = parsed.dropna()
        metrics["dates"][col] = {"invalid": int((df[col].notna() & parsed.isna()).sum()),
            "count": len(valid), "min_utc": None if valid.empty else valid.min().isoformat(),
            "max_utc": None if valid.empty else valid.max().isoformat()}
    if json_cols:
        nested = profile_json_arrays(df, list(json_cols))
        metrics["json_arrays"] = {row["column"]: {key:int(row[key]) for key in
            ["missing", "empty_array", "nonempty_array", "invalid_json_array"]}
            for row in nested.to_dict("records")}
    return _json_safe(metrics)


def _is_descendant(path, parent):
    """Resolve real paths, including aliases and existing symlink parents."""
    return path == parent or parent in path.parents


def run(input_csv, label, stage, output_dir, keys=(), numeric=(), dates=(),
        json_cols=(), after_csv=None, *, provenance=None, official_reports_dir=None):
    """Profile one real or synthetic run, with optional same-source comparison.

    Explicit provenance ('real'/'synthetic') is recommended. Legacy callers
    without a mode use a SINGLE inferred run-level mode from label/stage,
    never separate modes for before and after. The configured official report
    root defaults to the repository's reports/ path, and can be overridden.
    Outputs must target an existing empty directory.
    """
    if provenance is None:
        # Compatibility with V5 consumers: infer ONCE, not per dataset side.
        provenance = ("synthetic" if "synthetic" in str(label).lower() or
                      "synthetic" in str(stage).lower() else "real")
    if provenance not in ("real", "synthetic"):
        raise ValueError("Provenance must be 'real' or 'synthetic'")
    if not isinstance(label, str) or not label.strip() or not isinstance(stage, str) or not stage.strip():
        raise ValueError("Nonempty label and stage required")
    if provenance == "real" and ("synthetic" in label.lower() or "synthetic" in stage.lower()):
        raise ValueError("Real provenance conflicts with synthetic label/stage")
    source = Path(input_csv)
    if not source.is_file():
        raise FileNotFoundError(source)
    out = Path(output_dir)
    resolved_out = out.resolve()
    if provenance == "synthetic":
        # Always protect the actual configured official reports root, even if
        # an additional caller-supplied protected root is provided.
        import yaml
        repository_root = Path(__file__).resolve().parents[2]
        config_path = repository_root / "config.yaml"
        if not config_path.is_file():
            raise ValueError("Cannot determine configured official reports root")
        configuration = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        reports_value = (configuration.get("paths") or {}).get("reports")
        if not reports_value or not isinstance(reports_value, str):
            raise ValueError("Configured official reports root is required")
        configured_root = (repository_root / reports_value).resolve()
        protected_roots = [configured_root]
        if official_reports_dir is not None:
            protected_roots.append(Path(official_reports_dir).resolve())
        if any(_is_descendant(resolved_out, root) for root in protected_roots):
            raise ValueError("Synthetic output under protected official reports directory")
    if out.is_symlink() or not out.is_dir() or any(out.iterdir()):
        raise ValueError("Choose an existing empty non-symlink output directory")
    df = pd.read_csv(source, dtype="string")
    is_synthetic = provenance == "synthetic"
    result = {"before": _profile(df, label, stage, keys, numeric, dates, json_cols, synthetic=is_synthetic)}
    if after_csv is not None:
        after = pd.read_csv(after_csv, dtype="string")
        if set(after.columns) != set(df.columns) or not after.columns.is_unique:
            raise ValueError("Before/after must use the same source columns")
        result["after"] = _profile(after, label, "after", keys, numeric, dates, json_cols, synthetic=is_synthetic)
        missing_before = {r["column"]:r["missing_count"] for r in result["before"]["columns"]}
        missing_after = {r["column"]:r["missing_count"] for r in result["after"]["columns"]}
        result["comparison"] = {"before_rows":len(df), "after_rows":len(after),
             "synthetic": is_synthetic,
             "missing_by_column":{col:{"before":missing_before[col],"after":missing_after[col]}
                                  for col in sorted(missing_before)}}
    # Serialize strictly in memory before touching any destination.
    json_text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
    rows = [f"# Source profile: {label} ({stage})", "", f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
            f"Provenance: {provenance}", f"Synthetic example: {is_synthetic}",
            f"Rows: {len(df)} | Columns: {len(df.columns)}", "", "## Missingness", "",
            "| Column | Missing | % | Unique (non-null) |", "|---|---:|---:|---:|"]
    for item in result["before"]["columns"]:
        rows.append(f"| {item['column']} | {item['missing_count']} | {item['missing_pct']} | {item['unique_non_null']} |")
    if "after" in result:
        rows += ["", "## Same-source before / after", "", f"Rows: {len(df)} -> {len(after)}"]
        for col, counts in result["comparison"]["missing_by_column"].items():
            rows.append(f"- {col}: missing {counts['before']} -> {counts['after']}")
    with (out / "profile.json").open("x", encoding="utf-8") as stream:
        stream.write(json_text + "\n")
    with (out / "profile.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(rows) + "\n")
    profile_columns(df).to_csv(out / "columns.csv", index=False, encoding="utf-8-sig")
    print("V5 REUSABLE PROFILE: PASSED", len(df), "rows", provenance)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--label", required=True)
    p.add_argument("--stage", required=True)
    p.add_argument("--output-dir", required=True, type=Path)
    p.add_argument("--keys", nargs="*", default=[])
    p.add_argument("--numeric", nargs="*", default=[])
    p.add_argument("--dates", nargs="*", default=[])
    p.add_argument("--json-cols", nargs="*", default=[])
    p.add_argument("--after", type=Path)
    p.add_argument("--provenance", required=True, choices=["real", "synthetic"])
    p.add_argument("--official-reports-dir", type=Path,
                   help="Required for synthetic runs; reject outputs inside this directory")
    args = p.parse_args()
    run(args.input, args.label, args.stage, args.output_dir, args.keys, args.numeric, args.dates, args.json_cols,
        args.after, provenance=args.provenance, official_reports_dir=args.official_reports_dir)

if __name__ == "__main__":
    main()
