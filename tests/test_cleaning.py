"""Focused offline tests for Member 4 (behaviour, not a target count)."""
import json
from pathlib import Path

import pandas as pd
import pytest

from src.cleaning import (
    EVENT_COLUMNS,
    REJECT_COLUMNS, WORK_COLUMNS, build_cleaned_universities,
    build_work_stats, clean_work_frame, fuzzy_sensitivity, match_universities,
    normalize_doi, normalize_name, parse_citation, parse_json_cell, read_csv_text,
    validate_matching,
)

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "data" / "interim"
REGISTER = ROOT / "reports" / "ror_university_review_round21.csv"


def ref(locator, file="fixture.json"):
    return json.dumps({"file": file, "locator": locator}, sort_keys=True, separators=(",", ":"))


def work(source="openalex", sid="W1", doi=None, title="A title", citations="5", raw=None, **extra):
    row = {
        "source": source, "source_id": sid, "doi": doi, "title": title, "raw_date": "2021-05-01",
        "work_type": "article", "authorships": "[]", "institutions": "[]", "countries": "[]",
        "abstract_inverted_index": None, "citation_count": citations, "topics": "[]",
        "publisher": "P", "raw_ref": raw or ref(f"row{sid}"),
    }
    row.update(extra)
    return row


def frame(*rows):
    return pd.DataFrame(list(rows), columns=WORK_COLUMNS)


# ---------------------------------------------------------------- DOI

@pytest.mark.parametrize("raw,expected", [
    (" https://doi.org/10.1234/ABC ", ("10.1234/abc", "valid_syntax")),
    ("doi:10.1234/abc", ("10.1234/abc", "valid_syntax")),
    ("http://dx.doi.org/10.1234/x.y", ("10.1234/x.y", "valid_syntax")),
    ("10.1234/bad doi", (None, "invalid_syntax")),
    ("10.12/short", (None, "invalid_syntax")),
    ("   ", (None, "missing")),
    (None, (None, "missing")),
])
def test_doi_cases(raw, expected):
    assert normalize_doi(raw) == expected


def test_different_dois_stay_distinct():
    assert normalize_doi("10.1234/a")[0] != normalize_doi("10.1234/b")[0]


# ---------------------------------------------------------------- types and missing

def test_citation_rules():
    assert parse_citation("0") == (0, "valid")  # zero is a real value
    assert parse_citation("") == (None, "missing")
    assert parse_citation("-1") == (None, "invalid")
    assert parse_citation("2.5") == (None, "invalid")
    assert parse_citation("5.0") == (None, "invalid")


def test_json_missing_vs_known_empty():
    assert parse_json_cell("[]") == ("[]", "valid")
    assert parse_json_cell("") == (None, "missing")
    assert parse_json_cell("{bad") == (None, "invalid_json")


def test_canonical_json_is_sorted_and_compact():
    assert parse_json_cell('{ "b": 1, "a": [2] }') == ('{"a":[2],"b":1}', "valid")


def test_missing_source_id_rejected_with_payload_and_no_invented_id():
    res = clean_work_frame(frame(work(sid="")), "openalex")
    assert res.cleaned.empty
    rej = res.rejected.iloc[0]
    assert rej["reject_reason"] == "missing_source_id"
    assert list(res.rejected.columns) == REJECT_COLUMNS
    assert "record_payload" in res.rejected.columns


def test_source_label_mismatch_is_documented_not_overwritten():
    res = clean_work_frame(frame(work(source="crossref")), "openalex")
    assert res.cleaned.empty
    assert res.rejected.iloc[0]["reject_reason"] == "source_label_mismatch"


def test_invalid_raw_ref_rejected():
    res = clean_work_frame(frame(work(raw="not-json")), "openalex")
    assert res.rejected.iloc[0]["reject_reason"].startswith("invalid_raw_ref")


def test_empty_output_keeps_headers():
    res = clean_work_frame(frame(work(sid="")), "openalex")
    assert list(res.cleaned.columns) == WORK_COLUMNS
    assert len(res.cleaned) == 0


# ---------------------------------------------------------------- DOI + dedup

def test_doi_normalized_and_malformed_nulled_with_evidence():
    res = clean_work_frame(frame(work(sid="A", doi="https://doi.org/10.1234/ABC"),
                                 work(sid="B", doi="10.1234/bad doi")), "openalex")
    cleaned = res.cleaned.set_index("source_id")
    assert cleaned.loc["A", "doi"] == "10.1234/abc"
    assert pd.isna(cleaned.loc["B", "doi"])
    events = pd.DataFrame(res.events)
    bad = events[(events.column == "doi") & (events.source_id == "B")].iloc[0]
    assert bad["before_value"] == "10.1234/bad doi"


def test_invalid_doi_reject_mode():
    res = clean_work_frame(frame(work(doi="10.1234/bad doi")), "openalex", invalid_doi_action="reject")
    assert res.cleaned.empty
    assert res.rejected.iloc[0]["reject_reason"] == "invalid_doi_syntax"


def test_null_dois_never_deduplicated_together():
    res = clean_work_frame(frame(work(sid="A", doi=None), work(sid="B", doi=None)), "openalex")
    assert len(res.cleaned) == 2


def test_repeated_source_id_survivor_is_deterministic_and_affiliations_kept():
    rich = work(sid="A", raw=ref("1"), institutions='[{"ror":"x","author_index":0,"institution_index":0}]', authorships='[{"a":1}]')
    poor = work(sid="A", raw=ref("2"), institutions="[]", title=None, publisher=None)
    res1 = clean_work_frame(frame(poor, rich), "openalex")
    res2 = clean_work_frame(frame(rich, poor), "openalex")
    assert res1.cleaned.loc[0, "raw_ref"] == res2.cleaned.loc[0, "raw_ref"]  # input-order independent
    handoff = res1.handoff.iloc[0]
    assert handoff["duplicate_reason"] == "duplicate_source_id"
    assert handoff["survivor_raw_ref"] == res1.cleaned.loc[0, "raw_ref"]
    assert handoff["institutions"] == "[]" or handoff["institutions"] == '[{"ror":"x","author_index":0,"institution_index":0}]'
    assert len(res1.rejected) == 1
    assert res1.rejected.iloc[0]["reject_reason"] == "duplicate_source_id"


def test_duplicate_doi_with_different_titles_is_quarantined():
    res = clean_work_frame(frame(work(sid="A", doi="10.1234/x", title="First"),
                                 work(sid="B", doi="10.1234/x", title="Second")), "openalex")
    assert res.cleaned.empty
    assert set(res.rejected["reject_reason"]) == {"conflicting_duplicate_doi_within_source"}
    assert len(res.conflicts) == 1


def test_duplicate_doi_same_title_merged_once():
    res = clean_work_frame(frame(work(sid="A", doi="10.1234/x", title="Same"),
                                 work(sid="B", doi="10.1234/x", title="Same")), "openalex")
    assert len(res.cleaned) == 1
    assert res.rejected.iloc[0]["reject_reason"] == "duplicate_doi_within_source"


def test_reconciliation_extracted_equals_retained_plus_rejected():
    res = clean_work_frame(frame(work(sid="A"), work(sid="A", raw=ref("dup")), work(sid="", raw=ref("x")),
                                 work(sid="C", doi="10.1234/c")), "openalex")
    stats = res.stats
    ok = stats[stats.metric == "reconciles_extracted_eq_retained_plus_rejected"].value.iloc[0]
    assert ok == 1
    assert len(res.cleaned) + len(res.rejected) == 4


def test_cleaned_output_passes_pk_and_doi_uniqueness():
    res = clean_work_frame(frame(work(sid="A", doi="10.1234/x"), work(sid="B", doi="10.1234/y")), "openalex")
    assert res.cleaned.source_id.is_unique
    assert res.cleaned.doi.dropna().is_unique


def test_stats_have_denominator_and_no_zero_for_unknown():
    before = [{c: None for c in WORK_COLUMNS}]
    stats = build_work_stats("openalex", before, frame(), pd.DataFrame(columns=REJECT_COLUMNS), None)
    assert set(stats.columns) == {"source", "column", "metric", "stage", "value", "denominator"}
    row = stats[(stats.column == "source_id") & (stats.metric == "missing_count") & (stats.stage == "before")].iloc[0]
    assert row["value"] == 1 and row["denominator"] == 1
    after_cite = stats[(stats.column == "citation_count") & (stats.stage == "after") & (stats.metric == "median")]
    assert after_cite.empty  # no valid numbers after: no invented median or zero


# ---------------------------------------------------------------- matching

def _cands(rows):
    base = {"name_ar": None, "aliases": "[]", "acronyms": "[]", "former_names": None,
            "country_code": "EG", "raw_ref": ref("c", "ror.json"), "name_en": None}
    return pd.DataFrame([{**base, **r} for r in rows])


def _reg(rows):
    return pd.DataFrame(rows, columns=["ror_id", "review_status", "review_reason"])


def _wiki(names, group="Public", year="1950"):
    return pd.DataFrame([{"name": n, "founding_year": year, "group": group, "section": "s",
                          "source_url": "u", "raw_ref": ref(f"w{i}", "wiki.html")}
                         for i, n in enumerate(names)])


def test_match_stages_and_no_fake_ids():
    cand = _cands([
        {"ror_id": "https://ror.org/A", "name_en": "Alpha University", "aliases": '[{"value":"Alfa U"}]'},
        {"ror_id": "https://ror.org/B", "name_en": "Beta Institute", "acronyms": '[{"value":"BTI"}]'},
    ])
    reg = _reg([("https://ror.org/A", "accepted", ""), ("https://ror.org/B", "accepted", "")])
    org = cand.iloc[0:0].copy()
    res = match_universities(_wiki(["Alpha University", "alpha  university", "Alfa U", "BTI", "Gamma"]),
                             cand, org, reg)
    m = res.matching.set_index("name")
    assert m.loc["Alpha University", "match_method"] == "exact"
    assert m.loc["alpha  university", "match_method"] == "normalized_exact"
    assert m.loc["Alfa U", "match_method"] == "alias"
    assert m.loc["BTI", "match_method"] == "acronym"
    assert m.loc["Gamma", "status"] == "unmatched" and pd.isna(m.loc["Gamma", "ror_id"])
    validate_matching(res.matching)


def test_fuzzy_is_suggestion_only_and_ror_id_empty():
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Alexandria University"}])
    reg = _reg([("https://ror.org/A", "accepted", "")])
    res = match_universities(_wiki(["Alexandria Universty"]), cand, cand.iloc[0:0], reg)
    row = res.matching.iloc[0]
    assert row["status"] == "ambiguous" and row["match_method"] == "fuzzy"
    assert pd.isna(row["ror_id"])
    assert "https://ror.org/A" in row["review_notes"]


def test_fuzzy_margin_is_between_distinct_universities_not_aliases():
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Nile University",
                    "aliases": '[{"value":"Nile Uni"},{"value":"Nile Univ"}]'}])
    reg = _reg([("https://ror.org/A", "accepted", "")])
    res = match_universities(_wiki(["Nile Unity"]), cand, cand.iloc[0:0], reg)
    # two aliases of the same ROR must not create a runner-up: margin equals the top score
    audit = res.audit.iloc[0]
    assert audit["fuzzy_margin"] == pytest.approx(audit["fuzzy_top_score"])


def test_tie_between_distinct_ror_ids_not_auto_accepted():
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Delta Academy"},
                   {"ror_id": "https://ror.org/B", "name_en": "Delta Academy"}])
    reg = _reg([("https://ror.org/A", "accepted", ""), ("https://ror.org/B", "accepted", "")])
    res = match_universities(_wiki(["Delta Academy"]), cand, cand.iloc[0:0], reg)
    row = res.matching.iloc[0]
    assert row["status"] == "ambiguous" and pd.isna(row["ror_id"])


def test_m1_excluded_is_rejected_and_needs_review_is_ambiguous():
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Alpha University"}])
    org = _cands([{"ror_id": "https://ror.org/X", "name_en": "Scope Academy"},
                  {"ror_id": "https://ror.org/Y", "name_en": "Zed Research City"}])
    reg = _reg([("https://ror.org/A", "accepted", ""), ("https://ror.org/X", "excluded", "not a university"),
                ("https://ror.org/Y", "needs_review", "pending")])
    res = match_universities(_wiki(["Scope Academy", "Zed Research City"]), cand, org, reg)
    statuses = dict(zip(res.matching.name, res.matching.status))
    assert statuses["Scope Academy"] == "rejected"
    assert statuses["Zed Research City"] == "ambiguous"
    assert res.rejected.iloc[0]["reject_reason"] == "excluded_by_m1_scope"


def test_manual_decision_overrides_and_requires_accepted_candidate(tmp_path):
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Alpha University"}])
    reg = _reg([("https://ror.org/A", "accepted", "")])
    wiki = _wiki(["Alfa Universty"])
    ref0 = wiki.raw_ref.iloc[0]
    dec = pd.DataFrame([{"raw_ref": ref0, "ror_id": "https://ror.org/A", "decision": "accepted",
                         "reviewer": "M4", "reviewed_on": "2026-12-04", "reason": "checked"}])
    res = match_universities(wiki, cand, cand.iloc[0:0], reg, dec)
    assert res.matching.iloc[0]["status"] == "accepted"
    assert res.matching.iloc[0]["match_method"] == "manual"
    bad = dec.assign(ror_id="https://ror.org/ZZZ")
    with pytest.raises(ValueError):
        match_universities(wiki, cand, cand.iloc[0:0], reg, bad)


def test_duplicate_occurrence_raw_ref_collapses_when_identical():
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Alpha University"}])
    reg = _reg([("https://ror.org/A", "accepted", "")])
    wiki = pd.concat([_wiki(["Alpha University"]), _wiki(["Alpha University"])], ignore_index=True)
    result = match_universities(wiki, cand, cand.iloc[0:0], reg)
    assert len(result.matching) == 1
    assert result.rejected.empty


def test_consolidation_keeps_ror_without_wiki_and_flags_conflicts():
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Alpha University", "name_ar": None},
                   {"ror_id": "https://ror.org/B", "name_en": "Beta University"}])
    reg = _reg([("https://ror.org/A", "accepted", ""), ("https://ror.org/B", "accepted", "")])
    wiki = pd.DataFrame([
        {"name": "Alpha University", "founding_year": "1950", "group": "Public", "section": "s", "source_url": "u", "raw_ref": ref("1", "w")},
        {"name": "Alpha University", "founding_year": "1960", "group": "Private", "section": "s", "source_url": "u", "raw_ref": ref("2", "w")},
    ])
    res = match_universities(wiki, cand, cand.iloc[0:0], reg)
    cleaned, conflicts = build_cleaned_universities(cand, res.matching, res.wiki_meta)
    assert set(cleaned.ror_id) == {"https://ror.org/A", "https://ror.org/B"}  # ROR without Wiki kept
    a = cleaned.set_index("ror_id").loc["https://ror.org/A"]
    assert pd.isna(a["founding_year"]) and a["university_group"] == "Unknown"
    assert set(conflicts.conflict_type) == {"founding_year", "university_group"}
    assert json.loads(a["raw_ref"])[0]["file"] == "ror.json"
    assert cleaned.university_id.is_unique and (cleaned.university_id == cleaned.ror_id).all()


def test_fuzzy_sensitivity_counts():
    sens = fuzzy_sensitivity([(92.0, 6.0), (85.0, 2.0)], thresholds=[90], margins=[5])
    assert sens.iloc[0]["suggestions_at_threshold"] == 1
    assert sens.iloc[0]["suggestions_with_margin_ok"] == 1


def test_m3_normalizer_is_used():
    from src.text_processing import normalize_name_for_matching
    assert normalize_name("إِبْرَاهِيم ـ جامعة") == normalize_name_for_matching("إِبْرَاهِيم ـ جامعة")
    assert normalize_name("ابراهيم جامعة") == normalize_name("إِبْرَاهِيم ـ جامعة")


# ---------------------------------------------------------------- real data

@pytest.mark.skipif(not (INPUT / "wikipedia_universities.csv").exists(), reason="real inputs not present")
def test_real_helwan_case_is_not_auto_accepted():
    wiki = read_csv_text(INPUT / "wikipedia_universities.csv")
    cand = read_csv_text(INPUT / "ror_universities.csv")
    org = read_csv_text(INPUT / "ror_egyptian_organizations.csv")
    reg = read_csv_text(REGISTER)
    res = match_universities(wiki, cand, org, reg)
    row = res.matching[res.matching.name == "Helwan National University"].iloc[0]
    assert row["status"] == "unmatched" and pd.isna(row["ror_id"])
    cands = res.candidates_report[res.candidates_report.name == "Helwan National University"]
    assert not cands.empty


@pytest.mark.skipif(not (INPUT / "wikipedia_universities.csv").exists(), reason="real inputs not present")
def test_real_counts_match_expected_snapshot():
    wiki = read_csv_text(INPUT / "wikipedia_universities.csv")
    cand = read_csv_text(INPUT / "ror_universities.csv")
    org = read_csv_text(INPUT / "ror_egyptian_organizations.csv")
    reg = read_csv_text(REGISTER)
    res = match_universities(wiki, cand, org, reg)
    counts = res.matching.status.value_counts().to_dict()
    assert counts.get("accepted") == 60 and counts.get("ambiguous") == 8
    assert len(res.matching) == 111


# ---------------------------------------------------------------- compatibility (M2/M5/M6 consumers)

def test_dedup_survivor_pointers_resolve_to_cleaned_or_quarantined_record():
    res = clean_work_frame(frame(work(sid="A", raw=ref("1")), work(sid="A", raw=ref("2")),
                                 work(sid="B", doi="10.1234/q", title="X", raw=ref("3")),
                                 work(sid="C", doi="10.1234/q", title="Y", raw=ref("4"))), "openalex")
    known = set(res.cleaned.raw_ref) | set(res.rejected.raw_ref)
    for ev in res.events:
        if ev["survivor_raw_ref"]:
            assert ev["survivor_raw_ref"] in known


def test_event_frame_schema_and_unique_change_ids():
    import run_member4
    res = clean_work_frame(frame(work(sid="A", doi="https://doi.org/10.1234/A", raw=ref("1")),
                                 work(sid="A", raw=ref("2"))), "openalex")
    ev = run_member4._event_frame(res.events)
    assert list(ev.columns) == EVENT_COLUMNS
    assert ev["change_id"].is_unique
    assert set(ev["step_index"]) <= {1, 2, 3, 4, 5, 6, 7, 8}


def test_handoff_schema_matches_plan_fields():
    res = clean_work_frame(frame(work(sid="A", raw=ref("1")), work(sid="A", raw=ref("2"))), "openalex")
    assert list(res.handoff.columns) == [
        "source", "source_id", "raw_ref", "survivor_source_id", "survivor_raw_ref",
        "institutions", "authorships", "survivor_institutions", "survivor_authorships", "duplicate_reason"]
    assert len(res.handoff) == 1


def test_output_root_guard_refuses_unsafe_targets(tmp_path):
    import run_member4
    root = tmp_path / "project"
    (root / "demo").mkdir(parents=True)
    (root / "config.yaml").write_text((ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(SystemExit):  # synthetic outside demo/
        run_member4._check_output_root(root, root, True, False)
    with pytest.raises(SystemExit):  # real run into a different folder without --staging
        run_member4._check_output_root(root, tmp_path / "elsewhere", False, False)
    with pytest.raises(SystemExit):  # real outputs into demo/
        run_member4._check_output_root(root, root / "demo" / "x", False, True)
    run_member4._check_output_root(root, root, False, False)  # official run is allowed
    run_member4._check_output_root(root, root / "demo" / "out", True, False)  # synthetic under demo is allowed


@pytest.mark.skipif(not (INPUT / "wikipedia_universities.csv").exists(), reason="real inputs not present")
def test_real_accepted_matches_join_to_cleaned_universities():
    wiki = read_csv_text(INPUT / "wikipedia_universities.csv")
    cand = read_csv_text(INPUT / "ror_universities.csv")
    org = read_csv_text(INPUT / "ror_egyptian_organizations.csv")
    reg = read_csv_text(REGISTER)
    res = match_universities(wiki, cand, org, reg)
    cleaned, _ = build_cleaned_universities(cand, res.matching, res.wiki_meta)
    accepted = set(res.matching.loc[res.matching.status.eq("accepted"), "ror_id"])
    assert accepted <= set(cleaned.ror_id)
    assert cleaned.ror_id.is_unique and len(cleaned) == 72


def test_rejected_merge_keeps_other_steps_and_replaces_owned(tmp_path):
    import run_member4
    path = tmp_path / "rejected.csv"
    old = pd.DataFrame([
        {"source": "openalex", "record_id": "A", "raw_ref": ref("1"), "step": "validation",
         "reject_reason": "old", "record_payload": "{}"},
        {"source": "openalex", "record_id": "B", "raw_ref": ref("2"), "step": "m5_invalid_date",
         "reject_reason": "invalid date evidence", "record_payload": "{}"},
    ], columns=REJECT_COLUMNS)
    old.to_csv(path, index=False)
    new = pd.DataFrame([{"source": "openalex", "record_id": "A", "raw_ref": ref("1"), "step": "validation",
                         "reject_reason": "new", "record_payload": "{}"}], columns=REJECT_COLUMNS)
    merged = run_member4._merge_rejects(path, new, {"openalex"})
    assert set(merged["step"]) == {"validation", "m5_invalid_date"}
    assert merged.loc[merged.step.eq("validation"), "reject_reason"].tolist() == ["new"]
    assert merged["step"].eq("m5_invalid_date").sum() == 1  # other steps are never overwritten


def test_config_thresholds_are_read_from_config_yaml():
    import run_member4
    cfg = run_member4._config_matching(ROOT)
    if (ROOT / "config.yaml").exists():
        assert cfg["fuzzy_threshold"] == 90 and cfg["fuzzy_margin"] == 5


def test_stats_primary_key_is_unique_for_real_style_frames():
    res = clean_work_frame(frame(work(sid="A", raw=ref("1")), work(sid="A", raw=ref("2")),
                                 work(sid="B", doi="10.1234/z", raw=ref("3"))), "openalex")
    key = res.stats[["source", "column", "metric", "stage"]]
    assert not key.duplicated().any()


# ---------------------------------------------------------------- V3 corrections (A01-A06)

def _project_with_config(tmp_path, reports="reports"):
    import run_member4
    root = tmp_path / "project"
    (root / "demo").mkdir(parents=True)
    text = (ROOT / "config.yaml").read_text(encoding="utf-8").replace("  reports: reports", f"  reports: {reports}")
    (root / "config.yaml").write_text(text, encoding="utf-8")
    return run_member4, root


def test_a01_configured_reports_inside_demo_is_refused(tmp_path):
    run_member4, root = _project_with_config(tmp_path, reports="demo/custom/reports")
    with pytest.raises(SystemExit):
        run_member4._check_output_root(root, root / "demo" / "custom", True, False)
    with pytest.raises(SystemExit):
        run_member4._check_output_root(root, root / "demo" / "custom", False, True)


def test_a01_config_without_paths_fails_closed(tmp_path):
    import run_member4
    root = tmp_path / "project"
    root.mkdir()
    (root / "config.yaml").write_text("matching: {}\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        run_member4._configured_protected(root)


def test_a02_strict_csv_intake(tmp_path):
    def write(name, text):
        p = tmp_path / name
        p.write_text(text,encoding="utf-8",newline="")
        return p
    with pytest.raises(ValueError):
        read_csv_text(write("blank_lead.csv", "\nA,A\nx,y\n"))
    with pytest.raises(ValueError):
        read_csv_text(write("dup.csv", "A,A\nx,y\n"))
    with pytest.raises(ValueError):
        read_csv_text(write("extra.csv", "source,source_id\nx,y,z\n"))
    with pytest.raises(ValueError):
        read_csv_text(write("short.csv", "a,b,c\n1,2\n"))
    frame = read_csv_text(write("ok.csv", '\ufeffa,b\n"x, y","line1\nline2"\n'))
    assert list(frame.columns) == ["a", "b"] and frame.loc[0, "a"] == "x, y"
    assert frame.loc[0, "b"] == "line1\nline2"
    empty = read_csv_text(write("header_only.csv", "a,b\n"))
    assert list(empty.columns) == ["a", "b"] and len(empty) == 0


@pytest.mark.parametrize("line_ending", ["\n", "\r\n"])
def test_a02_work_schema_requires_exact_fourteen_columns_in_order(tmp_path, line_ending):
    from src.cleaning import WORK_COLUMNS
    path = tmp_path / "works.csv"
    path.write_text(",".join(WORK_COLUMNS) + line_ending, encoding="utf-8", newline="")
    assert list(read_csv_text(path, expected_columns=WORK_COLUMNS).columns) == WORK_COLUMNS

    for columns in (WORK_COLUMNS[:-1], WORK_COLUMNS + ["unexpected"],
                    WORK_COLUMNS[1:] + WORK_COLUMNS[:1]):
        path.write_text(",".join(columns) + line_ending, encoding="utf-8", newline="")
        with pytest.raises(ValueError, match="exactly match"):
            read_csv_text(path, expected_columns=WORK_COLUMNS)

    with pytest.raises(ValueError, match="14-column contract"):
        clean_work_frame(pd.DataFrame(columns=WORK_COLUMNS[1:] + WORK_COLUMNS[:1]), "openalex")


def test_a03_occurrence_copies_must_agree():
    same = clean_work_frame(frame(work(sid="W1", doi="10.1234/x", raw=ref("r1"), title="One"),
                                  work(sid="W1", doi="10.1234/x", raw=ref("r1"), title="One")), "openalex")
    assert len(same.cleaned) == 1
    conflict = clean_work_frame(frame(work(sid="W1", raw=ref("r1"), title="One"),
                                      work(sid="W1", raw=ref("r1"), title="Other")), "openalex")
    assert conflict.cleaned.empty and len(conflict.conflicts) == 1
    assert set(conflict.rejected["reject_reason"]) == {"conflicting_duplicate_occurrence_raw_ref"}


def test_a03_raw_ref_source_id_must_match_row():
    res = clean_work_frame(frame(work(sid="W9", raw='{"file":"f.json","locator":"r9","source_id":"OTHER"}')),
                           "openalex")
    assert res.cleaned.empty
    assert list(res.rejected["reject_reason"]) == ["raw_ref_source_id_mismatch"]


def test_a04_strict_nested_json_and_identifier_types():
    res = clean_work_frame(frame(work(sid="W3", raw=ref("r3"), authorships="17", institutions="{}",
                                      countries="null", topics="NaN", abstract_inverted_index="[]")), "openalex")
    row = res.cleaned.iloc[0]
    assert row["authorships"] is None and row["institutions"] is None and row["topics"] is None
    assert row["abstract_inverted_index"] is None
    assert row["countries"] is None
    kept = clean_work_frame(frame(work(sid="W4", raw=ref("r4"), authorships="[]", institutions='{"a":1,"a":2}')),
                            "openalex")
    assert kept.cleaned.iloc[0]["authorships"] == "[]"
    numeric = clean_work_frame(frame(work(sid=123, raw=ref("r5"))), "openalex")
    assert numeric.cleaned.empty
    assert list(numeric.rejected["reject_reason"]) == [
        "non_text_identifier (source_id and raw_ref must be strings)"]


def test_a05_doi_bridge_keeps_one_work_and_all_affiliations():
    a = work(sid="A", doi=None, raw=ref("/a"), institutions='[{"author_index":0,"institution_index":0,"name":"U1"}]', title="T",
             authorships='[{"n":1}]')
    b = work(sid="A", doi="10.1234/same", raw=ref("/b"), institutions='[{"author_index":0,"institution_index":0,"name":"U2"}]', title="T")
    c = work(sid="B", doi="10.1234/same", raw=ref("/c"), institutions='[{"author_index":0,"institution_index":0,"name":"U3"}]', title="T")
    results = []
    for rows in ((a, b, c), (c, b, a)):
        res = clean_work_frame(frame(*rows), "openalex")
        assert res.conflicts.empty
        assert len(res.cleaned) == 1 and res.cleaned.iloc[0]["doi"] == "10.1234/same"
        assert len(res.rejected) == 2
        seen = set(res.handoff["survivor_institutions"]) | set(res.handoff["institutions"])
        assert {'[{"author_index":0,"institution_index":0,"name":"U1"}]', '[{"author_index":0,"institution_index":0,"name":"U2"}]', '[{"author_index":0,"institution_index":0,"name":"U3"}]'} <= seen | set(res.cleaned["institutions"])
        results.append(tuple(sorted(res.cleaned["source_id"])))
    assert results[0] == results[1]


def test_a05_invalid_or_missing_affiliation_arrays_are_not_handed_off():
    # An explicit empty array is valid, but a missing or malformed array blocks M2 handoff.
    valid = work(sid="A", raw=ref("/valid"), doi="10.1234/same",
                 institutions="[]", authorships="[]", title="T")
    invalid_dup = work(sid="B", raw=ref("/invalid"), doi="10.1234/same",
                       institutions="not-json", authorships="[]", title="T")
    res = clean_work_frame(frame(valid, invalid_dup), "openalex")
    assert res.cleaned.empty and len(res.rejected) == 2
    assert all(not event["survivor_raw_ref"] for event in res.events)
    assert res.handoff.empty
    assert "incomplete_affiliation_handoff_payload" in set(res.conflicts["conflict_type"])
    rejected = res.rejected.loc[res.rejected.record_id == "B"].iloc[0]
    payload = json.loads(rejected["record_payload"])
    assert payload["institutions"] == "not-json"
    assert "/invalid" in rejected["raw_ref"]

    missing_dup = work(sid="C", raw=ref("/missing"), doi="10.1234/other",
                       institutions=None, authorships="[]", title="U")
    valid_survivor = work(sid="C", raw=ref("/survivor"), doi=None,
                          institutions="[]", authorships="[]", title="U")
    missing = clean_work_frame(frame(valid_survivor, missing_dup), "openalex")
    assert missing.handoff.empty
    assert "incomplete_affiliation_handoff_payload" in set(missing.conflicts["conflict_type"])


def test_a05_conflicting_doi_is_quarantined():
    res = clean_work_frame(frame(work(sid="A", doi="10.1234/one", raw=ref("/a")),
                                 work(sid="A", doi="10.1234/two", raw=ref("/b"))), "openalex")
    assert res.cleaned.empty and len(res.conflicts) == 1


def test_a06_impossible_or_incomplete_decisions_are_refused():
    from src.cleaning import _load_decisions
    wiki_ref = json.dumps({"file": "w.html", "locator": "t1/r1"}, sort_keys=True, separators=(",", ":"))
    def dec(**over):
        row = {"raw_ref": wiki_ref, "ror_id": "", "decision": "rejected", "reviewer": "R",
               "reviewed_on": "2026-02-28", "reason": "not in scope"}
        row.update(over)
        return pd.DataFrame([row], dtype=object)
    wiki_refs = {"w.html|t1/r1"}  # placeholder; replaced below with the real identity
    from src.cleaning import occurrence_identity
    wiki_refs = {occurrence_identity(wiki_ref)}
    assert _load_decisions(dec(), wiki_refs, {})
    assert _load_decisions(dec(ror_id=float("nan")), wiki_refs, {})
    for bad in ({"reviewed_on": "2026-02-31"}, {"reviewer": "   "}, {"reason": ""}):
        with pytest.raises(ValueError):
            _load_decisions(dec(**bad), wiki_refs, {})


def test_a01_symlink_and_final_escapes_are_refused(tmp_path):
    import os
    run_member4, root = _project_with_config(tmp_path)
    (root / "data" / "final").mkdir(parents=True)
    with pytest.raises(SystemExit):
        run_member4._check_output_root(root, root / "demo" / ".." / "data" / "final", True, False)
    with pytest.raises(SystemExit):
        run_member4._check_output_root(root, root / "data" / "final", False, True)
    try:
        os.symlink(root / "data" / "final", root / "demo" / "link", target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation not permitted on this platform")
    with pytest.raises(SystemExit):
        run_member4._check_output_root(root, root / "demo" / "link", True, False)


def test_a02_malformed_input_refused_before_any_output(tmp_path):
    root = tmp_path / "project"
    (root / "demo").mkdir(parents=True)
    (root / "config.yaml").write_text((ROOT / "config.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    bad = tmp_path / "bad.csv"
    bad.write_text("source,source_id\nx,y,z\n", encoding="utf-8")
    with pytest.raises(ValueError):
        read_csv_text(bad)
    assert not any((root / d).exists() for d in ("data", "reports", "logs"))


def test_a03_shuffled_copies_and_metadata_variants_are_order_invariant():
    raw_plain = ref("r1")
    raw_meta = json.dumps({"file": "fixture.json", "locator": "r1", "source_id": "W1"},
                          sort_keys=True, separators=(",", ":"))
    a = work(sid="W1", doi="10.1234/x", raw=raw_plain, title="One")
    b = work(sid="W1", doi="10.1234/x", raw=raw_meta, title="One")
    one = clean_work_frame(frame(a, b), "openalex")
    two = clean_work_frame(frame(b, a), "openalex")
    assert len(one.cleaned) == len(two.cleaned) == 1
    for result in (one, two):
        assert result.rejected.empty and result.handoff.empty
        assert not any(event["survivor_raw_ref"] for event in result.events)
        assert result.stats.loc[result.stats.metric == "extra_copy_rows", "value"].item() == 1
    assert one.cleaned.iloc[0]["source_id"] == two.cleaned.iloc[0]["source_id"]


def test_a03_identical_wikipedia_occurrences_collapse_and_conflicts_quarantine():
    cand = _cands([{"ror_id": "https://ror.org/A", "name_en": "Alpha University"}])
    reg = _reg([("https://ror.org/A", "accepted", "")])
    wiki = _wiki(["Alpha University"])
    doubled = pd.concat([wiki, wiki], ignore_index=True)
    same = match_universities(doubled, cand, cand.iloc[0:0], reg)
    assert len(same.matching) == 1
    assert any("identical Wikipedia occurrence copy collapsed" in e["reason"] for e in same.events)
    assert same.rejected.empty

    conflicting = wiki.copy()
    conflicting.loc[0, "name"] = "Different University"
    both = pd.concat([wiki, conflicting], ignore_index=True)
    with pytest.raises(ValueError, match="incompatible Wikipedia copies"):
        match_universities(both, cand, cand.iloc[0:0], reg)


def test_a04_leading_zero_identifiers_kept_as_text():
    res = clean_work_frame(frame(work(sid="007", doi="10.1234/zero", raw=ref("r7"))), "openalex")
    assert res.cleaned.iloc[0]["source_id"] == "007"


def test_a05_chain_links_all_members_with_resolvable_pointers():
    a = work(sid="A", doi=None, raw=ref("/a"), title="T")
    b = work(sid="A", doi="10.1234/bridge", raw=ref("/b"), title="T")
    c = work(sid="C", doi="10.1234/bridge", raw=ref("/c"), title="T")
    d = work(sid="C", doi="10.1234/other", raw=ref("/d"), title="T")
    res = clean_work_frame(frame(a, b, c), "openalex")
    assert len(res.cleaned) == 1
    survivors = set(res.cleaned["raw_ref"])
    assert set(res.handoff["survivor_raw_ref"]) <= survivors
    assert len(res.handoff) == 2
    two = clean_work_frame(frame(a, b, c, d), "openalex")
    assert two.cleaned.empty and len(two.conflicts) == 1


def test_a05_distinct_null_dois_do_not_link():
    a = work(sid="X", doi=None, raw=ref("/x1"), title="T1")
    b = work(sid="Y", doi=None, raw=ref("/x2"), title="T2")
    res = clean_work_frame(frame(a, b), "openalex")
    assert len(res.cleaned) == 2 and res.handoff.empty


def test_a06_rejected_decision_with_ror_and_replay_are_stable():
    from src.cleaning import _load_decisions, occurrence_identity
    wiki_ref = json.dumps({"file": "w.html", "locator": "t1/r1"}, sort_keys=True, separators=(",", ":"))
    wiki_refs = {occurrence_identity(wiki_ref)}
    bad = pd.DataFrame([{"raw_ref": wiki_ref, "ror_id": "https://ror.org/x", "decision": "rejected",
                         "reviewer": "R", "reviewed_on": "2026-02-28", "reason": "x"}], dtype=object)
    with pytest.raises(ValueError):
        _load_decisions(bad, wiki_refs, {})
    good = bad.assign(ror_id="")
    assert _load_decisions(good, wiki_refs, {}) == _load_decisions(good, wiki_refs, {})

@pytest.mark.parametrize("field", ["institutions", "authorships"])
@pytest.mark.parametrize("invalid", [None, "null", "{}", "{broken"])
def test_invalid_member_blocks_whole_bridge_only(field, invalid):
    first = work(sid="A", raw=ref("1"))
    bridge = work(sid="A", doi="10.1234/shared", raw=ref("2"))
    last = work(sid="B", doi="10.1234/shared", raw=ref("3"))
    bridge[field] = invalid
    result = clean_work_frame(frame(first, bridge, last, work(sid="independent")), "openalex")
    assert result.cleaned.source_id.tolist() == ["independent"]
    assert len(result.rejected) == 3 and result.handoff.empty
    assert not any(event["survivor_raw_ref"] for event in result.events)
    originals = json.loads(result.conflicts.iloc[0]["values"])["originals"]
    assert len(originals) == 3 and any(row[field] == invalid for row in originals)


def test_conflicting_copy_serializes_one_terminal_and_all_originals():
    rows = [work(sid=sid, raw=ref("one")) for sid in ("X", "Y")]
    result = clean_work_frame(frame(*rows), "openalex")
    assert result.cleaned.empty and result.handoff.empty and len(result.rejected) == 1
    assert json.loads(result.conflicts.iloc[0]["values"]) == rows
