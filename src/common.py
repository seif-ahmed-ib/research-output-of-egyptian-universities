"""Shared helpers: configuration, paths, CSV reading/writing, change log (Member 6)."""
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

csv.field_size_limit(2**31 - 1)

WORK_COLUMNS = [
    "source", "source_id", "doi", "title", "raw_date", "work_type", "authorships", "institutions",
    "countries", "abstract_inverted_index", "citation_count", "topics", "publisher", "raw_ref",
]
REJECT_COLUMNS = ["source", "record_id", "raw_ref", "step", "reject_reason"]
CHANGE_COLUMNS = ["change_id", "source", "record_id", "raw_ref", "step", "column", "before_value", "after_value", "reason"]


class Context:
    """Project root plus loaded configuration."""

    def __init__(self, root, config_path=None):
        self.root = Path(root).resolve()
        path = Path(config_path) if config_path else self.root / "config.yaml"
        with open(path, encoding="utf-8") as handle:
            self.config = yaml.safe_load(handle)
        scope = self.config["scope"]
        if not scope["min_valid_year"] <= scope["start_year"] <= scope["end_year"] <= current_year():
            raise ValueError("config scope years must satisfy min_valid_year <= start <= end <= current year")
        if not scope["work_types"]:
            raise ValueError("config scope.work_types must not be empty")

    def path(self, *parts) -> Path:
        return self.root.joinpath(*parts)

    def interim(self, name):
        return self.path("data", "interim", name)

    def rejected(self, name):
        return self.path("data", "rejected", name)

    def report(self, name):
        return self.path("reports", name)

    def years(self):
        scope = self.config["scope"]
        return list(range(scope["start_year"], scope["end_year"] + 1))


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def current_year() -> int:
    return datetime.now(timezone.utc).year


def load_env(root: Path):
    """Read KEY=VALUE lines from .env without overriding real environment variables."""
    env_file = Path(root) / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"'))


def as_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def from_json(text, default=None):
    return json.loads(text) if isinstance(text, str) and text else default


def write_csv(path, rows, columns):
    """Write dict rows as UTF-8 CSV; lists/dicts become JSON text, None becomes empty."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    with open(temporary, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            cells = []
            for column in columns:
                value = row.get(column)
                if isinstance(value, (list, dict)):
                    value = as_json(value)
                cells.append("" if value is None else value)
            writer.writerow(cells)
    os.replace(temporary, path)


def read_rows(path):
    """Read a CSV as a list of dicts of strings."""
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_frame(path) -> pd.DataFrame:
    """Read a CSV keeping every value as text and empty cells as ''."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def markdown_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for row in rows:
        lines.append("| " + " | ".join(str(cell).replace("|", "/") for cell in row) + " |")
    return "\n".join(lines)


class Audit:
    """Collects value changes and rejected rows so nothing disappears silently."""

    def __init__(self):
        self.changes = []
        self.rejects = []

    def change(self, source, record_id, raw_ref, step, column, before, after, reason):
        self.changes.append(dict(zip(CHANGE_COLUMNS, ["", source, record_id, raw_ref, step, column, before, after, reason])))

    def reject(self, source, record_id, raw_ref, step, reason):
        self.rejects.append(dict(zip(REJECT_COLUMNS, [source, record_id, raw_ref, step, reason])))
