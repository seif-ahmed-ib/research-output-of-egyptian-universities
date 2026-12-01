"""Text normalization, stopwords, rule-based topics and top terms (Member 3).

Every helper here is for matching or counting only. Original source text is
never modified. Stopword lists are local and versioned; nothing is downloaded.
No ML/DL and no external classifier are used.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from typing import Iterable, Mapping, Optional, Sequence

import pandas as pd

STOPWORDS_VERSION = "2026.1-local"
EN_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "for", "from", "has",
    "have", "in", "into", "is", "it", "its", "of", "on", "or", "our", "over", "such",
    "than", "that", "the", "their", "these", "this", "those", "to", "using", "was",
    "were", "which", "with", "we", "based", "also", "not",
})
AR_STOPWORDS = frozenset({
    "في", "من", "على", "الى", "إلى", "عن", "أن", "ان", "التي", "الذي", "هذا",
    "هذه", "و", "مع", "كما", "تم", "قد", "لا", "ما",
})
DEFAULT_STOPWORDS = EN_STOPWORDS | AR_STOPWORDS
UNKNOWN = "Unknown"

# Proposed local defaults for testing only; NOT an approved research taxonomy.
KEYWORD_RULES: dict[str, tuple[str, ...]] = {
    "Medicine": ("clinical trial", "patient", "diabetes"),
    "Engineering": ("structural engineering", "mechanical engineering"),
    "Computer": ("machine learning", "computer science", "algorithm"),
    "Agriculture": ("crop", "irrigation", "soil fertility"),
    "Chemistry": ("chemical synthesis", "catalysis"),
    "Physics": ("quantum", "particle physics"),
    "Education": ("curriculum", "teaching", "learning outcomes"),
    "Environment": ("climate change", "pollution", "biodiversity"),
    "Economics": ("inflation", "economic growth", "monetary policy"),
}

ARABIC_TASHKEEL_AND_TATWEEL = re.compile(r"[ـً-ْٰ]")
ARABIC_ALEF_VARIANTS = re.compile(r"[آأإٱ]")
_WS = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^\w\s]")
_TOKEN = re.compile(r"\w+")


def is_missing(value) -> bool:
    """True for None, NaN, pd.NA/NaT and blank strings. Never raises on lists."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    try:
        result = pd.isna(value)
    except (TypeError, ValueError):
        return False
    return isinstance(result, bool) and result


def normalize_text(value) -> Optional[str]:
    """Matching-only text normalization: NFKC, casefold, collapsed whitespace.

    Missing values return None. Non-text values raise TypeError instead of
    being silently stringified.
    """
    if is_missing(value):
        return None
    if not isinstance(value, str):
        raise TypeError(f"expected text, got {type(value).__name__}")
    text = unicodedata.normalize("NFKC", value)
    text = _WS.sub(" ", text).strip().casefold()
    return text or None


def normalize_name_for_matching(value) -> Optional[str]:
    """Matching key for university names (used by M4 fuzzy matching).

    Unicode NFKC; removes Arabic tashkeel and tatweel; unifies alef variants to
    bare alef and alef maksura to yaa; punctuation becomes spaces; casefold.
    Taa marbuta is deliberately NOT changed. The original name is never replaced.
    """
    if is_missing(value):
        return None
    if not isinstance(value, str):
        raise TypeError(f"expected text, got {type(value).__name__}")
    text = unicodedata.normalize("NFKC", value)
    text = ARABIC_TASHKEEL_AND_TATWEEL.sub("", text)
    text = ARABIC_ALEF_VARIANTS.sub("ا", text)
    text = text.replace("ى", "ي")
    text = _NON_WORD.sub(" ", text)
    text = _WS.sub(" ", text).strip().casefold()
    return text or None


def _strip_combining(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")


def tokenize(value, stopwords: Optional[Iterable[str]] = None) -> list[str]:
    """Word tokens for frequency or phrase matching.

    Rules: normalize_text; Arabic tashkeel/tatweel and combining marks removed
    (tokens only); hyphens and punctuation split words; digit-only tokens are
    dropped; alef/yaa are NOT unified here. Stopwords are removed only if given.
    """
    text = normalize_text(value)
    if text is None:
        return []
    text = _strip_combining(ARABIC_TASHKEEL_AND_TATWEEL.sub("", text))
    tokens = [tok for tok in _TOKEN.findall(text) if not tok.isdigit()]
    if stopwords:
        stop = frozenset(stopwords)
        tokens = [tok for tok in tokens if tok not in stop]
    return tokens


def _contains_phrase(tokens: Sequence[str], phrase: tuple[str, ...]) -> bool:
    size = len(phrase)
    if size == 0 or len(tokens) < size:
        return False
    return any(tuple(tokens[i:i + size]) == phrase for i in range(len(tokens) - size + 1))


def compile_keyword_rules(rules: Mapping[str, Sequence[str]] = KEYWORD_RULES) -> dict[str, list[tuple[str, ...]]]:
    """Tokenize each keyword phrase once. Stopwords are NOT removed for matching."""
    compiled: dict[str, list[tuple[str, ...]]] = {}
    for label, phrases in rules.items():
        if not label or label == UNKNOWN:
            raise ValueError(f"invalid topic label {label!r}")
        toks = []
        for phrase in phrases:
            tokens = tuple(tokenize(phrase))
            if not tokens:
                raise ValueError(f"empty keyword phrase for {label!r}")
            toks.append(tokens)
        compiled[label] = toks
    return compiled


def classify_text(title, abstract, compiled: Optional[dict] = None) -> dict:
    """Return {'labels': [...], 'coverage': ...} for one occurrence.

    Each field is tokenized and matched separately, so a phrase can never span
    the title/abstract boundary (title ending in 'machine' + abstract starting
    with 'learning' does not match 'machine learning').
    """
    compiled = compiled if compiled is not None else compile_keyword_rules()
    title_tokens = tokenize(title)
    abstract_tokens = tokenize(abstract)
    if not title_tokens and not abstract_tokens:
        return {"labels": [UNKNOWN], "coverage": "no_text"}
    matched = set()
    for label, phrases in compiled.items():
        if any(_contains_phrase(title_tokens, p) or _contains_phrase(abstract_tokens, p)
               for p in phrases):
            matched.add(label)
    if title_tokens and abstract_tokens:
        coverage = "title_and_abstract"
    elif title_tokens:
        coverage = "title_only"
    else:
        coverage = "abstract_only"
    return {"labels": sorted(matched) or [UNKNOWN], "coverage": coverage}


def classify_occurrences(occurrences: pd.DataFrame, compiled: Optional[dict] = None) -> tuple[pd.DataFrame, dict]:
    """Topics per occurrence: columns source, source_id, title, raw_ref, abstract(optional).

    Returns (research_topics, summary). The summary keeps missing-text coverage
    separate from no-match observations. Source-native topics are never touched.
    """
    required = {"source", "source_id", "title", "raw_ref"}
    missing = required - set(occurrences.columns)
    if missing:
        raise ValueError(f"occurrences missing columns: {sorted(missing)}")
    if "abstract" not in occurrences.columns:
        occurrences = occurrences.assign(abstract=None)
    compiled = compiled if compiled is not None else compile_keyword_rules()

    rows, coverage, labels_count = [], Counter(), Counter()
    no_match = 0
    for record in occurrences.itertuples(index=False):
        result = classify_text(record.title, record.abstract, compiled)
        coverage[result["coverage"]] += 1
        if result["labels"] == [UNKNOWN] and result["coverage"] != "no_text":
            no_match += 1
        for label in result["labels"]:
            labels_count[label] += 1
            rows.append({"source": record.source, "source_id": record.source_id,
                         "topic": label, "raw_ref": record.raw_ref})
    topics = pd.DataFrame(rows, columns=["source", "source_id", "topic", "raw_ref"])
    summary = {
        "occurrences": len(occurrences),
        "coverage": dict(coverage),
        "no_match_with_text": no_match,
        "label_counts": dict(labels_count),
        "unknown_rate": (labels_count[UNKNOWN] / len(occurrences)) if len(occurrences) else 0.0,
    }
    return topics, summary


def unify_occurrence_labels(labels: Iterable[str]) -> list[str]:
    """PROPOSAL for M5/M6 approval: union of labels, dropping Unknown if any known label exists."""
    present = set(labels)
    known = present - {UNKNOWN}
    if known:
        return sorted(known)
    return [UNKNOWN] if present else []


def _validate_top_n(top_n) -> int:
    if isinstance(top_n, bool) or not isinstance(top_n, int) or top_n <= 0:
        raise ValueError("top_n must be a positive integer")
    return top_n


def _nonblank_ids(frame: pd.DataFrame, column: str) -> None:
    for value in frame[column]:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{column} must contain only non-blank strings")


def count_top_terms(links: pd.DataFrame, work_abstracts: pd.DataFrame, *,
                    top_n: int = 20, stopwords: Optional[Iterable[str]] = DEFAULT_STOPWORDS) -> tuple[pd.DataFrame, dict]:
    """Top terms per university from selected work abstracts.

    links: work_id, university_id (eligible works only; unique pairs).
    work_abstracts: work_id, abstract (one selected abstract per work; may be missing).
    Each work contributes once per linked university, so repeated authors or
    affiliations never inflate counts. Repeated tokens count by frequency.
    """
    top_n = _validate_top_n(top_n)
    for column in ("work_id", "university_id"):
        if column not in links.columns:
            raise ValueError(f"links missing column {column}")
    _nonblank_ids(links, "work_id")
    _nonblank_ids(links, "university_id")
    if links.duplicated(subset=["work_id", "university_id"]).any():
        raise ValueError("duplicate (work_id, university_id) pairs; deduplicate upstream")
    if work_abstracts["work_id"].duplicated().any():
        raise ValueError("work_abstracts must have one row per work_id")

    usable: dict[str, Counter] = {}
    for record in work_abstracts.itertuples(index=False):
        counts = Counter(tokenize(record.abstract, stopwords))
        if counts:
            usable[record.work_id] = counts

    totals: dict[str, Counter] = defaultdict(Counter)
    pairs_without_text = 0
    for record in links.itertuples(index=False):
        counts = usable.get(record.work_id)
        if counts is None:
            pairs_without_text += 1
            continue
        totals[record.university_id].update(counts)

    linked_works = set(links["work_id"])
    rows = []
    for university in sorted(totals):
        ranked = sorted(totals[university].items(), key=lambda kv: (-kv[1], kv[0]))[:top_n]
        rows.extend({"university_id": university, "term": term, "frequency": int(freq)}
                    for term, freq in ranked)
    result = pd.DataFrame(rows, columns=["university_id", "term", "frequency"])
    coverage = {
        "pairs_total": int(len(links)),
        "pairs_without_usable_text": pairs_without_text,
        "universities_linked": int(links["university_id"].nunique()),
        "universities_with_terms": len(totals),
        "works_with_usable_text": len(usable),
        "works_unlinked": int(sum(1 for w in work_abstracts["work_id"] if w not in linked_works)),
        "top_n": top_n,
    }
    return result, coverage
