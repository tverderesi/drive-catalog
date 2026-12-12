"""Convert an Ask Catalog question into one bounded read-only catalog action."""

from dataclasses import dataclass
import json
import re


@dataclass(frozen=True)
class CatalogQuestion:
    kind: str
    query: str = ""


def clean_question(value, maximum=300):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        raise ValueError(f"Enter a question of up to {maximum} characters.")
    value = value.strip()
    if not value.isprintable():
        raise ValueError("Use a single line of text.")
    return value


def local_question(question):
    question = clean_question(question)
    term = question.rstrip("?!").strip()
    if re.fullmatch(r"(?i)(?:list|show|what are|which are|liste|mostre)(?: me)?(?: my| os)? (?:cataloged |catalogued )?(?:drives|discos)", term):
        return CatalogQuestion("drives")
    quoted = re.search(r'["“]([^"”]+)["”]', term)
    if quoted:
        term = quoted[1]
    else:
        term = re.sub(r"(?i)^(?:which drive (?:has|contains)|where (?:can i find|is|are)|find|show me|do i have|where did i save|onde (?:est[aá]|acho)|encontre|procure)\s+", "", term).strip()
    if len(term) < 2:
        raise ValueError("Enter at least two characters of a title or file name.")
    return CatalogQuestion("search", clean_question(term, 200))


def model_question(text):
    if not isinstance(text, str) or len(text) > 1500:
        raise ValueError("The AI didn't return a valid catalog query. Try local search instead.")
    text = text.strip()
    fence = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.I)
    try:
        parsed = json.loads(fence[1] if fence else text)
        if not isinstance(parsed, dict) or parsed.keys() != {"kind", "query"}:
            raise ValueError
        kind, query = parsed["kind"], parsed["query"]
        if kind == "drives" and query == "":
            return CatalogQuestion("drives")
        if kind == "search" and isinstance(query, str) and len(query.strip()) >= 2:
            return CatalogQuestion("search", clean_question(query, 200))
    except (ValueError, RecursionError):
        pass
    raise ValueError("The AI didn't return a valid catalog query. Try local search instead.")
