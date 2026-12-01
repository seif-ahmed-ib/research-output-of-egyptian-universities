"""Synthetic end-to-end workflow: no network, demo-root outputs only, deterministic reruns."""
import json

import pandas as pd

from src import synthetic_demo as D
from src.output_guard import DEMO_ROOT


def test_workflow_runs_twice_with_identical_outputs_and_exact_counts():
    first = D.run()
    snapshot = {p.name: p.read_bytes() for p in sorted(D.OUTPUT_DIR.iterdir()) if p.name != "run_summary.json"}
    second = D.run()
    assert first == second
    for name, content in snapshot.items():
        assert (D.OUTPUT_DIR / name).read_bytes() == content

    top = pd.read_csv(D.OUTPUT_DIR / "university_top_terms.csv", dtype=str, keep_default_na=False)
    counts = {(r.university_id, r.term): int(r.frequency) for r in top.itertuples()}
    assert counts[("UNI_A", "research")] == 2     # WRK1 text counted once for UNI_A
    assert counts[("UNI_B", "research")] == 2     # and once for UNI_B, never doubled
    assert counts[("UNI_A", "data")] == 2         # WRK1 (1) + WRK2 (1)
    assert ("UNI_A", "science") in counts and counts[("UNI_A", "science")] == 1


def test_summary_is_strict_json_and_marked_synthetic():
    D.run()
    data = json.loads((D.OUTPUT_DIR / "run_summary.json").read_text(encoding="utf-8"))
    assert data["synthetic"] is True
    assert data["reconstruction_status"] == {"complete": 2, "missing": 2, "partial": 1, "invalid": 1}
    assert data["top_terms_coverage"]["pairs_without_usable_text"] == 3


def test_all_outputs_stay_inside_demo_root():
    D.run()
    for path in D.OUTPUT_DIR.rglob("*"):
        assert DEMO_ROOT in path.resolve().parents
