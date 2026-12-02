"""Synthetic end-to-end text workflow (Member 3). NO network, NO real data.

Runs: Wikipedia fixture parse -> M2-style extracts -> reconstructed abstracts ->
research topics -> mapping expansion -> one selected abstract per work ->
university top terms. Every output is written through the demo guard into
demo/member3/. Run from the project root:

    python -m src.synthetic_demo --project-root . --config config.yaml --demo-root <isolated-path>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from src import abstract_rebuilder as A
from src import scraping as S
from src import text_processing as T
from src.output_guard import SyntheticPaths, write_demo_outputs

HTML_REL = "demo/member3/input/wikipedia_synthetic.html"
EXTRACT_REL = "demo/member3/input/openalex_synthetic.csv"
TOP_N = 5


def _ref(file: str, locator: str) -> str:
    return json.dumps({"file": file, "locator": locator}, sort_keys=True, separators=(",", ":"))


def _contributors(file: str, *locators: str) -> str:
    return json.dumps([{"file": file, "locator": loc} for loc in locators], separators=(",", ":"))


def build_extracts() -> pd.DataFrame:
    """Synthetic M2-style extracts. Each row is one source occurrence."""
    rows = [
        # OpenAlex, complete index: "research data research"
        {"source": "openalex", "source_id": "W1", "title": "Clinical trial using machine learning",
         "abstract_inverted_index": '{"research":[2,0],"data":[1]}', "raw_ref": _ref(EXTRACT_REL, "works/row1")},
        # OpenAlex, partial index (gap at position 1)
        {"source": "openalex", "source_id": "W2", "title": "Crop irrigation and soil fertility",
         "abstract_inverted_index": '{"data":[0],"science":[2]}', "raw_ref": _ref(EXTRACT_REL, "works/row2")},
        # OpenAlex, no index at all -> missing
        {"source": "openalex", "source_id": "W3", "title": "Monetary policy notes",
         "abstract_inverted_index": "", "raw_ref": _ref(EXTRACT_REL, "works/row3")},
        # OpenAlex, duplicate JSON key -> invalid at decode, never repaired
        {"source": "openalex", "source_id": "W4", "title": "Broken index example",
         "abstract_inverted_index": '{"data":[0],"data":[1]}', "raw_ref": _ref(EXTRACT_REL, "works/row4")},
        # Second occurrence of W1 (same work, different text) -> conflict demo
        {"source": "openalex", "source_id": "W1", "title": "Clinical trial using machine learning",
         "abstract_inverted_index": '{"data":[0],"science":[1]}', "raw_ref": _ref(EXTRACT_REL, "works/row5")},
        # Crossref occurrence with no inverted index -> missing (no text invented)
        {"source": "crossref", "source_id": "10.1000/synthetic", "title": "Irrigation policy",
         "abstract_inverted_index": "", "raw_ref": _ref(EXTRACT_REL, "crossref/row1")},
    ]
    return pd.DataFrame(rows, columns=["source", "source_id", "title", "abstract_inverted_index", "raw_ref"])


def build_mapping() -> pd.DataFrame:
    """Logical keys (source, source_id) -> work_id with contributor arrays."""
    return pd.DataFrame([
        {"source": "openalex", "source_id": "W1", "work_id": "WRK1",
         "raw_ref": _contributors(EXTRACT_REL, "works/row1", "works/row5")},
        {"source": "openalex", "source_id": "W2", "work_id": "WRK2", "raw_ref": _contributors(EXTRACT_REL, "works/row2")},
        {"source": "openalex", "source_id": "W3", "work_id": "WRK3", "raw_ref": _contributors(EXTRACT_REL, "works/row3")},
        {"source": "openalex", "source_id": "W4", "work_id": "WRK4", "raw_ref": _contributors(EXTRACT_REL, "works/row4")},
        {"source": "crossref", "source_id": "10.1000/synthetic", "work_id": "WRK5",
         "raw_ref": _contributors(EXTRACT_REL, "crossref/row1")},
    ], columns=["source", "source_id", "work_id", "raw_ref"])


def build_links() -> pd.DataFrame:
    """Eligible work-university links (M5 role). WRK1 is shared by two universities."""
    return pd.DataFrame([
        {"work_id": "WRK1", "university_id": "UNI_A"},
        {"work_id": "WRK1", "university_id": "UNI_B"},
        {"work_id": "WRK2", "university_id": "UNI_A"},
        {"work_id": "WRK3", "university_id": "UNI_B"},
        {"work_id": "WRK4", "university_id": "UNI_B"},
        {"work_id": "WRK5", "university_id": "UNI_A"},
    ], columns=["work_id", "university_id"])


SYNTHETIC_HTML = """<html><body><div class="mw-parser-output">
<h2><span>Public universities</span></h2>
<table class="wikitable"><tr><th>University</th><th>Established</th></tr>
<tr><td><a href="/wiki/Example_University_A">Example University A</a><sup>[1]</sup></td><td>1908</td></tr>
<tr><td>Example University B</td><td></td></tr>
</table>
<h2><span>Private universities</span></h2>
<h3>Cairo</h3>
<table class="wikitable"><tr><th>Name</th><th>Year founded</th></tr>
<tr><td>Example Private University</td><td>1975&ndash;1990</td></tr>
</table>
<h2><span>References</span></h2>
<ul><li>Not a university 2001</li></ul>
</div></body></html>"""


def run(out_dir: Path | None = None, *, project_root: Path, config_path: Path, demo_root: Path) -> dict:
    context = SyntheticPaths.from_config(project_root, config_path, demo_root)
    inputs = context.demo_root / "input"
    outputs = (context.project_root / out_dir) if out_dir is not None else context.demo_root / "output"
    destinations = context.preflight({
        "html": inputs / "wikipedia_synthetic.html",
        "extracts": inputs / "openalex_synthetic.csv",
        "wiki": outputs / "wikipedia_universities_synthetic.csv",
        "abstracts": outputs / "reconstructed_abstracts.csv",
        "topics": outputs / "research_topics.csv",
        "terms": outputs / "university_top_terms.csv",
        "summary": outputs / "run_summary.json",
    })
    wiki_df, wiki_report = S.parse_snapshot(SYNTHETIC_HTML.encode("utf-8"), rel_path=HTML_REL)
    extracts = build_extracts()
    reconstructed = A.reconstruct_abstracts(extracts)
    occurrences = extracts.assign(abstract=reconstructed["abstract"].values)
    topics, topic_summary = T.classify_occurrences(occurrences)
    expanded = A.expand_mapping(build_mapping(), extracts)
    works = A.build_work_abstracts(expanded, reconstructed)
    selection = works[["work_id", "status", "selected_raw_ref", "conflict", "fallback_used", "contributors"]]
    links = A.validate_work_university(build_links())
    top_terms, coverage = T.count_top_terms(links, works[["work_id", "abstract"]], top_n=TOP_N)
    summary = {
        "synthetic": True,
        "synthetic_artifacts": sorted(path.name for path in destinations.values()),
        "stopwords_version": T.STOPWORDS_VERSION,
        "top_n": TOP_N,
        "wikipedia_rows": wiki_report.rows,
        "wikipedia_groups": wiki_report.group_counts,
        "reconstruction_status": reconstructed["status"].value_counts().to_dict(),
        "topic_summary": topic_summary,
        "work_selection": selection.astype(object).where(selection.notna(), None).to_dict(orient="records"),
        "top_terms_coverage": coverage,
    }
    write_demo_outputs(destinations, {
        "html": SYNTHETIC_HTML,
        "extracts": extracts,
        "wiki": wiki_df,
        "abstracts": reconstructed,
        "topics": topics,
        "terms": top_terms,
        "summary": json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n",
    })
    return summary


def add_path_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--project-root", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--demo-root", type=Path, required=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the isolated Phase 3 synthetic workflow")
    add_path_arguments(parser)
    args = parser.parse_args()
    result = run(project_root=args.project_root, config_path=args.config, demo_root=args.demo_root)
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2, default=str)
    print()
