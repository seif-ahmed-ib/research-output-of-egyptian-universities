"""Cleaning, deduplication and Wikipedia-to-ROR matching (Member 4)."""
import html
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

from .common import (CHANGE_COLUMNS, REJECT_COLUMNS, WORK_COLUMNS, Audit, current_year, from_json,
                     read_rows, write_csv)
from .logging_utils import get_logger
from .text_processing import normalize_name

CLEAN_COLUMNS = WORK_COLUMNS + ["contributor_source_ids", "contributor_raw_refs"]
MATCH_COLUMNS = ["name", "normalized_name", "ror_id", "match_method", "score", "status", "review_notes",
                 "raw_ref", "score_margin", "review_decision"]
UNIVERSITY_COLUMNS = ["university_id", "ror_id", "name_ar", "name_en", "founding_year", "university_group",
                      "country_code", "raw_ref"]
DOI_PATTERN = re.compile(r"^10\.\d{4,9}/\S+$")
SOURCE_TYPE_MAP = {"journal-article": "article"}


# ---------------------------------------------------------------- field rules
def normalize_doi(value):
    """'https://doi.org/10.1234/ABC ' -> '10.1234/abc'; invalid or missing -> None."""
    if not value:
        return None
    text = str(value).strip().lower()
    text = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:\s*)", "", text).strip()
    return text if DOI_PATTERN.match(text) else None


def clean_title(value):
    text = html.unescape(re.sub(r"</?[a-zA-Z][^<>]*>", "", value or ""))
    return re.sub(r"\s+", " ", text).strip()


def clean_count(value):
    return int(value) if re.fullmatch(r"\d+", str(value or "").strip()) else None


# ---------------------------------------------------------------- works
def clean_record(row, source, allowed_types, audit, known_dois=frozenset()):
    """Apply field rules to one extracted row. Returns the cleaned row or None when rejected."""
    record_id, raw_ref = row["source_id"], row["raw_ref"]

    def update(column, new, reason):
        old = row[column]
        new = "" if new is None else str(new)
        if new != old:
            audit.change(source, record_id, raw_ref, "clean", column, old[:200], new[:200], reason)
            row[column] = new

    row = dict(row)
    if not record_id.strip():
        audit.reject(source, "", raw_ref, "clean", "missing_source_id")
        return None
    update("doi", normalize_doi(row["doi"]), "DOI normalized (prefix removed, lowercase, format checked)")
    if source == "crossref":
        update("source_id", row["source_id"].strip().lower(), "Crossref DOI identifiers are case-insensitive")
        record_id = row["source_id"]
    update("title", clean_title(row["title"]), "HTML tags and extra spaces removed")
    update("citation_count", clean_count(row["citation_count"]), "citation count must be a non-negative integer")
    update("work_type", SOURCE_TYPE_MAP.get(row["work_type"], row["work_type"]), "work type mapped to the shared vocabulary")
    if not row["title"] and not row["doi"]:
        audit.reject(source, record_id, raw_ref, "clean", "no_identity_no_title_and_no_doi")
        return None
    # A Crossref record of a known OpenAlex DOI keeps its match: OpenAlex decides the work type.
    if row["work_type"] not in allowed_types and row["doi"] not in known_dois:
        audit.reject(source, record_id, raw_ref, "clean", "work_type_out_of_scope")
        return None
    return row


def completeness(row):
    return sum(bool(row[c]) and row[c] not in ("[]", "{}") for c in WORK_COLUMNS)


def deduplicate(rows, source, audit):
    """Rows sharing a source ID or a DOI are one record. The most complete row survives and
    keeps the union of affiliations and the raw references of every contributor."""
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen = {}
    for index, row in enumerate(rows):
        for key in (("id", row["source_id"]), ("doi", row["doi"])):
            if key[1]:
                if key in seen:
                    parent[find(index)] = find(seen[key])
                else:
                    seen[key] = index
    groups = defaultdict(list)
    for index, row in enumerate(rows):
        groups[find(index)].append(row)

    survivors = []
    for members in groups.values():
        members.sort(key=lambda r: (-completeness(r), r["raw_ref"]))
        winner = dict(members[0])
        institutions, seen_affiliations, countries = [], set(), set()
        for member in members:
            countries.update(from_json(member["countries"], []))
            for item in from_json(member["institutions"], []):
                key = (item.get("ror"), item.get("id"), item.get("name"))
                if key not in seen_affiliations:
                    seen_affiliations.add(key)
                    institutions.append(dict(item, raw_ref=member["raw_ref"]))
        winner["institutions"] = institutions
        winner["countries"] = sorted(countries)
        winner["contributor_source_ids"] = sorted({m["source_id"] for m in members})
        winner["contributor_raw_refs"] = sorted(m["raw_ref"] for m in members)
        for loser in members[1:]:
            reason = "duplicate_source_id" if loser["source_id"] == winner["source_id"] else "duplicate_doi"
            audit.reject(source, loser["source_id"], loser["raw_ref"], "deduplicate",
                         f"{reason}; merged into {winner['source_id']} ({winner['raw_ref']})")
        survivors.append(winner)
    return sorted(survivors, key=lambda r: r["source_id"])


def has_target_affiliation(row, university_ids):
    return any(item.get("ror") in university_ids for item in from_json(row["institutions"], []))


def clean_source(ctx, source, university_ids, audit):
    rows = read_rows(ctx.interim(f"{source}_works.csv"))
    allowed = set(ctx.config["scope"]["work_types"])
    openalex_dois = set()
    if source == "crossref":
        openalex_dois = {r["doi"] for r in read_rows(ctx.interim("cleaned_openalex_works.csv")) if r["doi"]}
    cleaned = [r for r in (clean_record(row, source, allowed, audit, openalex_dois) for row in rows) if r]
    if source == "crossref":
        # An independent Crossref hit may match through a funder ROR. Require an author affiliation,
        # unless the record was looked up for a DOI that OpenAlex already links to Egypt.
        streams = {r["raw_ref"]: r["stream"] for r in read_rows(ctx.interim("crossref_streams.csv"))}
        kept = []
        for row in cleaned:
            if row["doi"] in openalex_dois or has_target_affiliation(row, university_ids):
                kept.append(row)
            else:
                reason = ("no_verified_egyptian_university_author_affiliation"
                          if streams.get(row["raw_ref"]) == "independent" else "lookup_doi_not_in_openalex_set")
                audit.reject(source, row["source_id"], row["raw_ref"], "eligibility", reason)
        cleaned = kept
    result = deduplicate(cleaned, source, audit)
    write_csv(ctx.interim(f"cleaned_{source}_works.csv"), result, CLEAN_COLUMNS)
    return len(rows), len(result)


# ---------------------------------------------------------------- universities
def similarity(a, b):
    """0-100 score on word-sorted names, so word order does not matter."""
    left, right = " ".join(sorted(a.split())), " ".join(sorted(b.split()))
    return round(100 * SequenceMatcher(None, left, right, autojunk=False).ratio(), 1)


DEFAULT_GENERIC_WORDS = ["university", "national", "of", "the", "in", "for", "and", "egypt"]
MATCH_RANK = {"manual": 0, "exact": 1, "normalized": 2, "alias": 3, "acronym": 4, "fuzzy": 5}


def repair_guarded_typos(text, guarded):
    """'naitional' -> 'national': a near-miss of a distinguishing word (not a prefix, so Germany != German)."""
    fixed = []
    for word in text.split():
        for guard in guarded:
            if (word != guard and not guard.startswith(word) and not word.startswith(guard)
                    and SequenceMatcher(None, word, guard).ratio() >= 0.85):
                word = guard
                break
        fixed.append(word)
    return " ".join(fixed)


def covers_place_words(name_words, candidate_words, generic):
    """True when every distinctive word of the ROR name has a close word in the Wikipedia name."""
    distinctive = [w for w in candidate_words if w not in generic]
    return all(any(w == n or SequenceMatcher(None, w, n).ratio() >= 0.8 for n in name_words) for w in distinctive)


def match_name(name, abbreviation, universities, settings, ambiguous_abbreviations=frozenset()):
    """exact -> normalized -> alias -> acronym -> fuzzy; returns (ror_id, method, score, margin, status, note).

    An abbreviation used by several Wikipedia rows (three "MNU" national universities) proves nothing."""
    if abbreviation and abbreviation.upper() in ambiguous_abbreviations:
        abbreviation = ""
    exact = [u["ror_id"] for u in universities if name == u["name_en"]]
    if len(exact) == 1:
        return exact[0], "exact", 100, 100, "accepted", ""
    target = normalize_name(name)
    for method, names_of in (("normalized", lambda u: [u["name_en"], u["name_ar"]]),
                             ("alias", lambda u: from_json(u["aliases"], []) + from_json(u["former_names"], []))):
        hits = [u["ror_id"] for u in universities if target in {normalize_name(n) for n in names_of(u) if n}]
        if len(hits) == 1:
            return hits[0], method, 100, 100, "accepted", ""
        if hits:
            return hits[0], method, 100, 0, "needs_review", "several ROR records share this name"
    guarded = set(settings["distinguishing_words"])
    generic = set(settings.get("generic_words", DEFAULT_GENERIC_WORDS))
    target = repair_guarded_typos(target, guarded)
    words = set(target.split())
    scores = []
    for university in universities:
        names = [university["name_en"], university["name_ar"], *from_json(university["aliases"], [])]
        best = max(((similarity(target, normalize_name(n)), normalize_name(n)) for n in names if n), default=(0, ""))
        place_ok = covers_place_words(target.split(), best[1].split(), generic)
        conflict = (words & guarded) != (set(best[1].split()) & guarded)
        acronyms = {a.upper() for a in from_json(university["acronyms"], [])}
        scores.append((best[0], university["ror_id"], conflict, bool(abbreviation) and abbreviation.upper() in acronyms,
                       place_ok))
    scores.sort(key=lambda s: (-s[0], s[1]))
    by_acronym = [s for s in scores if s[3] and not s[2] and s[0] >= settings["review_floor"]]
    if len(by_acronym) == 1:
        return by_acronym[0][1], "acronym", by_acronym[0][0], 100, "accepted", "abbreviation equals ROR acronym"
    # A ROR name whose own place words are absent from the Wikipedia name is a different institution
    # ("Damanhour National University" is not "Mansoura National University"), however similar the rest looks.
    plausible = [s for s in scores if s[4]]
    if not plausible:
        return "", "none", scores[0][0], 0, "unmatched", "no ROR name shares its place words"
    score, ror_id, conflict = plausible[0][:3]
    margin = round(score - (plausible[1][0] if len(plausible) > 1 else 0), 1)
    if score < settings["review_floor"]:
        return "", "none", score, margin, "unmatched", ""
    if conflict:
        # "National University of X" and "X University" are separate legal institutions, so this is a
        # decision, not a doubt: do not link them.
        return "", "none", score, margin, "unmatched", "distinguishing word differs: not the same institution"
    if score >= settings["fuzzy_threshold"] and margin >= settings["min_margin"]:
        return ror_id, "fuzzy", score, margin, "accepted", ""
    return ror_id, "fuzzy", score, margin, "needs_review", "below threshold or margin"


def match_universities(ctx, audit):
    universities = read_rows(ctx.interim("ror_universities.csv"))
    wiki = read_rows(ctx.interim("wikipedia_universities.csv"))
    settings = ctx.config["matching"]
    manual_path = ctx.path(settings["manual_decisions_file"])
    manual = {normalize_name(r["wikipedia_name"]): r for r in read_rows(manual_path)} if manual_path.exists() else {}
    known = {u["ror_id"] for u in universities}
    counts = Counter(e["abbreviation"].upper() for e in wiki if e["abbreviation"])
    ambiguous = {a for a, n in counts.items() if n > 1}
    matches = []
    for entry in wiki:
        key = normalize_name(entry["name"])
        ror_id, method, score, margin, status, note = match_name(entry["name"], entry["abbreviation"],
                                                                 universities, settings, ambiguous)
        decision = ""
        if key in manual:
            chosen = manual[key]["ror_id"].strip()
            if chosen and chosen not in known:
                raise ValueError(f"manual_matches.csv: {chosen} is not in ror_universities.csv")
            ror_id, method, note = chosen, "manual", manual[key]["review_note"]
            status = "accepted" if chosen else "unmatched"
            decision = f"reviewed by {manual[key]['reviewer']}"
        matches.append({"name": entry["name"], "normalized_name": key, "ror_id": ror_id, "match_method": method,
                        "score": score, "status": status, "review_notes": note, "raw_ref": entry["raw_ref"],
                        "score_margin": margin, "review_decision": decision})
    # One ROR record can belong to one Wikipedia row. The strongest method claims it first, whatever the
    # order of the table, so an exact name can never lose its record to an earlier fuzzy guess.
    used = {}
    for index in sorted(range(len(matches)), key=lambda i: (MATCH_RANK.get(matches[i]["match_method"], 9), i)):
        match = matches[index]
        if match["status"] != "accepted":
            continue
        claimed = used.get(match["ror_id"])
        mine = {"key": match["normalized_name"], "name": match["name"], "entry": wiki[index], "index": index}
        if claimed is None:
            used[match["ror_id"]] = mine
        elif claimed["key"] == match["normalized_name"]:
            # The same name listed twice: the row listed first stays, the later one is the duplicate.
            keep, drop = (claimed, mine) if claimed["index"] < index else (mine, claimed)
            if drop is claimed:
                matches[claimed["index"]]["status"] = "rejected"
                matches[claimed["index"]]["review_notes"] = "same name listed twice"
            else:
                match["status"], match["review_notes"] = "rejected", "same name listed twice"
            used[match["ror_id"]] = keep
            audit.reject("wikipedia", drop["name"], matches[drop["index"]]["raw_ref"], "match",
                         "duplicate_wikipedia_entry")
        else:
            match["status"], match["review_notes"] = "needs_review", f"ROR already matched by '{claimed['name']}'"
    evidence_path = ctx.path(ctx.config["universities"].get("arabic_names_file", "university_arabic_names.csv"))
    evidence_rows = read_rows(evidence_path) if evidence_path.is_file() else []
    arabic_evidence = {row["ror_id"]: row for row in evidence_rows}
    if len(arabic_evidence) != len(evidence_rows) or arabic_evidence.keys() - known:
        raise ValueError("Arabic-name evidence must have one row per in-scope ROR ID")
    result = []
    for university in universities:
        name_ar = university["name_ar"]
        evidence = arabic_evidence.get(university["ror_id"])
        if not name_ar and evidence:
            name_ar = evidence["name_ar"].strip()
            if not name_ar or not evidence["source_url"].startswith("https://") or not evidence["retrieved_date"]:
                raise ValueError("Arabic-name evidence must include a name, HTTPS source URL and retrieval date")
            audit.change("ror", university["ror_id"], university["raw_ref"], "enrich", "name_ar", "", name_ar,
                         f"{evidence['evidence']} Source: {evidence['source_url']} (retrieved {evidence['retrieved_date']})")
        found = used.get(university["ror_id"], {}).get("entry")
        year = found["founding_year"] if found else ""
        source_of_year = "wikipedia"
        if not year:
            year, source_of_year = university["established"], "ror"
        if year and not 900 <= int(year) <= current_year():
            audit.change("wikipedia", university["ror_id"], university["raw_ref"], "clean", "founding_year", year, "",
                         "founding year outside 900..current year")
            year = ""
        if found and source_of_year == "ror" and year:
            audit.change("wikipedia", university["ror_id"], found["raw_ref"], "clean", "founding_year", "", year,
                         "missing on Wikipedia, filled from the ROR 'established' field")
        result.append({
            "university_id": university["ror_id"], "ror_id": university["ror_id"], "name_ar": name_ar,
            "name_en": university["name_en"], "founding_year": year,
            "university_group": found["group"] if found else "Unknown", "country_code": university["country_code"],
            "raw_ref": [university["raw_ref"]] + ([found["raw_ref"]] if found else []),
        })
    write_csv(ctx.interim("university_matching.csv"), matches, MATCH_COLUMNS)
    write_csv(ctx.interim("cleaned_universities.csv"), result, UNIVERSITY_COLUMNS)
    from .join_audit import lookup, record_lookups

    record_lookups(ctx, "clean", lookup("Official Arabic name evidence", ("Scoped ROR universities", evidence_path.name),
        "ror_id", [u["ror_id"] for u in universities if not u["name_ar"]], [e["ror_id"] for e in evidence_rows],
        len(result), missing="Keep Arabic name blank; registered ROR names take priority",
        duplicates="Require unique evidence keys within ROR scope"))
    get_logger().info("matching %s", dict(Counter(m["status"] for m in matches)))


# ---------------------------------------------------------------- stage
def changelog_rows(changes, rejects):
    """Summary required by the course: step, column, rule, rows_affected, before/after example."""
    grouped = {}
    for change in changes:
        key = (change["step"], change["column"], change["reason"])
        grouped.setdefault(key, [0, change["before_value"], change["after_value"]])[0] += 1
    for reject in rejects:
        key = (reject["step"], "(row)", reject["reject_reason"].split(";")[0])
        grouped.setdefault(key, [0, reject["raw_ref"], "moved to data/rejected"])[0] += 1
    return [{"step": k[0], "column": k[1], "rule": k[2], "rows_affected": v[0], "before_example": v[1],
             "after_example": v[2]} for k, v in sorted(grouped.items())]


def run_cleaning(ctx):
    """Stage: clean both work sources and match the universities."""
    works_audit, university_audit = Audit(), Audit()
    match_universities(ctx, university_audit)
    university_ids = {r["ror_id"] for r in read_rows(ctx.interim("ror_universities.csv"))}
    counts = {}
    for source in ("openalex", "crossref"):  # OpenAlex first: Crossref eligibility depends on it
        counts[source] = clean_source(ctx, source, university_ids, works_audit)
    write_csv(ctx.rejected("rejected_works.csv"), works_audit.rejects, REJECT_COLUMNS)
    write_csv(ctx.rejected("rejected_universities.csv"), university_audit.rejects, REJECT_COLUMNS)
    changes = works_audit.changes + university_audit.changes
    for number, change in enumerate(changes, start=1):
        change["change_id"] = f"C{number:07d}"
    write_csv(ctx.report("row_change_log.csv"), changes, CHANGE_COLUMNS)
    write_csv(ctx.report("cleaning_changelog.csv"), changelog_rows(changes, works_audit.rejects + university_audit.rejects),
              ["step", "column", "rule", "rows_affected", "before_example", "after_example"])
    for source, (before, after) in counts.items():
        get_logger().info("cleaning %s in=%d out=%d rejected=%d", source, before, after, before - after)

