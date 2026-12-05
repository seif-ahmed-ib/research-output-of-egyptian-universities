from __future__ import annotations

import json

import pandas as pd
import pytest

from src import collect, integration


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


def test_duplicate_lineage_adds_repeated_occurrence_to_existing_mapping(cleaned_sources):
    oa, cr = cleaned_sources
    lineage = pd.DataFrame([{
        "source": "openalex",
        "source_id": "OA-1",
        "raw_ref": '{"file":"data/raw/openalex/pilot/page2.json","locator":"/results/0","source_id":"OA-1"}',
        "survivor_source_id": "OA-1",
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
        "institutions": '[{"institution_id":"I9","ror_id":"https://ror.org/09"}]',
        "authorships": "[]",
    }])
    result = integration.integrate_works(oa, cr, duplicate_lineage=lineage)
    original = result.mapping[result.mapping["source_id"] == "OA-9"].iloc[0]
    survivor = result.mapping[result.mapping["source_id"] == "OA-1"].iloc[0]
    assert original["work_id"] == survivor["work_id"]
    work = result.works[result.works["work_id"] == survivor["work_id"]].iloc[0]
    assert any(item.get("source_id") == "OA-9" for item in json.loads(work["institutions"]))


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
    oa["doi"] = "10/a"
    cr = collect.extract_crossref_items(
        [_cr("CR-1", "unused", affiliations=[])], raw_file="data/raw/crossref/page.json"
    )
    cr["source_id"] = "CR-1"
    ref = json.loads(cr.loc[0, "raw_ref"])
    ref["source_id"] = "CR-1"
    cr.loc[0, "raw_ref"] = json.dumps(ref, sort_keys=True, separators=(",", ":"))
    cr["doi"] = "10/a"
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
    oa["doi"] = "10/a"
    cr = collect.extract_crossref_items([_cr("CR-1", "unused", affiliations=[])], raw_file="data/raw/crossref/page.json")
    cr["source_id"] = "CR-1"
    ref = json.loads(cr.loc[0, "raw_ref"])
    ref["source_id"] = "CR-1"
    cr.loc[0, "raw_ref"] = json.dumps(ref, sort_keys=True, separators=(",", ":"))
    cr["doi"] = "10/a"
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
    with pytest.raises(ValueError, match="demo"):
        integration.write_integration_outputs(result, tmp_path / "output", dataset_mode="synthetic")


def test_write_bundle_includes_empty_unmatched_header(cleaned_sources, tmp_path):
    result = integration.integrate_works(*cleaned_sources)
    root = tmp_path / "demo" / "member2" / "output"
    paths = integration.write_integration_outputs(result, root, dataset_mode="synthetic")
    assert all(path.is_file() for path in paths.values())
    unmatched = pd.read_csv(paths["unmatched"])
    assert list(unmatched.columns) == list(integration.UNMATCHED_COLUMNS)
    assert unmatched.empty


def test_repeated_offline_write_is_deterministic(cleaned_sources, tmp_path):
    first = integration.integrate_works(*cleaned_sources)
    second = integration.integrate_works(*cleaned_sources)
    root = tmp_path / "demo" / "member2"
    p1 = integration.write_integration_outputs(first, root / "a", dataset_mode="synthetic")
    p2 = integration.write_integration_outputs(second, root / "b", dataset_mode="synthetic")
    assert p1["works"].read_bytes() == p2["works"].read_bytes()
    assert p1["mapping"].read_bytes() == p2["mapping"].read_bytes()
