"""Persist cardinality and counts for the pipeline's auxiliary keyed lookups."""

from collections import Counter

from .common import read_rows, write_csv

COLUMNS = ["stage", "operation", "left_input", "right_input", "key", "join_type", "expected_cardinality",
           "actual_max_rhs", "left_rows", "right_rows", "output_rows", "matched_left", "unmatched_left",
           "matched_right", "unmatched_right", "duplicate_prevention", "missing_key_behavior"]


def lookup(operation, inputs, key, left, right, output, *, missing, duplicates, many=False):
    """Count left rows and right records at the operation's stated grain."""
    index = Counter(value for value in right if value and all(value if isinstance(value, tuple) else [value]))
    hits = [value for value in left if value in index]
    actual = max(index.values(), default=0)
    if not many and actual > 1:
        raise ValueError(f"Duplicate right lookup key in {operation}")
    matched_right = sum(index[value] for value in set(hits))
    return dict(operation=operation, left_input=inputs[0], right_input=inputs[1], key=key,
                join_type="Left lookup", expected_cardinality="Many-to-many" if many else "Many-to-one",
                actual_max_rhs=actual, left_rows=len(left), right_rows=len(right), output_rows=output,
                matched_left=len(hits), unmatched_left=len(left) - len(hits), matched_right=matched_right,
                unmatched_right=len(right) - matched_right, duplicate_prevention=duplicates,
                missing_key_behavior=missing)


def record_lookups(ctx, stage, *operations):
    path = ctx.report("auxiliary_joins.csv")
    earlier = read_rows(path) if path.is_file() else []
    write_csv(path, [row for row in earlier if row["stage"] != stage] +
              [dict(row, stage=stage) for row in operations], COLUMNS)
