"""Run synthetic M2/M5 examples with a caller-supplied Wikipedia CSV."""
from __future__ import annotations

import argparse
import json
from io import StringIO
from pathlib import Path

import pandas as pd

from src import abstract_rebuilder as A
from src import scraping as S
from src import text_processing as T
from src.scraper_config import load_settings
from src.synthetic_demo import add_path_arguments, build_extracts, build_mapping, build_links
from src.output_guard import SyntheticPaths, write_demo_outputs

TOP_N = 5
UNVERIFIED = "CALLER_SUPPLIED_UNVERIFIED"
VERIFIED_OFFLINE = "VERIFIED_OFFLINE_WIKIPEDIA_SNAPSHOT"


def _verified_source(wiki: pd.DataFrame, *, project_root: Path, snapshot: Path | None,
                     expected_sha256: str | None, manifest: Path, page_url: str) -> str:
    if snapshot is None or expected_sha256 is None:
        return UNVERIFIED
    try:
        verified = S.load_verified_snapshot(snapshot, expected_sha256=expected_sha256,
                                            project_root=project_root, manifest_path=manifest)
        if verified.source_url != page_url:
            return UNVERIFIED
        parsed, _ = S.parse_snapshot(verified.body, rel_path=verified.rel_path,
                                     source_url=verified.source_url)
    except (S.SnapshotIntegrityError, RuntimeError, ValueError):
        return UNVERIFIED
    replay = pd.read_csv(StringIO(parsed.to_csv(index=False)), dtype=str, keep_default_na=False)
    return VERIFIED_OFFLINE if wiki.equals(replay) else UNVERIFIED


def run(real_wikipedia_csv: Path, *, project_root: Path, config_path: Path, demo_root: Path,
        snapshot: Path | None = None, expected_sha256: str | None = None,
        manifest: Path | None = None) -> dict:
    context = SyntheticPaths.from_config(project_root, config_path, demo_root)
    root = context.project_root
    real_wikipedia_csv = (root / real_wikipedia_csv).resolve()
    snapshot = (root / snapshot).resolve() if snapshot is not None else None
    manifest = (root / manifest).resolve() if manifest is not None else context.manifest
    inputs, outputs = context.demo_root / "input", context.demo_root / "output"
    destinations = context.preflight({
        "extracts": inputs / "m2_extracts_synthetic.csv",
        "mapping": inputs / "m2_work_mapping_synthetic.csv",
        "links": inputs / "m5_work_university_synthetic.csv",
        "abstracts": outputs / "reconstructed_abstracts_synthetic.csv",
        "topics": outputs / "research_topics_synthetic.csv",
        "terms": outputs / "university_top_terms_synthetic.csv",
        "summary": outputs / "mixed_workflow_summary.json",
    }, read_only=tuple(path for path in (real_wikipedia_csv, snapshot, manifest) if path is not None))
    wiki = pd.read_csv(real_wikipedia_csv, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    missing = set(S.OUTPUT_COLUMNS) - set(wiki.columns)
    if missing:
        raise ValueError(f"Wikipedia CSV is missing required columns: {sorted(missing)}")
    if wiki.empty:
        raise ValueError("Wikipedia CSV contains zero parsed university rows")
    provenance = _verified_source(wiki, project_root=root, snapshot=snapshot,
                                  expected_sha256=expected_sha256, manifest=manifest,
                                  page_url=load_settings(context.config_path).page_url)

    # All following source data are explicit placeholders for M2 and M5 only.
    extracts = build_extracts()
    mapping = build_mapping()
    links = build_links()
    reconstructed = A.reconstruct_abstracts(extracts)
    occurrences = extracts.assign(abstract=reconstructed["abstract"].values)
    topics, topic_summary = T.classify_occurrences(occurrences)
    expanded = A.expand_mapping(mapping, extracts)
    works = A.build_work_abstracts(expanded, reconstructed)
    checked_links = A.validate_work_university(links)
    top_terms, top_terms_coverage = T.count_top_terms(
        checked_links, works[["work_id", "abstract"]], top_n=TOP_N
    )

    display_path = real_wikipedia_csv.relative_to(root) if real_wikipedia_csv.is_relative_to(root) else real_wikipedia_csv
    summary = {
        "wikipedia_source": provenance,
        "wikipedia_csv": display_path.as_posix(),
        "wikipedia_rows": int(len(wiki)),
        "wikipedia_groups": wiki["group"].value_counts(dropna=False).to_dict(),
        "m2_extracts_source": "SYNTHETIC_PLACEHOLDER",
        "m5_work_university_source": "SYNTHETIC_PLACEHOLDER",
        "downstream_outputs_are_synthetic": True,
        "reconstruction_status": reconstructed["status"].value_counts(dropna=False).to_dict(),
        "topic_summary": topic_summary,
        "top_terms_coverage": top_terms_coverage,
        "top_n": TOP_N,
    }
    write_demo_outputs(destinations, {
        "extracts": extracts,
        "mapping": mapping,
        "links": links,
        "abstracts": reconstructed,
        "topics": topics,
        "terms": top_terms,
        "summary": json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n",
    })
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    add_path_arguments(parser)
    parser.add_argument("--wikipedia-csv", type=Path, required=True)
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--sha256")
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(
        args.wikipedia_csv, project_root=args.project_root, config_path=args.config, demo_root=args.demo_root,
        snapshot=args.snapshot, expected_sha256=args.sha256, manifest=args.manifest,
    ), ensure_ascii=False, indent=2, default=str))
