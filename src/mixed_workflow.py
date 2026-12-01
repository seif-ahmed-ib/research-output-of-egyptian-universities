"""M3 mixed workflow: REAL Wikipedia + clearly SYNTHETIC M2/M5 inputs.

Run only after `python -m src.scraping fetch` has downloaded and parsed a live
Wikipedia snapshot. This module never creates or substitutes synthetic
Wikipedia rows. M2-style extracts and M5-style work-university links are
explicitly synthetic placeholders until those members' real files are supplied.
All synthetic downstream artifacts are confined to demo/member3/.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src import abstract_rebuilder as A
from src import text_processing as T
from src.synthetic_demo import build_extracts, build_mapping, build_links
from src.output_guard import DEMO_ROOT, PROJECT_ROOT, guarded_output_path, write_synthetic_csv

REAL_WIKIPEDIA_CSV = PROJECT_ROOT / "data" / "interim" / "wikipedia_universities.csv"
INPUT_DIR = DEMO_ROOT / "input"
OUTPUT_DIR = DEMO_ROOT / "output"
TOP_N = 5


def run(real_wikipedia_csv: Path = REAL_WIKIPEDIA_CSV) -> dict:
    real_wikipedia_csv = Path(real_wikipedia_csv)
    if not real_wikipedia_csv.is_file():
        raise FileNotFoundError(
            f"Real Wikipedia CSV not found: {real_wikipedia_csv}. "
            "Run `python -m src.scraping fetch` first. No synthetic Wikipedia fallback is used."
        )

    wiki = pd.read_csv(real_wikipedia_csv, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    required_wiki = {"name", "founding_year", "group", "section", "source_url", "raw_ref"}
    missing = required_wiki - set(wiki.columns)
    if missing:
        raise ValueError(f"Wikipedia CSV is missing required columns: {sorted(missing)}")
    if wiki.empty:
        raise ValueError("Real Wikipedia CSV contains zero parsed university rows; refusing to continue.")

    # All following source data are explicit placeholders for M2 and M5 only.
    extracts = build_extracts()
    mapping = build_mapping()
    links = build_links()
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_synthetic_csv(extracts, INPUT_DIR / "m2_extracts_synthetic.csv", synthetic=True)
    write_synthetic_csv(mapping, INPUT_DIR / "m2_work_mapping_synthetic.csv", synthetic=True)
    write_synthetic_csv(links, INPUT_DIR / "m5_work_university_synthetic.csv", synthetic=True)

    reconstructed = A.reconstruct_abstracts(extracts)
    occurrences = extracts.assign(abstract=reconstructed["abstract"].values)
    topics, topic_summary = T.classify_occurrences(occurrences)
    expanded = A.expand_mapping(mapping, extracts)
    works = A.build_work_abstracts(expanded, reconstructed)
    checked_links = A.validate_work_university(links)
    top_terms, top_terms_coverage = T.count_top_terms(
        checked_links, works[["work_id", "abstract"]], top_n=TOP_N
    )

    write_synthetic_csv(reconstructed, OUTPUT_DIR / "reconstructed_abstracts_synthetic.csv", synthetic=True)
    write_synthetic_csv(topics, OUTPUT_DIR / "research_topics_synthetic.csv", synthetic=True)
    write_synthetic_csv(top_terms, OUTPUT_DIR / "university_top_terms_synthetic.csv", synthetic=True)

    summary = {
        "wikipedia_source": "REAL_LIVE_WIKIPEDIA_FETCH",
        "wikipedia_csv": real_wikipedia_csv.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix(),
        "wikipedia_rows": int(len(wiki)),
        "wikipedia_groups": wiki["group"].value_counts(dropna=False).to_dict(),
        "m2_extracts_source": "SYNTHETIC_PLACEHOLDER",
        "m5_work_university_source": "SYNTHETIC_PLACEHOLDER",
        "downstream_outputs_are_synthetic": True,
        "reconstruction_status": reconstructed["status"].value_counts(dropna=False).to_dict(),
        "topic_summary": topic_summary,
        "top_terms_coverage": top_terms_coverage,
        "top_n": TOP_N,
        "note": "Wikipedia rows are real; abstract/topic/top-term outputs are demos because M2/M5 inputs are synthetic.",
    }
    summary_path = guarded_output_path(OUTPUT_DIR / "mixed_workflow_summary.json", synthetic=True)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2, default=str))
