"""Abstract reconstruction, selection and mapping validation tests (synthetic data only)."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from src import abstract_rebuilder as A
from src.raw_ref import RawRefError, strict_json_loads

FILE = "demo/member3/input/openalex_synthetic.csv"


def ref(locator: str, file: str = FILE) -> str:
    return json.dumps({"file": file, "locator": locator}, sort_keys=True, separators=(",", ":"))


def extracts_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=["source", "source_id", "title", "abstract_inverted_index", "raw_ref"])


# ---- rebuild_abstract: spec table -----------------------------------------------
@pytest.mark.parametrize("index, expected_text, expected_status", [
    ('{"research":[2,0],"data":[1]}', "research data research", "complete"),
    ('{"data":[0],"science":[2]}', "data science", "partial"),
    ("{}", None, "missing"),
    (None, None, "missing"),
    ('{"data":[0],"science":[0]}', None, "invalid"),
    ('{"data":[-1]}', None, "invalid"),
])
def test_spec_table_cases(index, expected_text, expected_status):
    text, status, _ = A.rebuild_abstract(index)
    assert (text, status) == (expected_text, expected_status)


@pytest.mark.parametrize("index, reason", [
    ('{"data":[0],"data":[1]}', "malformed_json"),          # duplicate key rejected at decode
    ('{"data":[NaN]}', "malformed_json"),
    ('{"data":[0', "malformed_json"),
    ('["data"]', "not_a_mapping"),
    ('{"data":[true]}', "invalid_position"),                 # bool is not an integer position
    ('{"data":[1.0]}', "invalid_position"),
    ('{"data":[]}', "positions_not_nonempty_list"),
    ('{"data":"0"}', "positions_not_nonempty_list"),
    ('{"data":[0,0]}', "repeated_position_for_word"),
    ('{"  ":[0]}', "blank_token"),
    ("   ", "empty_cell"),
])
def test_invalid_inputs_are_flagged_with_reason(index, reason):
    text, status, got = A.rebuild_abstract(index)
    assert text is None
    assert status in {"invalid", "missing"}
    assert got == reason


def test_unordered_repeated_words_and_internal_gap_are_partial():
    text, status, _ = A.rebuild_abstract('{"the":[0,4],"cat":[1],"sat":[3]}')
    assert status == "partial"
    assert text == "the cat sat the"                          # observed words only, no placeholders


def test_starting_gap_is_partial():
    assert A.rebuild_abstract('{"data":[1],"science":[2]}')[1] == "partial"


def test_very_large_sparse_positions_do_not_allocate():
    text, status, _ = A.rebuild_abstract('{"data":[999999999999]}')
    assert (text, status) == ("data", "partial")


def test_conflict_detected_across_words():
    assert A.rebuild_abstract('{"a":[0],"b":[0]}')[1] == "invalid"


def test_duplicate_key_regression_in_strict_decoder():
    with pytest.raises(RawRefError):
        strict_json_loads('{"data":[0],"data":[1]}')


# ---- reconstruct_abstracts ---------------------------------------------------------
def test_reconstruct_one_attempt_per_occurrence_including_missing_source_ids():
    frame = extracts_frame([
        {"source": "openalex", "source_id": "W1", "title": "T1",
         "abstract_inverted_index": '{"research":[2,0],"data":[1]}', "raw_ref": ref("works/row1")},
        {"source": "openalex", "source_id": "", "title": "T2",
         "abstract_inverted_index": "", "raw_ref": ref("works/row2")},
        {"source": "crossref", "source_id": "W1", "title": "T3",          # repeated source id, distinct ref
         "abstract_inverted_index": '{"data":[0],"science":[2]}', "raw_ref": ref("cr/row1")},
    ])
    out = A.reconstruct_abstracts(frame)
    assert list(out.columns) == A.RECONSTRUCTED_COLUMNS
    assert list(out["status"]) == ["complete", "missing", "partial"]
    assert pd.isna(out.iloc[1]["source_id"])
    assert out.iloc[2]["source_id"] == "W1"
    assert out["raw_ref"].is_unique


def test_reconstruct_is_deterministic():
    frame = extracts_frame([{"source": "openalex", "source_id": "W1", "title": "T",
                             "abstract_inverted_index": '{"b":[1],"a":[0]}', "raw_ref": ref("x/row1")}])
    assert A.reconstruct_abstracts(frame).equals(A.reconstruct_abstracts(frame))


def test_duplicate_occurrence_identity_is_rejected_explicitly():
    frame = extracts_frame([
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("a/row1")},
        {"source": "openalex", "source_id": "W2", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("a/row1")},
    ])
    with pytest.raises(A.AbstractRebuildError, match="duplicate occurrence"):
        A.reconstruct_abstracts(frame)


def test_header_only_valid_input_gives_empty_table():
    frame = extracts_frame([])
    out = A.reconstruct_abstracts(frame)
    assert list(out.columns) == A.RECONSTRUCTED_COLUMNS
    assert out.empty


# ---- selection ------------------------------------------------------------------------
def cand(raw, status, abstract, source="openalex"):
    return {"raw_ref": raw, "status": status, "abstract": abstract, "source": source}


def test_complete_beats_partial_and_missing_never_contributes():
    chosen = A.select_abstract([
        cand(ref("a/row1"), "partial", "data"),
        cand(ref("b/row1"), "complete", "data science"),
        cand(ref("c/row1"), "missing", None),
    ])
    assert chosen["abstract"] == "data science"
    assert chosen["selected_raw_ref"] == ref("b/row1")
    assert chosen["conflict"] is False


def test_no_usable_text_gives_null_not_fabricated():
    chosen = A.select_abstract([cand(ref("a/row1"), "invalid", None)])
    assert chosen["abstract"] is None and chosen["selected_raw_ref"] is None


def test_conflict_reported_and_priority_decides_equal_rank():
    chosen = A.select_abstract(
        [cand(ref("a/row1"), "complete", "text one", "crossref"),
         cand(ref("b/row1"), "complete", "text two", "openalex")],
        source_priority=["openalex", "crossref"],
    )
    assert chosen["abstract"] == "text two"
    assert chosen["conflict"] is True
    assert chosen["fallback_used"] is False


def test_fallback_by_raw_ref_when_no_priority_is_documented():
    chosen = A.select_abstract([cand(ref("z/row1"), "complete", "b"), cand(ref("a/row1"), "complete", "a")])
    assert chosen["selected_raw_ref"] == ref("a/row1")
    assert chosen["fallback_used"] is True


# ---- mapping and joins ---------------------------------------------------------------
def mapping_frame(rows):
    return pd.DataFrame(rows, columns=["source", "source_id", "work_id", "raw_ref"])


def contributors(*locators):
    return json.dumps([{"file": FILE, "locator": loc} for loc in locators], separators=(",", ":"))


def test_mapping_expands_arrays_and_joins_extracts():
    extracts = extracts_frame([
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row2")},
    ])
    mapping = mapping_frame([{"source": "openalex", "source_id": "W1", "work_id": "WRK1",
                              "raw_ref": contributors("o/row1", "o/row2")}])
    expanded = A.expand_mapping(mapping, extracts)
    assert len(expanded) == 2
    assert set(expanded["work_id"]) == {"WRK1"}


def test_duplicate_logical_mapping_key_rejected_even_with_disjoint_arrays():
    extracts = extracts_frame([
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row2")},
    ])
    mapping = mapping_frame([
        {"source": "openalex", "source_id": "W1", "work_id": "WRK1", "raw_ref": contributors("o/row1")},
        {"source": "openalex", "source_id": "W1", "work_id": "WRK1", "raw_ref": contributors("o/row2")},
    ])
    with pytest.raises(A.AbstractRebuildError, match="duplicate logical mapping key"):
        A.expand_mapping(mapping, extracts)


def test_duplicate_contributor_inside_array_rejected():
    extracts = extracts_frame([
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
    ])
    mapping = mapping_frame([{"source": "openalex", "source_id": "W1", "work_id": "WRK1",
                              "raw_ref": contributors("o/row1", "o/row1")}])
    with pytest.raises(A.AbstractRebuildError, match="duplicate contributor"):
        A.expand_mapping(mapping, extracts)


def test_occurrence_assigned_to_two_works_rejected():
    extracts = extracts_frame([
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
        {"source": "openalex", "source_id": "W2", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
    ]).iloc[:1]
    mapping = mapping_frame([
        {"source": "openalex", "source_id": "W1", "work_id": "WRK1", "raw_ref": contributors("o/row1")},
        {"source": "openalex", "source_id": "W2", "work_id": "WRK2", "raw_ref": contributors("o/row1")},
    ])
    with pytest.raises(A.AbstractRebuildError, match="more than one mapping key"):
        A.expand_mapping(mapping, extracts)


def test_source_or_source_id_contradiction_rejects_join():
    extracts = extracts_frame([
        {"source": "crossref", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
    ])
    mapping = mapping_frame([{"source": "openalex", "source_id": "W1", "work_id": "WRK1",
                              "raw_ref": contributors("o/row1")}])
    with pytest.raises(A.AbstractRebuildError, match="source contradicts"):
        A.expand_mapping(mapping, extracts)
    extracts2 = extracts_frame([
        {"source": "openalex", "source_id": "W9", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
    ])
    with pytest.raises(A.AbstractRebuildError, match="source_id contradicts"):
        A.expand_mapping(mapping, extracts2)


def test_orphan_contributor_fails_unless_explicitly_allowed():
    extracts = extracts_frame([
        {"source": "openalex", "source_id": "W1", "title": "T", "abstract_inverted_index": "{}", "raw_ref": ref("o/row1")},
    ])
    mapping = mapping_frame([{"source": "openalex", "source_id": "W1", "work_id": "WRK1",
                              "raw_ref": contributors("o/row1", "o/missing")}])
    with pytest.raises(A.AbstractRebuildError, match="absent from extracts"):
        A.expand_mapping(mapping, extracts)
    kept = A.expand_mapping(mapping, extracts, allow_missing_occurrences=True)
    assert len(kept) == 1


def test_blank_or_nonstring_mapping_ids_rejected():
    extracts = extracts_frame([])
    with pytest.raises(A.AbstractRebuildError, match="non-blank"):
        A.expand_mapping(mapping_frame([{"source": "openalex", "source_id": " ", "work_id": "W",
                                         "raw_ref": contributors("x")}]), extracts)


def test_build_work_abstracts_counts_contributors_once_and_excludes_rejected_text():
    reconstructed = pd.DataFrame([
        {"source": "openalex", "source_id": "W1", "abstract": "data data science", "status": "complete", "raw_ref": ref("o/row1")},
        {"source": "openalex", "source_id": "W1", "abstract": "rejected text", "status": "complete", "raw_ref": ref("o/row9")},
    ], columns=A.RECONSTRUCTED_COLUMNS)
    expanded = pd.DataFrame([{"raw_ref": ref("o/row1"), "source": "openalex", "source_id": "W1", "work_id": "WRK1"}])
    works = A.build_work_abstracts(expanded, reconstructed)
    assert works.iloc[0]["abstract"] == "data data science"
    assert works.iloc[0]["contributors"] == 1


def test_validate_work_university_rules():
    good = pd.DataFrame({"work_id": ["W1", "W1"], "university_id": ["U1", "U2"]})
    A.validate_work_university(good)
    with pytest.raises(A.AbstractRebuildError, match="duplicate"):
        A.validate_work_university(pd.DataFrame({"work_id": ["W1", "W1"], "university_id": ["U1", "U1"]}))
    with pytest.raises(A.AbstractRebuildError, match="not eligible"):
        A.validate_work_university(good, eligible_works={"W9"})
    with pytest.raises(A.AbstractRebuildError, match="unknown university"):
        A.validate_work_university(good, cleaned_universities={"U1"})


@pytest.mark.parametrize("file", ["/etc/a", "C:/outside", "C:outside", r"\server\share", "//server/share",
                                  "data/../outside", "data/./same", "data//a"])
def test_raw_reference_rejects_noncanonical_paths(file):
    from src.raw_ref import RawRefError, parse_raw_ref

    with pytest.raises(RawRefError):
        parse_raw_ref(json.dumps({"file": file, "locator": "works/row1"}))


@pytest.mark.parametrize("metadata_on", ["extract", "mapping", "both"])
def test_optional_identity_metadata_does_not_break_join(metadata_on):
    raw = json.loads(ref("o/row1"))
    extract_ref = dict(raw, source_id="W1") if metadata_on in {"extract", "both"} else raw
    mapping_ref = dict(raw, source_id="W1") if metadata_on in {"mapping", "both"} else raw
    extract = extracts_frame([{"source": "openalex", "source_id": "W1", "title": "T",
                               "abstract_inverted_index": '{"research":[0]}', "raw_ref": json.dumps(extract_ref)}])
    mapping = mapping_frame([{"source": "openalex", "source_id": "W1", "work_id": "WRK1",
                              "raw_ref": json.dumps([mapping_ref])}])
    expanded = A.expand_mapping(mapping, extract)
    assert expanded.loc[0, "raw_ref"] == ref("o/row1")
    assert A.build_work_abstracts(expanded, A.reconstruct_abstracts(extract)).loc[0, "abstract"] == "research"


def test_metadata_contradictions_and_duplicate_occurrence_identity():
    raw = json.loads(ref("o/row1"))
    record = {"source": "openalex", "source_id": "W1", "title": "T",
              "abstract_inverted_index": "{}", "raw_ref": json.dumps(raw)}
    for wrong in ("W2", [], 3):
        changed = dict(record, raw_ref=json.dumps(dict(raw, source_id=wrong)))
        with pytest.raises(A.AbstractRebuildError, match="source_id"):
            A.reconstruct_abstracts(extracts_frame([changed]))
    with pytest.raises(A.AbstractRebuildError, match="duplicate occurrence"):
        A.reconstruct_abstracts(extracts_frame([
            record, dict(record, raw_ref=json.dumps(dict(raw, source_id="W1"))),
        ]))
    extract = extracts_frame([record])
    row = {"source": "openalex", "source_id": "W1", "work_id": "WRK1"}
    for contributors, message in [
        ([dict(raw, source_id="W2")], "source_id"),
        ([raw, dict(raw, source_id="W1")], "duplicate contributor"),
    ]:
        mapping = mapping_frame([dict(row, raw_ref=json.dumps(contributors))])
        with pytest.raises(A.AbstractRebuildError, match=message):
            A.expand_mapping(mapping, extract)
