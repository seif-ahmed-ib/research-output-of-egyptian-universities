from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src import abstract_rebuilder, collect, integration


def _oa(source_id, doi, *, title="OA title", institutions=None, citation=4):
    if institutions is None:
        institutions = [{
            "id": "https://openalex.org/I1",
            "ror": "https://ror.org/01",
            "display_name": "University One",
            "country_code": "EG",
        }]
    return {
        "id": source_id,
        "doi": doi,
        "display_name": title,
        "publication_date": "2024-01-01",
        "publication_year": 2024,
        "type": "article",
        "authorships": [{"author": {"id": "A1"}, "institutions": institutions}],
        "countries_distinct": [item.get("country_code") for item in institutions if item.get("country_code")],
        "abstract_inverted_index": {"data": [0]},
        "cited_by_count": citation,
        "topics": [{"id": "T1"}],
        "primary_location": {"source": {"host_organization_name": "OA publisher"}},
    }


def _cr(source_id, doi, *, title="CR title", affiliations=None, citation=20):
    if affiliations is None:
        affiliations = [{"name": "University One", "ROR": "https://ror.org/01"}]
    return {
        "DOI": source_id,
        "title": [title],
        "published": {"date-parts": [[2024]]},
        "type": "journal-article",
        "author": [{"given": "A", "family": "B", "affiliation": affiliations}],
        "is-referenced-by-count": citation,
        "subject": ["Subject"],
        "publisher": "CR publisher",
    }


def _json_pointer(value, pointer):
    current = value
    for token in pointer.split("/")[1:]:
        token = token.replace("~1", "/").replace("~0", "~")
        current = current[int(token)] if isinstance(current, list) else current[token]
    return current


@pytest.fixture
def cleaned_sources():
    oa = collect.extract_openalex_items(
        [
            _oa("OA-1", "raw-a"),
            _oa("OA-2", None, title="OA no DOI"),
            _oa("OA-3", "raw-b", title="OA B"),
        ],
        raw_file="data/raw/openalex/pilot/page.json",
    )
    cr = collect.extract_crossref_items(
        [
            _cr("CR-1", "unused"),
            _cr("CR-2", "unused", title="CR no DOI"),
            _cr("CR-3", "unused", title="CR C"),
        ],
        raw_file="data/raw/crossref/pilot/page.json",
    )
    # Simulate M4 output: source identity stays original, DOI is normalized.
    cr["source_id"] = pd.array(["CR-1", "CR-2", "CR-3"], dtype="string")
    for index, source_id in enumerate(cr["source_id"]):
        ref = json.loads(cr.loc[index, "raw_ref"])
        ref["source_id"] = str(source_id)
        cr.loc[index, "raw_ref"] = json.dumps(ref, sort_keys=True, separators=(",", ":"))
    oa["doi"] = pd.array(["10.1234/a", pd.NA, "10.1234/b"], dtype="string")
    cr["doi"] = pd.array(["10.1234/a", pd.NA, "10.1234/c"], dtype="string")
    return oa, cr


def test_doi_outer_merge_and_null_isolation(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    assert len(result.works) == 5
    assert result.stats["both"] == 1
    assert result.stats["openalex_only"] == 2
    assert result.stats["crossref_only"] == 2
    assert result.works["work_id"].is_unique
    assert result.works["doi"].dropna().is_unique


def test_mapping_retains_every_logical_source_id(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    assert len(result.mapping) == 6
    assert not result.mapping.duplicated(["source", "source_id"]).any()
    assert set(result.mapping["work_id"]) <= set(result.works["work_id"])
    shared = result.mapping[result.mapping["source_id"].isin(["OA-1", "CR-1"])]
    assert shared["work_id"].nunique() == 1


def test_crossref_and_openalex_missing_dois_never_match(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    missing = result.works[result.works["doi"].isna()]
    assert len(missing) == 2
    assert set(missing["source_presence"]) == {"openalex_only", "crossref_only"}


def test_work_id_is_reproducible_and_not_row_number(cleaned_sources):
    first = integration.integrate_works(*cleaned_sources)
    second = integration.integrate_works(*cleaned_sources)
    assert list(first.works["work_id"]) == list(second.works["work_id"])
    assert integration.deterministic_work_id(doi="10.1234/a", source=None, source_id=None).startswith("wk_")


def test_field_priority_and_openalex_only_citation_metric(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    both = result.works[result.works["source_presence"] == "both"].iloc[0]
    assert both["title"] == "OA title"
    assert both["publisher"] == "CR publisher"
    assert both["citation_count"] == 4
    evidence = json.loads(both["field_sources"])
    assert evidence["title"]["source"] == "openalex"
    assert evidence["publisher"]["source"] == "crossref"
    cr_only = result.works[result.works["source_presence"] == "crossref_only"]
    assert cr_only["citation_count"].isna().all()


def test_contributing_affiliations_and_refs_are_preserved(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    both = result.works[result.works["source_presence"] == "both"].iloc[0]
    institutions = json.loads(both["institutions"])
    assert {item["source"] for item in institutions} == {"openalex", "crossref"}
    refs = json.loads(both["source_refs"])
    assert len(refs) == 2


def test_retained_affiliation_locators_resolve_against_saved_raw_records(tmp_path):
    root = tmp_path / "raw-backed"
    oa_path = root / "data" / "raw" / "openalex" / "page.json"
    cr_path = root / "data" / "raw" / "crossref" / "page.json"
    oa_path.parent.mkdir(parents=True)
    cr_path.parent.mkdir(parents=True)
    oa_record = _oa("W-RAW", "10.9000/raw", institutions=[])
    oa_record["authorships"] = [
        {"author": {"id": "A0"}, "institutions": []},
        {"author": {"id": "A1"}, "institutions": [{
            "id": "OA-TARGET", "ror": None, "display_name": "OA target", "country_code": None,
        }]},
    ]
    cr_record = _cr("10.9000/raw", "unused", affiliations=[])
    cr_record["author"] = [{
        "given": "A", "family": "B", "affiliation": [
            {"id": "CR-FOREIGN", "name": "Foreign", "country_code": "US"},
            {"id": "CR-TARGET", "name": "CR target", "country_code": None},
        ],
    }]
    oa_path.write_text(json.dumps({"meta": {}, "results": [oa_record]}), encoding="utf-8")
    cr_path.write_text(json.dumps({"message": {"items": [cr_record]}}), encoding="utf-8")
    oa = collect.extract_snapshot_file(oa_path, source="openalex", project_root=root)
    cr = collect.extract_snapshot_file(cr_path, source="crossref", project_root=root)
    oa["doi"] = pd.array(["10.9000/raw"], dtype="string")
    cr["doi"] = pd.array(["10.9000/raw"], dtype="string")
    result = integration.resolve_institutions(
        integration.integrate_works(oa, cr),
        pd.DataFrame({"university_id": ["U-OTHER"], "ror_id": ["https://ror.org/other"]}),
    )
    config = root / "config.yaml"
    config.write_text(
        "paths:\n  raw: data/raw\n  interim: data/interim\n  final: data/final\n"
        "  rejected: data/rejected\n  reports: reports\n  manifest: data/raw/MANIFEST.csv\n",
        encoding="utf-8",
    )
    outputs = integration.write_integration_outputs(
        result, root / "demo" / "member2", dataset_mode="synthetic",
        project_root=root, config_path=config,
    )
    unmatched = pd.read_csv(outputs["unmatched"])
    expected = {
        "OA-TARGET": "/authorships/1/institutions/0",
        "CR-TARGET": "/author/0/affiliation/1",
    }
    for institution_id, locator in expected.items():
        row = unmatched[unmatched["institution_id"] == institution_id].iloc[0]
        ref = json.loads(row["raw_ref"])
        raw_payload = json.loads((root / ref["file"]).read_text(encoding="utf-8"))
        reached = _json_pointer(raw_payload, ref["locator"] + locator)
        assert row["affiliation_locator"] == locator
        assert reached["id"] == institution_id


def test_duplicate_lineage_adds_repeated_occurrence_to_existing_mapping(cleaned_sources):
    oa, cr = cleaned_sources
    lineage = pd.DataFrame([{
        "source": "openalex",
        "source_id": "OA-1",
        "raw_ref": '{"file":"data/raw/openalex/pilot/page2.json","locator":"/results/0","source_id":"OA-1"}',
        "survivor_source_id": "OA-1",
        "survivor_raw_ref": oa.loc[0, "raw_ref"],
        "institutions": "[]",
        "authorships": "[]",
    }])
    result = integration.integrate_works(oa, cr, duplicate_lineage=lineage)
    mapping = result.mapping[(result.mapping["source"] == "openalex") & (result.mapping["source_id"] == "OA-1")].iloc[0]
    assert len(json.loads(mapping["raw_ref"])) == 2
    assert result.stats["duplicate_lineage_occurrences_added"] == 1


def test_duplicate_lineage_preserves_distinct_original_source_id_and_affiliation(cleaned_sources):
    oa, cr = cleaned_sources
    lineage = pd.DataFrame([{
        "source": "openalex",
        "source_id": "OA-9",
        "raw_ref": '{"file":"data/raw/openalex/pilot/page2.json","locator":"/results/1","source_id":"OA-9"}',
        "survivor_source_id": "OA-1",
        "survivor_raw_ref": oa.loc[0, "raw_ref"],
        "institutions": '[{"institution_id":"I9","ror_id":"https://ror.org/09","author_index":0,"institution_index":0}]',
        "authorships": "[]",
    }])
    result = integration.integrate_works(oa, cr, duplicate_lineage=lineage)
    original = result.mapping[result.mapping["source_id"] == "OA-9"].iloc[0]
    survivor = result.mapping[result.mapping["source_id"] == "OA-1"].iloc[0]
    assert original["work_id"] == survivor["work_id"]
    work = result.works[result.works["work_id"] == survivor["work_id"]].iloc[0]
    assert any(item.get("source_id") == "OA-9" for item in json.loads(work["institutions"]))


def test_crossref_duplicate_keeps_original_affiliation_coordinate(cleaned_sources):
    oa, cr = cleaned_sources
    contributor_ref = (
        '{"file":"data/raw/crossref/pilot/page2.json",'
        '"locator":"/message/items/1","source_id":"CR-9"}'
    )
    lineage = pd.DataFrame([{
        "source": "crossref",
        "source_id": "CR-9",
        "raw_ref": contributor_ref,
        "survivor_source_id": "CR-1",
        "survivor_raw_ref": cr.loc[0, "raw_ref"],
        "institutions": '[{"institution_id":"I-UNKNOWN","country_code":null,'
                        '"author_index":0,"affiliation_index":1}]',
        "authorships": "[]",
    }])
    result = integration.integrate_works(oa, cr, duplicate_lineage=lineage)
    resolved = integration.resolve_institutions(
        result,
        pd.DataFrame({"university_id": ["U1"], "ror_id": ["https://ror.org/01"]}),
    )
    unmatched = resolved.unmatched[
        (resolved.unmatched["source"] == "crossref")
        & (resolved.unmatched["source_id"] == "CR-9")
    ].iloc[0]
    assert json.loads(unmatched["raw_ref"])["locator"] == "/message/items/1"
    assert unmatched["affiliation_locator"] == "/author/0/affiliation/1"


def test_duplicate_lineage_requires_resolvable_survivor(cleaned_sources):
    lineage = pd.DataFrame([{
        "source": "openalex",
        "source_id": "OA-9",
        "raw_ref": '{"file":"data/raw/openalex/page.json","locator":"/results/9","source_id":"OA-9"}',
        "survivor_source_id": "OA-MISSING",
    }])
    with pytest.raises(ValueError, match="survivor"):
        integration.integrate_works(*cleaned_sources, duplicate_lineage=lineage)


def test_inputs_are_not_mutated(cleaned_sources):
    oa, cr = cleaned_sources
    oa_before = oa.copy(deep=True)
    cr_before = cr.copy(deep=True)
    integration.integrate_works(oa, cr)
    pd.testing.assert_frame_equal(oa, oa_before)
    pd.testing.assert_frame_equal(cr, cr_before)


def test_duplicate_non_null_doi_stops_handoff(cleaned_sources):
    oa, cr = cleaned_sources
    duplicate = oa.iloc[[0]].copy()
    duplicate["source_id"] = "OA-X"
    ref = json.loads(duplicate.iloc[0]["raw_ref"])
    ref["source_id"] = "OA-X"
    ref["locator"] = "/results/99"
    duplicate["raw_ref"] = json.dumps(ref, sort_keys=True, separators=(",", ":"))
    oa = pd.concat([oa, duplicate], ignore_index=True)
    with pytest.raises(ValueError, match="DOI"):
        integration.integrate_works(oa, cr)


def test_duplicate_source_id_stops_handoff(cleaned_sources):
    oa, cr = cleaned_sources
    oa.loc[1, "source_id"] = oa.loc[0, "source_id"]
    with pytest.raises(ValueError, match="source_id"):
        integration.integrate_works(oa, cr)


def test_invalid_or_conflicting_raw_ref_stops_handoff(cleaned_sources):
    oa, cr = cleaned_sources
    ref = json.loads(oa.loc[0, "raw_ref"])
    ref["source_id"] = "OTHER"
    oa.loc[0, "raw_ref"] = json.dumps(ref)
    with pytest.raises(ValueError, match="raw_ref|contradicts"):
        integration.integrate_works(oa, cr)


def test_custom_field_priority_is_parameterized(cleaned_sources):
    result = integration.integrate_works(
        *cleaned_sources,
        field_priority={"title": ("crossref", "openalex")},
    )
    both = result.works[result.works["source_presence"] == "both"].iloc[0]
    assert both["title"] == "CR title"


def test_resolve_ror_and_keep_foreign_affiliation_out_of_unmatched():
    oa = collect.extract_openalex_items(
        [_oa(
            "OA-1",
            "raw-a",
            institutions=[
                {"id": "I1", "ror": "https://ror.org/01", "display_name": "Egypt", "country_code": "EG"},
                {"id": "I-US", "ror": "https://ror.org/us", "display_name": "Foreign", "country_code": "US"},
                {"id": "I-X", "ror": None, "display_name": "Unknown", "country_code": None},
            ],
        )],
        raw_file="data/raw/openalex/page.json",
    )
    oa["doi"] = "10.1234/a"
    cr = collect.extract_crossref_items(
        [_cr("CR-1", "unused", affiliations=[])], raw_file="data/raw/crossref/page.json"
    )
    cr["source_id"] = "CR-1"
    ref = json.loads(cr.loc[0, "raw_ref"])
    ref["source_id"] = "CR-1"
    cr.loc[0, "raw_ref"] = json.dumps(ref, sort_keys=True, separators=(",", ":"))
    cr["doi"] = "10.1234/a"
    result = integration.integrate_works(oa, cr)
    universities = pd.DataFrame({"university_id": ["U1"], "ror_id": ["https://ror.org/01"]})
    resolved = integration.resolve_institutions(result, universities)
    institutions = json.loads(resolved.works.loc[0, "institutions"])
    assert any(item.get("university_id") == "U1" for item in institutions)
    assert resolved.stats["known_foreign_affiliations"] == 1
    assert len(resolved.unmatched) == 1
    assert resolved.unmatched.iloc[0]["reason"] == "unknown_country"


def test_openalex_id_crosswalk_resolves_without_name_matching():
    oa = collect.extract_openalex_items(
        [_oa("OA-1", "raw-a", institutions=[{
            "id": "I1", "ror": None, "display_name": "Name is irrelevant", "country_code": "EG"
        }])],
        raw_file="data/raw/openalex/page.json",
    )
    oa["doi"] = "10.1234/a"
    cr = collect.extract_crossref_items([_cr("CR-1", "unused", affiliations=[])], raw_file="data/raw/crossref/page.json")
    cr["source_id"] = "CR-1"
    ref = json.loads(cr.loc[0, "raw_ref"])
    ref["source_id"] = "CR-1"
    cr.loc[0, "raw_ref"] = json.dumps(ref, sort_keys=True, separators=(",", ":"))
    cr["doi"] = "10.1234/a"
    result = integration.integrate_works(oa, cr)
    universities = pd.DataFrame({"university_id": ["U1"], "ror_id": ["https://ror.org/01"]})
    resolved = integration.resolve_institutions(
        result,
        universities,
        openalex_institution_to_ror={"I1": "https://ror.org/01"},
    )
    assert resolved.unmatched.empty
    assert json.loads(resolved.works.loc[0, "institutions"])[0]["university_id"] == "U1"


def test_university_lookup_must_be_many_to_one_safe(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    universities = pd.DataFrame({
        "university_id": ["U1", "U2"],
        "ror_id": ["https://ror.org/01", "https://ror.org/01"],
    })
    with pytest.raises(ValueError, match="unique"):
        integration.resolve_institutions(result, universities)


def test_report_uses_measured_counts_and_denominators(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    report = integration.build_integration_report(
        result,
        dataset_mode="synthetic",
        limitations=["Fixture only."],
    )
    assert "Integrated works | 5" in report
    assert "1/3" in report
    assert "not global coverage claims" in report
    assert "Fixture only" in report
    assert "Non-real data" in report


def test_synthetic_outputs_must_stay_under_demo(cleaned_sources, tmp_path):
    result = integration.integrate_works(*cleaned_sources)
    project = tmp_path / "project"
    project.mkdir()
    config = project / "config.yaml"
    config.write_text(
        "paths:\n  raw: protected/raw\n  interim: protected/interim\n  final: protected/final\n"
        "  rejected: protected/rejected\n  reports: protected/reports\n  manifest: protected/raw/MANIFEST.csv\n",
        encoding="utf-8",
    )
    sentinel = project / "protected" / "raw" / "sentinel.txt"
    sentinel.parent.mkdir(parents=True)
    sentinel.write_bytes(b"keep")
    with pytest.raises(PermissionError, match="overlap|protected"):
        integration.write_integration_outputs(
            result, project / "protected" / "raw" / "custom",
            dataset_mode="synthetic", project_root=project, config_path=config,
        )
    assert sentinel.read_bytes() == b"keep"


def test_write_bundle_includes_empty_unmatched_header(cleaned_sources, tmp_path):
    result = integration.integrate_works(*cleaned_sources)
    root = tmp_path / "demo" / "member2" / "output"
    paths = integration.write_integration_outputs(result, root, dataset_mode="synthetic")
    assert all(path.is_file() for path in paths.values())
    unmatched = pd.read_csv(paths["unmatched"])
    assert list(unmatched.columns) == list(integration.UNMATCHED_COLUMNS)
    assert unmatched.empty


def test_real_mode_allows_disposable_nonofficial_staging(cleaned_sources, tmp_path):
    result = integration.integrate_works(*cleaned_sources)
    root = tmp_path / "real-staging"
    paths = integration.write_integration_outputs(result, root, dataset_mode="real")
    assert all(path.is_file() for path in paths.values())
    assert pd.read_csv(paths["works"])["work_id"].nunique() == 5


def test_real_mode_cli_writes_disposable_nonofficial_staging(cleaned_sources, tmp_path):
    oa, cr = cleaned_sources
    project = tmp_path / "project"
    project.mkdir()
    config = project / "config.yaml"
    config.write_text(
        "paths:\n  raw: data/raw\n  interim: data/interim\n  final: data/final\n"
        "  rejected: data/rejected\n  reports: reports\n  manifest: data/raw/MANIFEST.csv\n",
        encoding="utf-8",
    )
    oa_path, cr_path = tmp_path / "oa.csv", tmp_path / "cr.csv"
    universities = tmp_path / "universities.csv"
    oa.to_csv(oa_path, index=False)
    cr.to_csv(cr_path, index=False)
    universities.write_text("university_id,ror_id\nU1,https://ror.org/01\n", encoding="utf-8")
    staging = tmp_path / "cli-staging"
    assert integration.main([
        "--openalex", str(oa_path), "--crossref", str(cr_path),
        "--universities", str(universities), "--output-root", str(staging),
        "--dataset-mode", "real", "--project-root", str(project),
        "--config", str(config),
    ]) == 0
    assert (staging / "data" / "interim" / "integrated_works.csv").is_file()


def test_real_mode_rejects_official_overlap_without_approval(cleaned_sources, tmp_path):
    result = integration.integrate_works(*cleaned_sources)
    project = tmp_path / "project"
    project.mkdir()
    config = project / "config.yaml"
    config.write_text(
        "paths:\n  raw: data/raw\n  interim: data/interim\n  final: data/final\n"
        "  rejected: data/rejected\n  reports: reports\n  manifest: data/raw/MANIFEST.csv\n",
        encoding="utf-8",
    )
    sentinel = project / "data" / "interim" / "sentinel.txt"
    sentinel.parent.mkdir(parents=True)
    sentinel.write_bytes(b"keep")
    with pytest.raises(PermissionError, match="Official"):
        integration.write_integration_outputs(
            result, project, dataset_mode="real", project_root=project, config_path=config
        )
    assert sentinel.read_bytes() == b"keep"


def test_repeated_offline_write_is_deterministic(cleaned_sources, tmp_path):
    first = integration.integrate_works(*cleaned_sources)
    second = integration.integrate_works(*cleaned_sources)
    root = tmp_path / "demo" / "member2"
    p1 = integration.write_integration_outputs(first, root / "a", dataset_mode="synthetic")
    p2 = integration.write_integration_outputs(second, root / "b", dataset_mode="synthetic")
    assert p1["works"].read_bytes() == p2["works"].read_bytes()
    assert p1["mapping"].read_bytes() == p2["mapping"].read_bytes()


def test_duplicate_lineage_graph_is_order_independent():
    records = [
        _oa("B", "raw", institutions=[{"id": "U3", "ror": None, "display_name": "U3", "country_code": None}]),
        _oa("A", "raw", institutions=[{"id": "U1", "ror": None, "display_name": "U1", "country_code": None}]),
        _oa("A", "raw", institutions=[{"id": "U2", "ror": None, "display_name": "U2", "country_code": None}]),
    ]
    extracts = collect.extract_openalex_items(records, raw_file="data/raw/openalex/bridge.json")
    cleaned = extracts.iloc[[0]].copy()
    cleaned["doi"] = "10.1234/bridge"
    empty_crossref = pd.DataFrame(columns=collect.EXTRACT_COLUMNS)
    refs = list(extracts["raw_ref"])
    rows = [
        {
            "source": "openalex", "source_id": "A", "raw_ref": refs[2],
            "survivor_source_id": "A", "survivor_raw_ref": refs[1],
            "institutions": extracts.loc[2, "institutions"], "authorships": extracts.loc[2, "authorships"],
        },
        {
            "source": "openalex", "source_id": "A", "raw_ref": refs[1],
            "survivor_source_id": "B", "survivor_raw_ref": refs[0],
            "institutions": extracts.loc[1, "institutions"], "authorships": extracts.loc[1, "authorships"],
        },
    ]
    first = integration.integrate_works(cleaned, empty_crossref, duplicate_lineage=pd.DataFrame(rows))
    second = integration.integrate_works(cleaned, empty_crossref, duplicate_lineage=pd.DataFrame(list(reversed(rows))))
    left = first.mapping.sort_values(["source", "source_id"]).reset_index(drop=True)
    right = second.mapping.sort_values(["source", "source_id"]).reset_index(drop=True)
    pd.testing.assert_frame_equal(left, right)
    assert left["work_id"].nunique() == 1
    a_refs = json.loads(left[left["source_id"] == "A"].iloc[0]["raw_ref"])
    assert {ref["locator"] for ref in a_refs} == {"/results/1", "/results/2"}
    work = first.works.iloc[0]
    assert {ref["locator"] for ref in json.loads(work["source_refs"])} == {"/results/0", "/results/1", "/results/2"}
    assert {item["institution_id"] for item in json.loads(work["institutions"])} == {"U1", "U2", "U3"}
    expanded = abstract_rebuilder.expand_mapping(first.mapping, extracts, allow_missing_occurrences=False)
    assert len(expanded) == 3
    assert expanded["raw_ref"].nunique() == 3


def test_duplicate_lineage_rejects_cycles_and_fake_survivor_locator(cleaned_sources):
    cycle = pd.DataFrame([
        {"source": "openalex", "source_id": "X", "raw_ref": '{"file":"x.json","locator":"/0","source_id":"X"}', "survivor_source_id": "Y"},
        {"source": "openalex", "source_id": "Y", "raw_ref": '{"file":"y.json","locator":"/0","source_id":"Y"}', "survivor_source_id": "X"},
    ])
    with pytest.raises(ValueError, match="Cycle"):
        integration.integrate_works(*cleaned_sources, duplicate_lineage=cycle)
    fake = pd.DataFrame([{
        "source": "openalex", "source_id": "X",
        "raw_ref": '{"file":"x.json","locator":"/0","source_id":"X"}',
        "survivor_source_id": "OA-1",
        "survivor_raw_ref": '{"file":"missing.json","locator":"/0","source_id":"OA-1"}',
    }])
    with pytest.raises(ValueError, match="survivor_raw_ref"):
        integration.integrate_works(*cleaned_sources, duplicate_lineage=fake)


def test_duplicate_affiliation_evidence_is_deduplicated_with_original_provenance(cleaned_sources):
    edge = {
        "source": "openalex", "source_id": "OA-X",
        "raw_ref": '{"file":"data/raw/openalex/x.json","locator":"/results/3","source_id":"OA-X"}',
        "survivor_source_id": "OA-1",
        "survivor_raw_ref": cleaned_sources[0].loc[0, "raw_ref"],
        "institutions": '[{"institution_id":"IX","country_code":null,"affiliation_locator":"/authorships/0/institutions/0"}]',
    }
    result = integration.integrate_works(*cleaned_sources, duplicate_lineage=pd.DataFrame([edge, edge]))
    target_work = result.mapping[result.mapping["source_id"] == "OA-X"].iloc[0]["work_id"]
    work = result.works[result.works["work_id"] == target_work].iloc[0]
    matching = [item for item in json.loads(work["institutions"]) if item.get("source_id") == "OA-X"]
    assert len(matching) == 1
    assert matching[0]["contributor_raw_ref"]["locator"] == "/results/3"


def test_bare_duplicate_edge_requires_recoverable_payload(cleaned_sources):
    oa, cr = cleaned_sources
    raw_ref = '{"file":"data/raw/openalex/bare.json","locator":"/results/0","source_id":"OA-X"}'
    lineage = pd.DataFrame([{
        "source": "openalex", "source_id": "OA-X", "raw_ref": raw_ref,
        "survivor_source_id": "OA-1", "survivor_raw_ref": oa.loc[0, "raw_ref"],
    }])
    with pytest.raises(ValueError, match="no recoverable institutions payload"):
        integration.integrate_works(oa, cr, duplicate_lineage=lineage)
    payloads = pd.DataFrame([{
        "source": "openalex", "source_id": "OA-X", "raw_ref": raw_ref,
        "institutions": "[]", "authorships": "[]",
    }])
    result = integration.integrate_works(
        oa, cr, duplicate_lineage=lineage, duplicate_payloads=payloads
    )
    assert "OA-X" in set(result.mapping["source_id"])


def test_conflicting_duplicate_affiliation_coordinate_is_rejected(cleaned_sources):
    oa, cr = cleaned_sources
    common = {
        "source": "openalex", "source_id": "OA-X",
        "raw_ref": '{"file":"data/raw/openalex/conflict.json","locator":"/results/0","source_id":"OA-X"}',
        "survivor_source_id": "OA-1", "survivor_raw_ref": oa.loc[0, "raw_ref"],
        "authorships": "[]",
    }
    first = {**common, "institutions": '[{"institution_id":"I1","author_index":0,"institution_index":0}]'}
    second = {**common, "institutions": '[{"institution_id":"I2","author_index":0,"institution_index":0}]'}
    with pytest.raises(ValueError, match="Conflicting affiliation payload"):
        integration.integrate_works(oa, cr, duplicate_lineage=pd.DataFrame([first, second]))


@pytest.mark.parametrize(
    "column,value,match",
    [
        ("doi", "INVALID", "DOI"),
        ("citation_count", -1, "citation_count"),
        ("institutions", '{"id":"I1"}', "JSON array"),
        ("countries", '"EG"', "JSON array"),
        ("abstract_inverted_index", "[]", "JSON object"),
        ("topics", '[{"id":1,"id":2}]', "strict JSON"),
        ("topics", "null", "JSON null"),
        ("institutions", "null", "JSON null"),
        ("abstract_inverted_index", "null", "JSON null"),
    ],
)
def test_typed_cleaned_boundary_is_strict(cleaned_sources, column, value, match):
    oa, cr = cleaned_sources
    oa = oa.copy()
    oa.at[0, column] = value
    with pytest.raises(ValueError, match=match):
        integration.integrate_works(oa, cr)


def test_header_only_cleaned_inputs_are_valid_and_rates_are_na(tmp_path):
    empty = pd.DataFrame(columns=integration.EXTRACT_COLUMNS)
    result = integration.integrate_works(empty, empty)
    assert result.works.empty and result.mapping.empty
    report = integration.build_integration_report(result, dataset_mode="synthetic")
    assert "0/0 = N/A" in report
    csv_path = tmp_path / "empty.csv"
    csv_path.write_text(",".join(integration.EXTRACT_COLUMNS) + "\n", encoding="utf-8")
    restored = integration.read_cleaned_csv(csv_path)
    assert restored.empty and list(restored.columns) == list(integration.EXTRACT_COLUMNS)


def test_csv_preflight_rejects_duplicate_headers_and_wrong_width(tmp_path):
    duplicate = tmp_path / "duplicate.csv"
    duplicate.write_text("source,source\nopenalex,x\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        integration.read_cleaned_csv(duplicate)
    wrong = tmp_path / "wrong.csv"
    wrong.write_text(",".join(integration.EXTRACT_COLUMNS) + "\n" + ",".join(["x"] * 13) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="fields"):
        integration.read_cleaned_csv(wrong)


def test_ror_crosswalk_conflict_is_unresolved(cleaned_sources):
    result = integration.integrate_works(*cleaned_sources)
    universities = pd.DataFrame({"university_id": ["U1", "U2"], "ror_id": ["https://ror.org/01", "https://ror.org/02"]})
    resolved = integration.resolve_institutions(
        result, universities, openalex_institution_to_ror={"https://openalex.org/I1": "https://ror.org/02"}
    )
    conflicts = resolved.unmatched[resolved.unmatched["reason"] == "conflicting_ror_evidence"]
    assert len(conflicts) >= 1
    institutions = json.loads(resolved.works.iloc[0]["institutions"])
    assert not any(item.get("institution_id") == "https://openalex.org/I1" and item.get("university_id") for item in institutions)


def test_openalex_crosswalk_never_resolves_same_literal_crossref_id():
    oa = collect.extract_openalex_items(
        [_oa("OA-1", "raw", institutions=[{
            "id": "I1", "ror": None, "display_name": "OA institution", "country_code": "EG"
        }])],
        raw_file="data/raw/openalex/page.json",
    )
    cr = collect.extract_crossref_items(
        [_cr("CR-1", "raw", affiliations=[{"id": "I1", "name": "CR affiliation"}])],
        raw_file="data/raw/crossref/page.json",
    )
    cr["source_id"] = "CR-1"
    cr_ref = json.loads(cr.loc[0, "raw_ref"])
    cr_ref["source_id"] = "CR-1"
    cr.loc[0, "raw_ref"] = json.dumps(cr_ref, sort_keys=True, separators=(",", ":"))
    oa["doi"] = "10.1234/shared"
    cr["doi"] = "10.1234/shared"
    result = integration.integrate_works(oa, cr)
    resolved = integration.resolve_institutions(
        result,
        pd.DataFrame({"university_id": ["U1"], "ror_id": ["https://ror.org/01"]}),
        openalex_institution_to_ror={"I1": "https://ror.org/01"},
    )
    institutions = json.loads(resolved.works.loc[0, "institutions"])
    oa_item = next(item for item in institutions if item["source"] == "openalex")
    cr_item = next(item for item in institutions if item["source"] == "crossref")
    assert oa_item["university_id"] == "U1"
    assert "university_id" not in cr_item
    assert len(resolved.unmatched[resolved.unmatched["source"] == "crossref"]) == 1


def test_crosswalk_reader_rejects_duplicate_ids(tmp_path):
    path = tmp_path / "crosswalk.csv"
    path.write_text(
        "openalex_institution_id,ror_id,status\nI1,https://ror.org/01,matched\nI1,https://ror.org/02,matched\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="unique"):
        integration.read_openalex_ror_crosswalk(path)
