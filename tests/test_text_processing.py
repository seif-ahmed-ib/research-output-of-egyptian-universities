"""Text normalization, stopwords, topics and top terms tests (synthetic data only)."""
from __future__ import annotations

import pandas as pd
import pytest

from src import text_processing as T


# ---- normalization --------------------------------------------------------------
def test_normalize_text_casefold_whitespace_and_nfkc():
    assert T.normalize_text("  Clinical   TRIAL  ") == "clinical trial"
    assert T.normalize_text("ＡＢ") == "ab"          # fullwidth -> NFKC


@pytest.mark.parametrize("missing", [None, float("nan"), pd.NA, "", "   "])
def test_missing_values_return_none_not_nan_string(missing):
    assert T.normalize_text(missing) is None
    assert T.normalize_name_for_matching(missing) is None
    assert T.tokenize(missing) == []


def test_non_text_values_are_diagnosed_not_stringified():
    with pytest.raises(TypeError):
        T.normalize_text(12345)
    with pytest.raises(TypeError):
        T.normalize_name_for_matching(["x"])


def test_arabic_name_matching_key_removes_tashkeel_tatweel_and_unifies_alef_yaa():
    original = "جَامِعَةُ الأزهر"
    key = T.normalize_name_for_matching(original)
    assert "َ" not in key and "ـ" not in key
    assert key == T.normalize_name_for_matching("جامعة الازهر")
    assert "ى" not in T.normalize_name_for_matching("مصطفى")   # alef maksura -> yaa
    assert original == "جَامِعَةُ الأزهر"                       # input never mutated


def test_name_matching_punctuation_and_spacing():
    assert T.normalize_name_for_matching("Helwan-University, (Egypt)") == "helwan university egypt"


def test_taa_marbuta_is_not_changed_for_matching():
    assert "ة" in T.normalize_name_for_matching("جامعة")


def test_tokenize_english_arabic_mixed_and_digits_and_stopwords():
    assert T.tokenize("Machine-Learning, of the DATA 2024") == ["machine", "learning", "of", "the", "data"]
    assert T.tokenize("تحليل البيانات في مصر", stopwords=T.DEFAULT_STOPWORDS) == ["تحليل", "البيانات", "مصر"]
    assert T.tokenize("the data of the study", stopwords=T.DEFAULT_STOPWORDS) == ["data", "study"]
    assert T.tokenize("data data data") == ["data", "data", "data"]     # repeated tokens kept


def test_tokenize_removes_arabic_harakat_for_tokens_only():
    assert T.tokenize("مُحَمَّد") == T.tokenize("محمد")


# ---- boundary-safe phrase matching -----------------------------------------------
def test_art_does_not_match_inside_heart():
    rules = {"Demo": ("art",)}
    compiled = T.compile_keyword_rules(rules)
    assert T.classify_text("heart disease", None, compiled)["labels"] == [T.UNKNOWN]
    assert T.classify_text("modern art", None, compiled)["labels"] == ["Demo"]


def test_phrase_cannot_span_title_and_abstract_boundary():
    result = T.classify_text("A study of machine", "learning outcomes in schools")
    assert "Computer" not in result["labels"]


def test_positive_phrase_contained_in_one_field_matches():
    assert T.classify_text("Machine learning for ranking", None)["labels"] == ["Computer"]


def test_multiword_phrase_needs_contiguous_tokens():
    assert T.classify_text("learning across many outcomes", None)["labels"] == [T.UNKNOWN]
    assert T.classify_text("learning outcomes", None)["labels"] == ["Education"]


# ---- topics ------------------------------------------------------------------------------
def test_multi_label_example_from_spec():
    result = T.classify_text("clinical trial using machine learning", None)
    assert result["labels"] == ["Computer", "Medicine"]


def test_title_only_missing_abstract_and_partial_text():
    assert T.classify_text("Crop yield study", None)["coverage"] == "title_only"
    assert T.classify_text(None, "soil fertility trial")["coverage"] == "abstract_only"


def test_missing_text_is_unknown_with_coverage_flag():
    assert T.classify_text(None, None) == {"labels": [T.UNKNOWN], "coverage": "no_text"}


def test_repeated_keyword_hits_do_not_repeat_rows_and_arabic_mixed_text_is_safe():
    occurrences = pd.DataFrame([
        {"source": "openalex", "source_id": "W1", "title": "patient patient patient diabetes",
         "abstract": None, "raw_ref": '{"file":"f","locator":"a"}'},
        {"source": "openalex", "source_id": "W2", "title": "دراسة patient", "abstract": None,
         "raw_ref": '{"file":"f","locator":"b"}'},
    ])
    topics, summary = T.classify_occurrences(occurrences)
    assert topics[topics["raw_ref"].str.contains('"a"')].shape[0] == 1
    assert set(topics["topic"]) == {"Medicine"}
    assert summary["coverage"]["title_only"] == 2


def test_no_match_with_text_is_counted_separately_from_no_text():
    occurrences = pd.DataFrame([
        {"source": "s", "source_id": "1", "title": "zebra", "abstract": None, "raw_ref": "r1"},
        {"source": "s", "source_id": "2", "title": None, "abstract": None, "raw_ref": "r2"},
    ])
    _, summary = T.classify_occurrences(occurrences)
    assert summary["no_match_with_text"] == 1
    assert summary["coverage"]["no_text"] == 1


def test_unify_policy_proposal_drops_unknown_when_known_exists():
    assert T.unify_occurrence_labels(["Unknown", "Medicine"]) == ["Medicine"]
    assert T.unify_occurrence_labels(["Unknown"]) == ["Unknown"]
    assert T.unify_occurrence_labels([]) == []


def test_invalid_rule_definitions_rejected():
    with pytest.raises(ValueError):
        T.compile_keyword_rules({"Unknown": ("x",)})
    with pytest.raises(ValueError):
        T.compile_keyword_rules({"Demo": ("!!!",)})


# ---- top terms ------------------------------------------------------------------------
def _spec_example():
    links = pd.DataFrame({"work_id": ["W1", "W1", "W2"], "university_id": ["U1", "U2", "U1"]})
    abstracts = pd.DataFrame({"work_id": ["W1", "W2"], "abstract": ["data data science", "data climate"]})
    return links, abstracts


def test_top_terms_match_spec_example_and_do_not_double_count():
    links, abstracts = _spec_example()
    result, coverage = T.count_top_terms(links, abstracts, top_n=3, stopwords=())
    u1 = result[result["university_id"] == "U1"].set_index("term")["frequency"].to_dict()
    u2 = result[result["university_id"] == "U2"].set_index("term")["frequency"].to_dict()
    assert u1 == {"data": 3, "climate": 1, "science": 1}
    assert u2 == {"data": 2, "science": 1}
    assert coverage["pairs_total"] == 3


def test_top_terms_deterministic_order_and_top_n_boundary():
    links, abstracts = _spec_example()
    result, _ = T.count_top_terms(links, abstracts, top_n=1, stopwords=())
    assert list(result["term"]) == ["data", "data"]           # one term per university, U1 then U2
    assert list(result["university_id"]) == ["U1", "U2"]
    assert result["frequency"].dtype.kind == "i"


def test_top_terms_repeated_authors_do_not_inflate_counts():
    links = pd.DataFrame({"work_id": ["W1"], "university_id": ["U1"]})
    abstracts = pd.DataFrame({"work_id": ["W1"], "abstract": ["data science"]})
    result, _ = T.count_top_terms(links, abstracts, top_n=5, stopwords=())
    assert result.set_index("term")["frequency"].to_dict() == {"data": 1, "science": 1}


def test_missing_abstracts_are_reported_not_fabricated():
    links = pd.DataFrame({"work_id": ["W1", "W2"], "university_id": ["U1", "U1"]})
    abstracts = pd.DataFrame({"work_id": ["W1", "W2"], "abstract": [None, "data"]})
    result, coverage = T.count_top_terms(links, abstracts, top_n=5, stopwords=())
    assert coverage["pairs_without_usable_text"] == 1
    assert set(result["term"]) == {"data"}


def test_empty_result_has_headers():
    links = pd.DataFrame({"work_id": ["W1"], "university_id": ["U1"]})
    abstracts = pd.DataFrame({"work_id": ["W1"], "abstract": [None]})
    result, coverage = T.count_top_terms(links, abstracts)
    assert list(result.columns) == ["university_id", "term", "frequency"]
    assert result.empty
    assert coverage["universities_with_terms"] == 0


@pytest.mark.parametrize("bad", [0, -1, True, 2.5, "3"])
def test_top_n_must_be_positive_integer(bad):
    links, abstracts = _spec_example()
    with pytest.raises(ValueError, match="top_n"):
        T.count_top_terms(links, abstracts, top_n=bad)


def test_duplicate_link_pairs_and_blank_ids_rejected():
    abstracts = pd.DataFrame({"work_id": ["W1"], "abstract": ["data"]})
    with pytest.raises(ValueError, match="duplicate"):
        T.count_top_terms(pd.DataFrame({"work_id": ["W1", "W1"], "university_id": ["U1", "U1"]}), abstracts)
    with pytest.raises(ValueError, match="non-blank"):
        T.count_top_terms(pd.DataFrame({"work_id": [" "], "university_id": ["U1"]}), abstracts)


def test_unlinked_work_reported_in_coverage():
    links = pd.DataFrame({"work_id": ["W1"], "university_id": ["U1"]})
    abstracts = pd.DataFrame({"work_id": ["W1", "W9"], "abstract": ["data", "science"]})
    _, coverage = T.count_top_terms(links, abstracts, stopwords=())
    assert coverage["works_unlinked"] == 1
