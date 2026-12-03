"""Regression checks for the Member 1 Round 21 handoff."""

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def read(path, **kwargs):
    return pd.read_csv(ROOT / path, dtype="string", **kwargs)


def test_round21_scope_counts_and_membership():
    organizations = read("data/interim/ror_egyptian_organizations.csv")
    universities = read("data/interim/ror_universities.csv")
    review = read("reports/ror_university_review_round21.csv")
    previous = read("reports/ror_university_review_round20.csv")

    assert len(organizations) == len(review) == 293
    assert len(universities) == 72
    assert review["review_status"].value_counts().to_dict() == {
        "accepted": 72,
        "excluded": 219,
        "needs_review": 2,
    }
    assert organizations["ror_id"].is_unique
    assert universities["ror_id"].is_unique
    assert review["ror_id"].is_unique
    assert set(organizations["ror_id"]) == set(review["ror_id"])

    accepted = set(
        review.loc[review["review_status"] == "accepted", "ror_id"]
    )
    prior = set(
        previous.loc[previous["review_status"] == "accepted", "ror_id"]
    )
    assert set(universities["ror_id"]) == accepted
    assert len(prior) == 69
    assert prior.issubset(accepted)
    assert accepted - prior == {
        "https://ror.org/037bdd431",
        "https://ror.org/0004vyj87",
        "https://ror.org/03dtnq041",
    }


def test_round21_pending_and_unmatched_separated():
    review = read("reports/ror_university_review_round21.csv")
    decisions = read("reports/ror_scope_decisions_round21.csv")
    unmatched = read(
        "reports/ror_unmatched_universities_round21.csv",
        keep_default_na=False,
    )
    pending = set(
        review.loc[review["review_status"] == "needs_review", "ror_id"]
    )
    assert pending == {
        "https://ror.org/04w5f4y88",
        "https://ror.org/042967d53",
    }
    assert len(decisions) == 5
    assert len(unmatched) == 1
    assert unmatched["ror_id"].eq("").all()


def test_round21_verified_report_matches_data():
    text = (
        ROOT / "reports/data_quality_report_member1_verified_round21.md"
    ).read_text(encoding="utf-8-sig")
    for value in (
        "| Accepted university candidates | 72 |",
        "| Excluded organizations | 219 |",
        "| Pending entity-specific reviews | 2 |",
        "| Shared manifest checks passed | 11 |",
    ):
        assert value in text
