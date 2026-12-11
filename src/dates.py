"""Publication date parsing that keeps the original precision (Member 5)."""
import re
from datetime import date, datetime, timezone

from .common import current_year


def parse_date(raw):
    """raw is the decoded JSON value from a source.

    "2024-03-05"                  -> ("2024-03-05", 2024, "day")
    {"date-parts": [[2023, 6]]}   -> ("2023-06", 2023, "month")
    No day or month is ever invented. Returns (None, None, reason) when invalid.
    """
    if raw is None or raw == "":
        return None, None, "missing_date"
    if isinstance(raw, dict):
        parts = raw.get("date-parts")
        if not (isinstance(parts, list) and parts and isinstance(parts[0], list)):
            return None, None, "invalid_date_structure"
        parts = parts[0]
        if not 1 <= len(parts) <= 3 or any(type(p) is not int for p in parts):
            return None, None, "invalid_date_parts"
    elif isinstance(raw, str):
        text = raw.strip()
        if "T" in text:  # a real timestamp: convert to UTC, keep the day
            try:
                moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                return None, None, "invalid_timestamp"
            if moment.utcoffset() is None:
                return None, None, "timestamp_without_utc_offset"
            moment = moment.astimezone(timezone.utc)
            text = moment.date().isoformat()
        match = re.fullmatch(r"(\d{4})(?:-(\d{2}))?(?:-(\d{2}))?", text)
        if not match:
            return None, None, "unrecognised_date_format"
        parts = [int(group) for group in match.groups() if group is not None]
    else:
        return None, None, "invalid_date_type"
    try:
        date(parts[0], parts[1] if len(parts) > 1 else 1, parts[2] if len(parts) > 2 else 1)
    except ValueError:
        return None, None, "impossible_calendar_date"
    precision = ("year", "month", "day")[len(parts) - 1]
    value = "-".join([f"{parts[0]:04d}"] + [f"{p:02d}" for p in parts[1:]])
    return value, parts[0], precision


def check_year(year, scope):
    """Return a rejection reason, or None when the year is accepted."""
    if not scope["min_valid_year"] <= year <= current_year():
        return "year_outside_1950_to_now"
    if not scope["start_year"] <= year <= scope["end_year"]:
        return "year_outside_study_window"
    return None
