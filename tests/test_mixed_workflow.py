import pandas as pd
import pytest

from src import mixed_workflow as M
from src import scraping as S
from src.output_guard import OutputGuardError
from src.synthetic_demo import SYNTHETIC_HTML


@pytest.fixture
def wikipedia_case(demo_paths):
    root = demo_paths["project_root"]
    snapshot = root / "snapshot.html"
    snapshot.write_bytes(SYNTHETIC_HTML.encode("utf-8"))
    digest = S.sha256_bytes(snapshot.read_bytes())
    df, _ = S.parse_snapshot(snapshot.read_bytes(), rel_path=snapshot.name)
    csv = root / "wiki.csv"
    df.to_csv(csv, index=False)
    manifest = root / "isolated_manifest.csv"
    pd.DataFrame([{"file": snapshot.name, "sha256": digest, "source_url": S.PAGE_URL,
                   "retrieved_at_utc": "2026-12-01T18:34:47Z",
                   "rows": "", "notes": ""}]).to_csv(manifest, index=False)
    return csv, {"snapshot": snapshot, "expected_sha256": digest, "manifest": manifest}


def test_mixed_workflow_refuses_missing_wikipedia_csv(demo_paths):
    with pytest.raises(FileNotFoundError):
        M.run("missing.csv", **demo_paths)
    assert not demo_paths["demo_root"].exists()


@pytest.mark.parametrize("evidence", ["missing", "valid", "wrong_hash", "wrong_source", "unrelated_csv"])
def test_mixed_labels_and_reruns(demo_paths, wikipedia_case, evidence):
    csv, provenance = wikipedia_case
    if evidence == "missing":
        provenance = {}
    elif evidence == "wrong_hash":
        provenance["expected_sha256"] = "0" * 64
    elif evidence == "wrong_source":
        manifest = provenance["manifest"]
        manifest.write_bytes(manifest.read_bytes().replace(b"en.wikipedia.org", b"example.com"))
    elif evidence == "unrelated_csv":
        csv.write_bytes(csv.read_bytes().replace(b"Example University A", b"Unrelated University"))
    original = csv.read_bytes()
    first = M.run(csv, **demo_paths, **provenance)
    outputs = {p: p.read_bytes() for p in demo_paths["demo_root"].rglob("*") if p.is_file()}
    assert first["wikipedia_source"] == (M.VERIFIED_OFFLINE if evidence == "valid" else M.UNVERIFIED)
    assert first["downstream_outputs_are_synthetic"] is True
    assert M.run(csv, **demo_paths, **provenance) == first
    assert {p: p.read_bytes() for p in outputs} == outputs
    assert csv.read_bytes() == original


@pytest.mark.parametrize("failure", ["protected", "missing_config", "symlink"])
def test_mixed_preflight_leaves_inputs_untouched(
    demo_paths, wikipedia_case, protect_demo_path, failure
):
    csv, _ = wikipedia_case
    original = csv.read_bytes()
    root = demo_paths["demo_root"]
    fixture = root / "input" / "m2_extracts_synthetic.csv"
    fixture.parent.mkdir(parents=True)
    fixture.write_text("existing fixture", encoding="utf-8")
    if failure == "protected":
        protect_demo_path(root / "output")
    elif failure == "missing_config":
        demo_paths["config_path"].unlink()
    else:
        stage = root / "output" / "mixed_workflow_summary.json.staging"
        stage.parent.mkdir()
        try:
            stage.symlink_to(csv)
        except (OSError, NotImplementedError) as exc:
            pytest.skip(f"Cannot create symlinks: {exc}")
    with pytest.raises(OutputGuardError):
        M.run(csv, **demo_paths)
    assert fixture.read_text(encoding="utf-8") == "existing fixture"
    assert csv.read_bytes() == original
    assert not (root / "output" / "mixed_workflow_summary.json").exists()
