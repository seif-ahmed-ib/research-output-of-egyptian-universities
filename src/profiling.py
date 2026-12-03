"""Data profiling utilities for Project 23 Phase 1."""

import json
import pandas as pd


def profile_columns(df):
    """Measure missing values and distinct values per column."""
    if not df.columns.is_unique:
        raise ValueError("Duplicate column names")

    total = len(df)
    results = []

    for column in df.columns:
        missing = int(df[column].isna().sum())

        results.append({
            "column": column,
            "total_rows": total,
            "missing_count": missing,
            "missing_pct": round(
                missing / total * 100, 2
            ) if total else 0.0,
            "unique_non_null": int(
                df[column].nunique(dropna=True)
            ),
        })

    return pd.DataFrame(results)


def profile_json_arrays(df, columns):
    """Count missing, empty, nonempty and invalid JSON arrays."""
    results = []

    for column in columns:
        if column not in df.columns:
            raise KeyError(column)

        counts = {
            "missing": 0,
            "empty_array": 0,
            "nonempty_array": 0,
            "invalid_json_array": 0,
        }

        for value in df[column]:
            if pd.isna(value):
                counts["missing"] += 1
                continue

            try:
                parsed = json.loads(value)
            except (TypeError, ValueError):
                counts["invalid_json_array"] += 1
                continue

            if not isinstance(parsed, list):
                counts["invalid_json_array"] += 1
            elif len(parsed) == 0:
                counts["empty_array"] += 1
            else:
                counts["nonempty_array"] += 1

        results.append({"column": column, **counts})

    return pd.DataFrame(results)


def profile_dataset_structure(df, key_column=None):
    """Profile data types, duplicates and typed value ranges."""
    if not df.columns.is_unique:
        raise ValueError("Duplicate column names")

    if key_column is not None and key_column not in df.columns:
        raise KeyError(key_column)

    summary = {
        "row_count": len(df),
        "column_count": len(df.columns),
        "duplicate_rows": int(df.duplicated().sum()),
        "missing_key_count": None,
        "duplicate_key_count": None,
    }

    if key_column is not None:
        key_values = df[key_column]
        summary["missing_key_count"] = int(
            key_values.isna().sum()
        )
        summary["duplicate_key_count"] = int(
            key_values.dropna().duplicated().sum()
        )

    details = []

    for column in df.columns:
        series = df[column]
        non_null = series.dropna()

        item = {
            "column": column,
            "dtype": str(series.dtype),
            "numeric_min": None,
            "numeric_max": None,
            "datetime_min": None,
            "datetime_max": None,
        }

        if not non_null.empty:
            if (
                pd.api.types.is_numeric_dtype(series.dtype)
                and not pd.api.types.is_bool_dtype(series.dtype)
            ):
                item["numeric_min"] = non_null.min()
                item["numeric_max"] = non_null.max()

            elif pd.api.types.is_datetime64_any_dtype(
                series.dtype
            ):
                item["datetime_min"] = (
                    non_null.min().isoformat()
                )
                item["datetime_max"] = (
                    non_null.max().isoformat()
                )

        details.append(item)

    return {
        "summary": summary,
        "columns": pd.DataFrame(details),
    }


def plot_missingness(df, destination, title="Missing values by column"):
    """Create a missingness chart without overwriting an existing file."""
    from io import BytesIO
    from pathlib import Path
    from matplotlib.figure import Figure

    output = Path(destination)

    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    if not output.parent.is_dir():
        raise FileNotFoundError(output.parent)

    profile = profile_columns(df)

    if profile.empty:
        raise ValueError("At least one column is required")

    values = (
        profile.set_index("column")["missing_pct"]
        .sort_values()
    )

    fig = Figure(figsize=(10, max(4, len(values) * 0.45 + 1)))
    ax = fig.subplots()

    values.plot.barh(ax=ax)

    ax.set_title(title)
    ax.set_xlabel("Missing values (%)")
    ax.set_ylabel("Column")
    ax.set_xlim(0, 100)

    fig.tight_layout()

    # Render completely in memory before creating the output.
    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=150)

    # Exclusive creation prevents overwriting existing figures.
    with output.open("xb") as file:
        file.write(buffer.getvalue())

    return output


def profile_organization_types(df):
    """Count organizations per ROR type, allowing multiple types."""
    from collections import Counter

    column = "organization_type"

    if column not in df.columns:
        raise KeyError(column)

    counts = Counter()

    for value in df[column]:
        if pd.isna(value):
            raise ValueError("Missing organization_type")

        try:
            types = json.loads(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                "Invalid organization_type JSON"
            ) from exc

        if (
            not isinstance(types, list)
            or not all(
                isinstance(item, str) and item.strip()
                for item in types
            )
        ):
            raise ValueError("Invalid organization types")

        # Count each organization once per type.
        counts.update(set(types))

    result = pd.Series(
        counts, dtype="int64", name="organization_count"
    )

    return result.sort_values(ascending=False)


def plot_organization_types(df, destination):
    """Plot organization type counts without replacing a figure."""
    from io import BytesIO
    from pathlib import Path
    from matplotlib.figure import Figure

    output = Path(destination)

    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    if not output.parent.is_dir():
        raise FileNotFoundError(output.parent)

    counts = profile_organization_types(df)

    if counts.empty:
        raise ValueError("No organization types to plot")

    fig = Figure(figsize=(10, 6))
    ax = fig.subplots()

    counts.sort_values().plot.barh(ax=ax)

    ax.set_title("Egyptian ROR Organizations by Type")
    ax.set_xlabel("Number of organizations")
    ax.set_ylabel("Organization type")

    fig.tight_layout()

    buffer = BytesIO()
    fig.savefig(buffer, format="png", dpi=150)

    with output.open("xb") as file:
        file.write(buffer.getvalue())

    return output
