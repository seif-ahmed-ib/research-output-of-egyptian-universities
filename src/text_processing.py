"""Name normalization (English and Arabic), tokens, topic tags and top terms (Member 3)."""
import re
import unicodedata
from collections import Counter, defaultdict
from functools import lru_cache

from .abstract_rebuilder import plain_abstract, rebuild_abstract
from .common import from_json, read_rows, write_csv
from .logging_utils import get_logger

ABSTRACT_COLUMNS = ["source", "source_id", "abstract", "status", "raw_ref"]
TOPIC_COLUMNS = ["source", "source_id", "topic", "raw_ref"]
TERM_COLUMNS = ["university_id", "term", "frequency"]

ARABIC_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه", "ـ": ""})

STOPWORDS = set("""
the and for are was were with that this from have has had not but its their they them these those which
who whom been being into onto over under between among through during before after above below such than
then also can could may might will would shall should one two three four five all any each both more most
other some only own same very our your his her she him you
study studies results result method methods conclusion conclusions background objective objectives aim
aims purpose abstract introduction paper research using used use based showed show shows shown found
significant significantly however therefore moreover furthermore respectively proposed approach analysis
data different compared between group groups effect effects high higher low lower increase increased
decrease decreased level levels total model performance new novel well due while when where how what
""".split())


def normalize_name(name: str) -> str:
    """Form used only for matching; the original name is always kept."""
    text = unicodedata.normalize("NFKD", name or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.translate(ARABIC_MAP).casefold()
    text = re.sub(r"\b(al|el)[\s\-‐-―]+", "al", text)  # "El-Sadat" and "Al Sadat" -> "alsadat"
    text = text.replace("&", " and ")
    text = re.sub(r"[^\w\s]|_", " ", text)
    words = [w for w in text.split() if w != "the"]
    return " ".join(words)


def tokenize(text: str, minimum=3):
    words = re.findall(r"[a-z][a-z\-]*[a-z]", (text or "").lower())
    return [w for w in words if len(w) >= minimum and w not in STOPWORDS]


@lru_cache(maxsize=None)
def topic_pattern(keywords):
    return re.compile(r"\b(?:" + "|".join(re.escape(k.lower()) for k in keywords) + r")\b")


def tag_topics(text: str, topic_lists):
    """Keyword tagging: a work gets every topic whose keyword appears as a whole word."""
    lowered = (text or "").lower()
    found = [topic for topic, keywords in topic_lists.items() if topic_pattern(tuple(keywords)).search(lowered)]
    return sorted(found) or ["Unknown"]


def build_text_features(ctx):
    """Stage: one abstract row and topic rows for every accepted source record."""
    topic_lists = ctx.config["text"]["topics"]
    abstracts, topics = [], []
    for source in ("openalex", "crossref"):
        for row in read_rows(ctx.interim(f"cleaned_{source}_works.csv")):
            value = from_json(row["abstract_inverted_index"])
            text, status = plain_abstract(value) if isinstance(value, str) else rebuild_abstract(value)
            key = {"source": source, "source_id": row["source_id"], "raw_ref": row["raw_ref"]}
            abstracts.append(dict(key, abstract=text, status=status))
            for topic in tag_topics(f"{row['title']} {text}", topic_lists):
                topics.append(dict(key, topic=topic))
    write_csv(ctx.interim("reconstructed_abstracts.csv"), abstracts, ABSTRACT_COLUMNS)
    write_csv(ctx.interim("research_topics.csv"), topics, TOPIC_COLUMNS)
    get_logger().info("text abstracts=%d complete=%d topics=%d", len(abstracts),
                      sum(a["status"] == "complete" for a in abstracts), len(topics))


def build_top_terms(ctx):
    """Stage: most frequent terms per university; every work counts once per university."""
    minimum, top = ctx.config["text"]["min_token_length"], ctx.config["text"]["top_terms"]
    from .join_audit import lookup, record_lookups

    works = read_rows(ctx.interim("works.csv"))
    texts = {w["work_id"]: w["abstract"] for w in works}
    tokens = {work_id: Counter(tokenize(text, minimum)) for work_id, text in texts.items()}
    counters = defaultdict(Counter)
    links = read_rows(ctx.interim("work_university.csv"))
    for link in links:  # pairs are already unique
        counters[link["university_id"]].update(tokens[link["work_id"]])
    rows = []
    for university in sorted(counters):
        ranked = sorted(counters[university].items(), key=lambda kv: (-kv[1], kv[0]))[:top]
        rows += [{"university_id": university, "term": term, "frequency": count} for term, count in ranked]
    write_csv(ctx.interim("university_top_terms.csv"), rows, TERM_COLUMNS)
    record_lookups(ctx, "terms", lookup("University abstract term counts", ("work_university.csv", "works.csv"),
        "work_id", [row["work_id"] for row in links], [row["work_id"] for row in works], len(rows),
        missing="Orphan work ID fails; an empty abstract yields no tokens",
        duplicates="Unique work–university pairs; one abstract per work ID"))
