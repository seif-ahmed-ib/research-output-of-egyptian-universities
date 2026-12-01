"""Reusable offline profiler for ROR and synthetic or future team datasets.

Run as: python -m scripts.member1.reusable_profile --input path.csv
    --label source --stage before --output-dir path/to/new_output
    --keys ror_id --numeric citation_count --dates publication_date
    --json-cols relationships --after path/to/same-source_after.csv
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from src.profiling import profile_columns, profile_json_arrays, profile_dataset_structure


def _json_safe(value):
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_json_safe(v) for v in value]
    if pd.isna(value):
        return None
    if isinstance(value, (int, float, str, bool)):
        return value
    if hasattr(value, "item"):
        return value.item()
    return str(value)


def _profile(df, label, stage, keys=(), numeric=(), dates=(), json_cols=()):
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
        "synthetic": label.lower().startswith("synthetic") or "synthetic" in stage.lower(),
        "row_count": len(df), "column_count": len(df.columns),
        "duplicate_rows": int(df.duplicated().sum()), "duplicate_keys": duplicate_keys,
        "missing_key_rows": missing_keys, "keys": list(keys), "columns": columns,
        "types": {str(k): str(v) for k, v in df.dtypes.items()}, "numeric": {}, "dates": {}, "json_arrays": {}}
    for col in numeric:
        parsed = pd.to_numeric(df[col], errors="coerce")
        invalid = int((df[col].notna() & parsed.isna()).sum())
        valid = parsed.dropna()
        metrics["numeric"][col] = {"invalid": invalid, "count": int(valid.size),
            "min": None if valid.empty else float(valid.min()),
            "max": None if valid.empty else float(valid.max()),
            "mean": None if valid.empty else float(valid.mean())}
    for col in dates:
        parsed = pd.to_datetime(df[col], errors="coerce", utc=True)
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


def run(input_csv, label, stage, output_dir, keys=(), numeric=(), dates=(), json_cols=(), after_csv=None):
    source = Path(input_csv)
    if not source.is_file():
        raise FileNotFoundError(source)
    out = Path(output_dir)
    if not out.is_dir() or any(out.iterdir()):
        raise ValueError("Choose an existing empty output directory")
    df = pd.read_csv(source, dtype="string")
    result = {"before": _profile(df, label, stage, keys, numeric, dates, json_cols)}
    if after_csv is not None:
        after = pd.read_csv(after_csv, dtype="string")
        if set(after.columns) != set(df.columns):
            raise ValueError("Before/after must use the same source columns")
        result["after"] = _profile(after, label, "after", keys, numeric, dates, json_cols)
        missing_before = {r["column"]:r["missing_count"] for r in result["before"]["columns"]}
        missing_after = {r["column"]:r["missing_count"] for r in result["after"]["columns"]}
        result["comparison"] = {"before_rows":len(df), "after_rows":len(after),
             "missing_by_column":{col:{"before":missing_before[col],"after":missing_after[col]}
                                  for col in sorted(missing_before)}}
    # Content calculated in-memory first; write only to explicitly empty dir.
    json_text = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
    rows = [f"# Source profile: {label} ({stage})", "", f"Generated UTC: {datetime.now(timezone.utc).isoformat()}",
            f"Synthetic example: {result['before']['synthetic']}",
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
    print("V5 REUSABLE PROFILE: PASSED", len(df), "rows", "synthetic" if result['before']['synthetic'] else "real")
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
    args = p.parse_args()
    run(args.input, args.label, args.stage, args.output_dir, args.keys, args.numeric, args.dates, args.json_cols, args.after)

if __name__ == "__main__":
    main()
