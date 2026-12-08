#!/usr/bin/env python3
"""Member 4 one-command runner (offline, reproducible).

Examples (Windows CMD, project folder, .venv active):
    python run_member4.py
    python run_member4.py --only universities
    python run_member4.py --works-input-dir data\\interim --invalid-doi-action reject
    python run_member4.py --works-input-dir demo\\member4\\fixtures --synthetic-works ^
        --output-root demo\\member4\\output --pre-rejected openalex=0,crossref=0

Inputs default to data/interim (M1/M3 outputs, as in the team plan); the M1 review
register lives in reports/. Thresholds come from config.yaml (matching block).

Every input is validated and every output is built in memory first. Files are
written only after all checks pass, each through a temporary file and os.replace.
Synthetic runs (--synthetic-works) may write only under demo/ and are checked by
src.output_guard. Real runs write to the project root; any other folder needs --staging.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.cleaning import (  # noqa: E402
    CHANGELOG_COLUMNS, DEFAULT_FUZZY_MARGIN, DEFAULT_FUZZY_THRESHOLD, EVENT_COLUMNS,
    REJECT_COLUMNS, STATS_COLUMNS, STEP_INDEX, UNIVERSITY_COLUMNS, WORK_COLUMNS, WORK_SOURCES, build_cleaned_universities,
    canonical_json, clean_work_frame, count_status, fuzzy_sensitivity, is_missing,
    match_universities, read_csv_text, validate_matching,
)
from src.logging_utils import get_logger, setup_logging  # noqa: E402
from src.output_guard import OutputGuardError, guarded_output_path  # noqa: E402

LOG = get_logger("member4")
DEFAULT_INPUT_DIR = "data/interim"
DEFAULT_REGISTER = "reports/ror_university_review_round21.csv"
DEFAULT_DECISIONS = "reports/member4_match_decisions.csv"
# Rejected steps this runner owns; other steps (e.g. M5 invalid-date evidence) are preserved.
OWNED_REJECT_STEPS = {"validation", "doi", "dedup_occurrence", "dedup_source_id", "dedup_doi", "university_matching"}


# ---------------------------------------------------------------- helpers

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _encode(value) -> str:
    """Change-event value cell: empty = missing, otherwise canonical JSON."""
    if value is None or (not isinstance(value, (str, int, float, list, dict)) and is_missing(value)):
        return ""
    if isinstance(value, float) and value != value:
        return ""
    if isinstance(value, str) and value.strip() == "":
        return ""
    return canonical_json(value)


def _atomic_write(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    # utf-8-sig: Excel on Windows needs the BOM to show Arabic correctly.
    frame.to_csv(tmp, index=False, encoding="utf-8-sig", lineterminator="\n")
    os.replace(tmp, path)


def _atomic_text(text: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _parse_pre_rejected(text: str | None) -> dict[str, int]:
    if not text:
        return {}
    out = {}
    for part in text.split(","):
        key, _, value = part.partition("=")
        if key.strip() not in WORK_SOURCES or not value.strip().isdigit():
            raise SystemExit(f"--pre-rejected must look like openalex=0,crossref=0; got {part!r}")
        out[key.strip()] = int(value)
    return out


def _config_matching(root: Path) -> dict:
    """Matching thresholds from config.yaml (matching block); falls back to plan defaults."""
    path = root / "config.yaml"
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as fh:
        config = yaml.safe_load(fh) or {}
    block = config.get("matching") or {}
    return {"fuzzy_threshold": block.get("fuzzy_threshold"),
            "fuzzy_margin": block.get("minimum_score_margin")}


def _configured_protected(root: Path) -> tuple[str, ...]:
    """Every path declared in config.yaml `paths`, plus config.yaml itself (fail closed)."""
    path = root / "config.yaml"
    if not path.exists():
        raise SystemExit("config.yaml is required: it declares the protected official paths")
    try:
        with open(path, encoding="utf-8") as fh:
            config = yaml.safe_load(fh) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise SystemExit(f"cannot read config.yaml: {exc}")
    paths = config.get("paths") if isinstance(config, dict) else None
    if not isinstance(paths, dict) or not paths:
        raise SystemExit("config.yaml has no paths block; refusing to write without protected paths")
    values = [v for v in paths.values() if isinstance(v, str) and v.strip()]
    if len(values) != len(paths):
        raise SystemExit("config.yaml paths must all be non-blank strings")
    return tuple(values) + ("config.yaml",)


def _check_output_root(root: Path, output_root: Path, synthetic: bool, staging: bool) -> None:
    """Protect official roots.

    - Synthetic works (--synthetic-works) may write only under demo/ (src.output_guard).
    - Real runs write to the project root (official data/, reports/, logs/).
    - Any other real output folder needs --staging and may not be the project root,
      demo/ or a folder that points at official data/reports/logs.
    """
    out = output_root.resolve()
    demo = (root / "demo").resolve()
    if out != root.resolve():
        protected = [(root / rel).resolve() for rel in _configured_protected(root)]
        for loc in protected:
            if out == loc or loc in out.parents or out in loc.parents:
                raise SystemExit(f"output-root overlaps a protected official path: {loc}")
    if synthetic:
        if out != demo and demo not in out.parents:
            raise SystemExit("--synthetic-works requires --output-root inside demo/; refusing to touch official folders")
        return
    if out == root.resolve():
        return
    if demo in out.parents or out == demo:
        raise SystemExit("real outputs must not go into demo/; use --synthetic-works for fixtures")
    if not staging:
        raise SystemExit("output-root differs from the project root; pass --staging to write a separate staging copy")
    for official in ("data", "reports", "logs"):
        if (out / official).exists() and (out / official).resolve() == (root / official).resolve():
            raise SystemExit("staging output must not point at official data/reports/logs")


def _merge_rejects(path: Path, new: pd.DataFrame, sources_run: set[str]) -> pd.DataFrame:
    """Combine new dispositions with the existing file without overwriting other steps.

    Rows this run owns (owned steps for the sources it processed) are replaced; every
    other row already in the file is kept. Each (source, raw_ref, step) appears once.
    """
    if path.exists():
        old = read_csv_text(path)
        if list(old.columns) != REJECT_COLUMNS and len(old):
            raise ValueError(f"{path.name}: unexpected columns {list(old.columns)}")
        owned = old["step"].isin(OWNED_REJECT_STEPS) & old["source"].isin(sources_run)
        kept = old[~owned]
    else:
        kept = pd.DataFrame(columns=REJECT_COLUMNS)
    merged = pd.concat([kept, new], ignore_index=True)[REJECT_COLUMNS]
    if merged.duplicated(subset=["source", "raw_ref", "step"]).any():
        raise ValueError(f"{path.name}: duplicate disposition for one occurrence and step")
    return merged


def _guard(path: Path, root: Path, synthetic: bool) -> None:
    if synthetic:
        try:
            guarded_output_path(path, synthetic=True, project_root=root, demo_root=root / "demo",
                                protected_extra=_configured_protected(root))
        except OutputGuardError as exc:
            raise SystemExit(f"output guard refused {path}: {exc}")


# ---------------------------------------------------------------- universities

def run_universities(input_dir: Path, register_path: Path, decisions_path: Path,
                     fuzzy_threshold: float, fuzzy_margin: float) -> dict:
    wiki = read_csv_text(input_dir / "wikipedia_universities.csv")
    cand = read_csv_text(input_dir / "ror_universities.csv")
    org = read_csv_text(input_dir / "ror_egyptian_organizations.csv")
    register = read_csv_text(register_path)
    decisions = read_csv_text(decisions_path) if decisions_path.exists() else None
    result = match_universities(wiki, cand, org, register, decisions,
                                fuzzy_threshold=fuzzy_threshold, fuzzy_margin=fuzzy_margin)
    validate_matching(result.matching)
    cleaned, conflicts = build_cleaned_universities(cand, result.matching, result.wiki_meta)
    counts = count_status(result.matching)
    LOG.info("universities: %s", counts)
    return {"wiki": wiki, "cand": cand, "matching": result.matching, "audit": result.audit,
            "candidates_report": result.candidates_report, "rejected": result.rejected,
            "events": result.events, "cleaned": cleaned, "conflicts": conflicts,
            "sensitivity": fuzzy_sensitivity(result.fuzzy_tops),
            "stats": _university_stats(wiki, result.matching, cleaned), "counts": counts}


def _university_stats(wiki: pd.DataFrame, matching: pd.DataFrame, cleaned: pd.DataFrame) -> pd.DataFrame:
    rows = []

    def add(source, column, metric, stage, value, denominator):
        rows.append({"source": source, "column": column, "metric": metric, "stage": stage,
                     "value": value, "denominator": denominator})

    n = len(wiki)
    for col in wiki.columns:
        missing = int(wiki[col].map(is_missing).sum())
        add("wikipedia", col, "missing_count", "before", missing, n)
        add("wikipedia", col, "missing_pct", "before", round(missing / n * 100, 3) if n else None, n)
    counts = count_status(matching)
    for status, count in counts.items():
        add("wikipedia", "__record__", f"{status}_rows", "after", count, n)
    add("wikipedia", "__record__", "reconciles_occurrences_eq_status_sum", "after",
        int(sum(counts.values()) == n), n)
    m = len(cleaned)
    for col in cleaned.columns:
        missing = int(cleaned[col].map(is_missing).sum())
        add("ror", col, "missing_count", "after", missing, m)
        add("ror", col, "missing_pct", "after", round(missing / m * 100, 3) if m else None, m)
    add("ror", "__record__", "accepted_candidates_retained", "after", m, m)
    return pd.DataFrame(rows, columns=STATS_COLUMNS)


# ---------------------------------------------------------------- works

def run_works(works_dir: Path, sources: list[str], invalid_doi_action: str,
              pre_rejected: dict[str, int]) -> dict:
    results = {}
    for source in sources:
        path = works_dir / f"{source}_works.csv"
        frame = read_csv_text(path, expected_columns=WORK_COLUMNS)
        res = clean_work_frame(frame, source, invalid_doi_action=invalid_doi_action,
                               pre_extraction_rejected=pre_rejected.get(source))
        LOG.info("%s: %d extracted, %d cleaned, %d rejected", source, len(frame), len(res.cleaned), len(res.rejected))
        results[source] = {"result": res, "sha": _sha256(path), "rows": len(frame), "path": path}
    return results


# ---------------------------------------------------------------- reports

def _changelog(events: list[dict]) -> pd.DataFrame:
    rows = []
    groups: dict[tuple[str, str, str], list[dict]] = {}
    for ev in events:
        rule = re.sub(r": kept survivor.*$", "", ev["reason"])
        groups.setdefault((ev["step"], ev["column"], rule), []).append(ev)
    for (step, column, rule), items in groups.items():
        rows.append({"step": step, "column": column, "rule": rule, "rows_affected": len(items),
                     "before_example": _encode(items[0]["before_value"]),
                     "after_example": _encode(items[0]["after_value"])})
    return pd.DataFrame(rows, columns=CHANGELOG_COLUMNS)


def _event_frame(events: list[dict]) -> pd.DataFrame:
    rows = []
    for i, ev in enumerate(events, start=1):
        rows.append({
            "change_id": f"M4-{i:07d}", "step_index": STEP_INDEX[ev["step"]], "source": ev["source"],
            "source_id": ev["source_id"] or "", "raw_ref": ev["raw_ref"], "step": ev["step"],
            "column": ev["column"], "before_value": _encode(ev["before_value"]),
            "after_value": _encode(ev["after_value"]), "reason": ev["reason"],
            "survivor_source_id": ev["survivor_source_id"] or "",
            "survivor_raw_ref": ev["survivor_raw_ref"] or "",
        })
    return pd.DataFrame(rows, columns=EVENT_COLUMNS)


def _summary_md(u: dict, works: dict, generated: str, provenance: str) -> str:
    c = u["counts"]
    lines = [
        "# University Matching — M4 Run Summary (generated)", "",
        f"Generated (UTC): {generated}", f"Provenance: {provenance}", "",
        "| Result | Rows |", "|---|---:|",
        f"| Wikipedia occurrences | {len(u['matching'])} |",
        f"| Accepted (exact / normalized / alias / acronym / manual) | {c['accepted']} |",
        f"| Ambiguous (fuzzy suggestions and M1 needs_review) | {c['ambiguous']} |",
        f"| Unmatched | {c['unmatched']} |",
        f"| Rejected (M1 scope excluded or manual) | {c['rejected']} |",
        f"| M1 candidate universities in cleaned table | {len(u['cleaned'])} |",
        f"| Consolidation conflicts pending review | {len(u['conflicts'])} |", "",
        "Rules: `ror_id` is filled only for accepted rows. Fuzzy suggestions appear in review_notes "
        "and in university_match_candidates.csv. Thresholds come from config.yaml; see "
        "university_fuzzy_sensitivity.csv.", "",
    ]
    if works:
        lines += ["## Work cleaning", "", "| Source | Extracted | Cleaned | Rejected |", "|---|---:|---:|---:|"]
        for src, item in works.items():
            r = item["result"]
            lines.append(f"| {src} | {item['rows']} | {len(r.cleaned)} | {len(r.rejected)} |")
        lines.append("")
    else:
        lines += ["## Work cleaning", "", "Not run: no M2 extract (openalex_works.csv / crossref_works.csv) was found.", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- main

def run(args: argparse.Namespace) -> dict:
    root = Path(args.project_root).resolve()
    input_dir = (root / args.input_dir).resolve()
    works_dir = (root / args.works_input_dir).resolve() if args.works_input_dir else input_dir
    register_path = (root / args.review_register).resolve()
    decisions_path = (root / args.decisions).resolve()
    output_root = (root / args.output_root).resolve()
    _check_output_root(root, output_root, args.synthetic_works, args.staging)
    pre_rejected = _parse_pre_rejected(args.pre_rejected)

    config = _config_matching(root)
    threshold = args.fuzzy_threshold if args.fuzzy_threshold is not None else (
        config.get("fuzzy_threshold") or DEFAULT_FUZZY_THRESHOLD)
    margin = args.fuzzy_margin if args.fuzzy_margin is not None else (
        config.get("fuzzy_margin") or DEFAULT_FUZZY_MARGIN)

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    inputs = {}
    for p in [input_dir / "wikipedia_universities.csv", input_dir / "ror_universities.csv",
              input_dir / "ror_egyptian_organizations.csv", register_path, decisions_path]:
        if p.exists():
            inputs[p.relative_to(root).as_posix() if root in p.parents else str(p)] = _sha256(p)

    universities = None if args.only == "works" else run_universities(
        input_dir, register_path, decisions_path, threshold, margin)

    works = None
    if args.only in ("all", "works"):
        present = [s for s in WORK_SOURCES if (works_dir / f"{s}_works.csv").exists()]
        if args.only == "works" and not present:
            raise SystemExit(f"no M2 extract found in {works_dir}")
        if present:
            works = run_works(works_dir, present, args.invalid_doi_action, pre_rejected)
            for s in present:
                p = works[s]["path"]
                inputs[p.relative_to(root).as_posix() if root in p.parents else str(p)] = works[s]["sha"]

    provenance = ("SYNTHETIC works fixtures (not research data); real ROR/Wikipedia inputs"
                  if args.synthetic_works else "real inputs supplied to this run")

    # ---- preflight: every output is built and validated before the first write
    outputs: dict[Path, pd.DataFrame | str] = {}
    sources_uni = {"wikipedia"} if universities is not None else set()
    all_events: list[dict] = []
    all_stats: list[pd.DataFrame] = []
    if universities is not None:
        u = universities
        outputs[output_root / "data/interim/university_matching.csv"] = u["matching"]
        outputs[output_root / "data/interim/university_matching_audit.csv"] = u["audit"]
        outputs[output_root / "data/interim/cleaned_universities.csv"] = u["cleaned"][UNIVERSITY_COLUMNS]
        outputs[output_root / "data/rejected/rejected_universities.csv"] = _merge_rejects(
            output_root / "data/rejected/rejected_universities.csv", u["rejected"], sources_uni)
        outputs[output_root / "reports/university_matching_review_queue.csv"] = \
            u["matching"][u["matching"].status.eq("ambiguous")]
        outputs[output_root / "reports/university_match_candidates.csv"] = u["candidates_report"]
        outputs[output_root / "reports/university_fuzzy_sensitivity.csv"] = u["sensitivity"]
        outputs[output_root / "reports/university_consolidation_conflicts.csv"] = u["conflicts"]
        all_events.extend(u["events"])
        all_stats.append(u["stats"])
    if works:
        rejected_frames, conflict_frames = [], []
        for src, item in works.items():
            r = item["result"]
            outputs[output_root / f"data/interim/cleaned_{src}_works.csv"] = r.cleaned
            outputs[output_root / f"reports/{src}_duplicate_affiliation_handoff.csv"] = r.handoff
            rejected_frames.append(r.rejected)
            conflict_frames.append(r.conflicts)
            all_events.extend(r.events)
            all_stats.append(r.stats)
        outputs[output_root / "data/rejected/rejected_works.csv"] = _merge_rejects(
            output_root / "data/rejected/rejected_works.csv",
            pd.concat(rejected_frames, ignore_index=True) if rejected_frames else pd.DataFrame(columns=REJECT_COLUMNS),
            set(works))
        outputs[output_root / "reports/works_dedup_conflicts.csv"] = pd.concat(conflict_frames, ignore_index=True)

    stats = pd.concat(all_stats, ignore_index=True) if all_stats else pd.DataFrame(columns=STATS_COLUMNS)
    if stats.duplicated(subset=["source", "column", "metric", "stage"]).any():
        raise ValueError("cleaning_stats.csv PK (source,column,metric,stage) is not unique")
    outputs[output_root / "reports/cleaning_changelog.csv"] = _changelog(all_events)
    outputs[output_root / "reports/row_change_log.csv"] = _event_frame(all_events)
    outputs[output_root / "reports/cleaning_stats.csv"] = stats
    if universities is not None:
        outputs[output_root / "reports/university_matching_summary.md"] = _summary_md(
            universities, works or {}, generated, provenance)
    summary = {
        "generated_utc": generated, "provenance": provenance,
        "options": {"only": args.only, "invalid_doi_action": args.invalid_doi_action,
                    "fuzzy_threshold": threshold, "fuzzy_margin": margin,
                    "synthetic_works": args.synthetic_works},
        "inputs_sha256": inputs,
        "university_status_counts": universities["counts"] if universities else None,
        "works": {s: {"extracted": item["rows"], "cleaned": len(item["result"].cleaned),
                      "rejected": len(item["result"].rejected),
                      **{row.metric: int(row.value) for row in item["result"].stats.itertuples()
                         if row.metric in {"unique_physical_identities", "extra_copy_rows", "invalid_ref_rows",
                                           "removed_contributors", "genuine_physical_rejects"}}}
                  for s, item in (works or {}).items()},
    }
    summary["outputs"] = sorted(str(p.relative_to(output_root)) for p in outputs) + [
        "reports/member4_run_summary.json"]
    outputs[output_root / "reports/member4_run_summary.json"] = json.dumps(
        summary, indent=2, ensure_ascii=False) + "\n"

    for path in outputs:
        _guard(path, root, args.synthetic_works)

    # ---- write
    for path, payload in outputs.items():
        if isinstance(payload, str):
            _atomic_text(payload, path)
        else:
            _atomic_write(payload, path)
    LOG.info("wrote %d output files under %s", len(outputs), output_root)
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Member 4 cleaning and university matching")
    p.add_argument("--project-root", default=str(ROOT))
    p.add_argument("--input-dir", default=DEFAULT_INPUT_DIR,
                   help="M1/M3 university inputs (default data/interim)")
    p.add_argument("--review-register", default=DEFAULT_REGISTER, help="M1 review register (default reports/)")
    p.add_argument("--decisions", default=DEFAULT_DECISIONS, help="reviewed matching decisions (optional file)")
    p.add_argument("--works-input-dir", default=None,
                   help="folder with openalex_works.csv / crossref_works.csv (default: input-dir)")
    p.add_argument("--output-root", default=".", help="where data/ and reports/ are written")
    p.add_argument("--only", choices=["all", "universities", "works"], default="all")
    p.add_argument("--invalid-doi-action", choices=["null", "reject"], default="null")
    p.add_argument("--fuzzy-threshold", type=float, default=None, help="default: config.yaml matching.fuzzy_threshold")
    p.add_argument("--fuzzy-margin", type=float, default=None, help="default: config.yaml matching.minimum_score_margin")
    p.add_argument("--pre-rejected", default=None,
                   help="M2 malformed records dropped before extraction, e.g. openalex=0,crossref=0")
    p.add_argument("--synthetic-works", action="store_true",
                   help="works inputs are synthetic; output must go under demo/")
    p.add_argument("--staging", action="store_true", help="allow a real run to write to a separate staging folder")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging(Path(args.project_root).resolve() / "config.yaml")
    summary = run(args)
    counts = summary["university_status_counts"]
    if counts:
        print(f"Universities: accepted {counts['accepted']}, ambiguous {counts['ambiguous']}, "
              f"unmatched {counts['unmatched']}, rejected {counts['rejected']}.")
    for src, item in summary["works"].items():
        print(f"{src}: extracted {item['extracted']}, cleaned {item['cleaned']}, rejected {item['rejected']}.")
    if not summary["works"]:
        print("Works: not run (no M2 extract found).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
