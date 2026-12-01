"""Synthetic end-to-end text workflow (Member 3). NO network, NO real data.

Runs: Wikipedia fixture parse -> M2-style extracts -> reconstructed abstracts ->
research topics -> mapping expansion -> one selected abstract per work ->
university top terms. Every output is written through the demo guard into
demo/member3/. Run from the project root:

    python -m src.synthetic_demo
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

from src import abstract_rebuilder as A
from src import scraping as S
from src import text_processing as T
from src.output_guard import DEMO_ROOT, PROJECT_ROOT, guarded_output_path, write_synthetic_csv

INPUT_DIR = DEMO_ROOT / "input"
OUTPUT_DIR = DEMO_ROOT / "output"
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


def run(out_dir: Path = OUTPUT_DIR) -> dict:
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    html_path = PROJECT_ROOT / HTML_REL
    html_path.write_text(SYNTHETIC_HTML, encoding="utf-8")
    summary: dict = {"synthetic": True, "stopwords_version": T.STOPWORDS_VERSION, "top_n": TOP_N}

    wiki_df, wiki_report = S.parse_snapshot(html_path.read_bytes(), rel_path=HTML_REL)
    summary["wikipedia_rows"] = wiki_report.rows
    summary["wikipedia_groups"] = wiki_report.group_counts
    write_synthetic_csv(wiki_df, out_dir / "wikipedia_universities_synthetic.csv", synthetic=True,
                        project_root=PROJECT_ROOT, demo_root=DEMO_ROOT)

    extracts = build_extracts()
    write_synthetic_csv(extracts, INPUT_DIR / "openalex_synthetic.csv", synthetic=True,
                        project_root=PROJECT_ROOT, demo_root=DEMO_ROOT)

    reconstructed = A.reconstruct_abstracts(extracts)
    summary["reconstruction_status"] = reconstructed["status"].value_counts().to_dict()
    write_synthetic_csv(reconstructed, out_dir / "reconstructed_abstracts.csv", synthetic=True,
                        project_root=PROJECT_ROOT, demo_root=DEMO_ROOT)

    occurrences = extracts.assign(abstract=reconstructed["abstract"].values)
    topics, topic_summary = T.classify_occurrences(occurrences)
    summary["topic_summary"] = topic_summary
    write_synthetic_csv(topics, out_dir / "research_topics.csv", synthetic=True,
                        project_root=PROJECT_ROOT, demo_root=DEMO_ROOT)

    expanded = A.expand_mapping(build_mapping(), extracts)
    works = A.build_work_abstracts(expanded, reconstructed)
    selection = works[["work_id", "status", "selected_raw_ref", "conflict", "fallback_used", "contributors"]]
    summary["work_selection"] = selection.astype(object).where(selection.notna(), None).to_dict(orient="records")

    links = A.validate_work_university(build_links())
    top_terms, coverage = T.count_top_terms(links, works[["work_id", "abstract"]], top_n=TOP_N)
    summary["top_terms_coverage"] = coverage
    write_synthetic_csv(top_terms, out_dir / "university_top_terms.csv", synthetic=True,
                        project_root=PROJECT_ROOT, demo_root=DEMO_ROOT)

    summary_path = guarded_output_path(out_dir / "run_summary.json", synthetic=True,
                                       project_root=PROJECT_ROOT, demo_root=DEMO_ROOT)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return summary


if __name__ == "__main__":
    result = run()
    json.dump(result, sys.stdout, ensure_ascii=False, indent=2, default=str)
    print()
