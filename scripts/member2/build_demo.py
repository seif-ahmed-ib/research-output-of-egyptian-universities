"""Build the deterministic, fully synthetic Member 2 integration demo."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src.collect import extract_snapshot_file, write_extract_csv
from src.integration import integrate_works, resolve_institutions, write_integration_outputs


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEMO_ROOT = PROJECT_ROOT / "demo" / "member2"


def _write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
        encoding="utf-8",
    )


def build_demo(root: Path = DEMO_ROOT) -> dict[str, int]:
    oa_records = [
        {
            "id": "OA-1",
            "doi": "https://doi.org/10.5555/shared",
            "display_name": "Shared synthetic work",
            "publication_date": "2024-01-15",
            "publication_year": 2024,
            "type": "article",
            "authorships": [{"author": {"id": "A1"}, "institutions": [{
                "id": "I-EG", "ror": "https://ror.org/01demo0001",
                "display_name": "Synthetic Egyptian University", "country_code": "EG"
            }]}],
            "countries_distinct": ["EG"],
            "abstract_inverted_index": {"synthetic": [0], "research": [1]},
            "cited_by_count": 4,
            "topics": [{"id": "T-DEMO", "display_name": "Synthetic topic"}],
            "primary_location": {"source": {"host_organization_name": "Synthetic Publisher"}},
        },
        {
            "id": "OA-2",
            "doi": None,
            "display_name": "OpenAlex-only synthetic work",
            "publication_date": "2024",
            "publication_year": 2024,
            "type": "review",
            "authorships": [{"author": {"id": "A2"}, "institutions": [{
                "id": "I-UNKNOWN", "ror": None, "display_name": "Unresolved Centre",
                "country_code": None
            }]}],
            "countries_distinct": [],
            "abstract_inverted_index": None,
            "cited_by_count": 0,
            "topics": [],
            "primary_location": None,
        },
        {
            "id": "OA-3",
            "doi": "10.5555/openalex-only",
            "display_name": "Second OpenAlex-only synthetic work",
            "publication_date": "2025-02",
            "publication_year": 2025,
            "type": "article",
            "authorships": [],
            "countries_distinct": [],
            "abstract_inverted_index": None,
            "cited_by_count": 1,
            "topics": [],
            "primary_location": None,
        },
    ]
    cr_records = [
        {
            "DOI": "10.5555/shared",
            "title": ["Shared synthetic work from Crossref"],
            "published": {"date-parts": [[2024, 1]]},
            "type": "journal-article",
            "author": [{"given": "A", "family": "One", "affiliation": [{
                "name": "Synthetic Egyptian University", "ROR": "https://ror.org/01demo0001"
            }]}],
            "is-referenced-by-count": 9,
            "subject": ["Synthetic subject"],
            "publisher": "Crossref Synthetic Publisher",
        },
        {
            "URL": "https://api.crossref.org/works/demo-no-doi",
            "title": ["Crossref-only work without DOI"],
            "issued": {"date-parts": [[2024]]},
            "type": "proceedings-article",
            "author": [],
            "is-referenced-by-count": 0,
            "subject": [],
            "publisher": "Synthetic Publisher",
        },
        {
            "DOI": "10.5555/crossref-only",
            "title": ["Second Crossref-only synthetic work"],
            "published": {"date-parts": [[2025]]},
            "type": "dataset",
            "author": [],
            "is-referenced-by-count": 2,
            "subject": [],
            "publisher": "Synthetic Publisher",
        },
    ]

    oa_raw = root / "data" / "raw" / "openalex" / "synthetic_page.json"
    cr_raw = root / "data" / "raw" / "crossref" / "synthetic_page.json"
    _write_json(oa_raw, {"meta": {"count": 3, "next_cursor": None}, "results": oa_records})
    _write_json(cr_raw, {"message": {"total-results": 3, "next-cursor": None, "items": cr_records}})

    oa = extract_snapshot_file(oa_raw, source="openalex", project_root=root)
    cr = extract_snapshot_file(cr_raw, source="crossref", project_root=root)
    # Explicitly simulate M4's normalized DOI handoff; no production claim.
    oa["doi"] = pd.array(["10.5555/shared", pd.NA, "10.5555/openalex-only"], dtype="string")
    cr["doi"] = pd.array(["10.5555/shared", pd.NA, "10.5555/crossref-only"], dtype="string")

    fixtures = root / "fixtures"
    fixtures.mkdir(parents=True, exist_ok=True)
    write_extract_csv(oa, fixtures / "cleaned_openalex_works.csv", overwrite=True)
    write_extract_csv(cr, fixtures / "cleaned_crossref_works.csv", overwrite=True)
    universities = pd.DataFrame({
        "university_id": ["U-DEMO-1"],
        "ror_id": ["https://ror.org/01demo0001"],
        "name_en": ["Synthetic Egyptian University"],
    })
    universities.to_csv(fixtures / "cleaned_universities.csv", index=False, encoding="utf-8", lineterminator="\n")

    result = integrate_works(oa, cr)
    result = resolve_institutions(result, universities)
    write_integration_outputs(
        result,
        root / "output",
        dataset_mode="synthetic",
        limitations=["Generated synthetic fixture; no research finding or API evidence."],
    )
    summary = {
        "synthetic": True,
        "openalex_cleaned_rows": len(oa),
        "crossref_cleaned_rows": len(cr),
        "integrated_works": len(result.works),
        "mapping_rows": len(result.mapping),
        "unmatched_affiliations": len(result.unmatched),
    }
    (root / "output" / "run_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return summary


if __name__ == "__main__":
    print(json.dumps(build_demo(), indent=2, sort_keys=True))
