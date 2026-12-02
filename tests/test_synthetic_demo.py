"""Synthetic end-to-end workflow: no network, demo-root outputs only, deterministic reruns."""
import json

import pandas as pd
import pytest

from src import synthetic_demo as D
from src.output_guard import OutputGuardError


def test_workflow_runs_twice_with_identical_outputs_and_exact_counts(demo_paths):
    root = demo_paths["demo_root"]
    output = root / "output"
    first = D.run(**demo_paths)
    snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    second = D.run(**demo_paths)
    assert first == second
    for path, content in snapshot.items():
        assert path.read_bytes() == content

    top = pd.read_csv(output / "university_top_terms.csv", dtype=str, keep_default_na=False)
    counts = {(r.university_id, r.term): int(r.frequency) for r in top.itertuples()}
    assert counts[("UNI_A", "research")] == 2     # WRK1 text counted once for UNI_A
    assert counts[("UNI_B", "research")] == 2     # and once for UNI_B, never doubled
    assert counts[("UNI_A", "data")] == 2         # WRK1 (1) + WRK2 (1)
    assert ("UNI_A", "science") in counts and counts[("UNI_A", "science")] == 1


def test_summary_is_strict_json_and_marked_synthetic(demo_paths):
    D.run(**demo_paths)
    data = json.loads((demo_paths["demo_root"] / "output" / "run_summary.json").read_text(encoding="utf-8"))
    assert data["synthetic"] is True
    assert "research_topics.csv" in data["synthetic_artifacts"]
    assert data["reconstruction_status"] == {"complete": 2, "missing": 2, "partial": 1, "invalid": 1}
    assert data["top_terms_coverage"]["pairs_without_usable_text"] == 3


def test_all_outputs_stay_inside_demo_root(demo_paths):
    root = demo_paths["demo_root"]
    D.run(**demo_paths)
    for path in root.rglob("*"):
        assert root in path.resolve().parents


@pytest.mark.parametrize("destination", ["default", "configured", "missing_config", "staging_alias"])
def test_refusal_does_not_touch_fixture_or_protected_path(
    demo_paths, protect_demo_path, destination
):
    project, root = demo_paths["project_root"], demo_paths["demo_root"]
    html = root / "input" / "wikipedia_synthetic.html"
    html.parent.mkdir(parents=True)
    html.write_bytes(b"existing fixture")
    protected = project / ("data/raw" if destination == "default" else "custom/reports")
    protected.mkdir(parents=True)
    sentinel = protected / "sentinel.csv"
    sentinel.write_bytes(b"existing real data")
    out_dir = protected
    if destination == "configured":
        protect_demo_path(protected)
    elif destination == "missing_config":
        demo_paths["config_path"] = project / "missing.yaml"
    elif destination == "staging_alias":
        out_dir = root / "output"
        out_dir.mkdir()
        try:
            (out_dir / "run_summary.json.staging").symlink_to(sentinel)
        except (OSError, NotImplementedError) as exc:
            pytest.skip(f"Cannot create symlinks: {exc}")
    with pytest.raises(OutputGuardError):
        D.run(out_dir, **demo_paths)
    assert html.read_bytes() == b"existing fixture"
    assert sentinel.read_bytes() == b"existing real data"
    assert not (root / "input" / "openalex_synthetic.csv").exists()
    assert not (root / "output" / "run_summary.json").exists()
