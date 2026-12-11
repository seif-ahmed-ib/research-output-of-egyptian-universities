"""Rebuild an abstract from OpenAlex word positions (Member 3)."""
import re


def rebuild_abstract(inverted_index):
    """Return (text, status).

    {"research": [1], "Egyptian": [0]} -> ("Egyptian research", "complete")

    status: complete  every position 0..max is filled by exactly one word
            partial   some positions are missing (nothing is invented)
            invalid   wrong types, negative positions or two words in one position
            missing   no abstract
    """
    if inverted_index is None or inverted_index == "":
        return "", "missing"
    if not isinstance(inverted_index, dict) or not inverted_index:
        return "", "invalid" if inverted_index else "missing"
    words = {}
    for word, positions in inverted_index.items():
        if not isinstance(positions, list):
            return "", "invalid"
        for position in positions:
            if type(position) is not int or position < 0:
                return "", "invalid"
            if words.setdefault(position, word) != word:
                return "", "invalid"
    if not words:
        return "", "missing"
    text = " ".join(words[position] for position in sorted(words))
    return text, "complete" if len(words) == max(words) + 1 else "partial"


def plain_abstract(value: str):
    """Crossref abstracts arrive as JATS XML text: strip the tags only."""
    text = re.sub(r"<jats:title>.*?</jats:title>", " ", value or "", flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text, "complete" if text else "missing"
