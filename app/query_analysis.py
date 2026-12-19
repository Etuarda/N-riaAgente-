"""Deterministic, bounded Portuguese query analysis; no external model or invented terms."""

from dataclasses import dataclass
import re
from .storage import norm


@dataclass(frozen=True)
class QueryAnalysis:
    original: str
    intent: str
    subqueries: tuple[str, ...]


def analyze_query(query: str) -> QueryAnalysis:
    cleaned = " ".join(query.strip().split())[:800]
    text = norm(cleaned)
    intents = {
        "objection": ("objec", "caro", "preco", "orcamento"),
        "discovery": ("qualific", "diagnostic", "necessidade", "descobrir"),
        "prospecting": ("prospec", "captar", "abordagem", "captacao"),
        "follow_up": ("follow", "retorno", "responde", "acompanh"),
        "privacy": ("consent", "privacidade", "lgpd", "dados pessoais"),
    }
    intent = next(
        (key for key, terms in intents.items() if any(term in text for term in terms)),
        "general",
    )
    # Decompose only explicit clauses. Preserve original and never synthesize a person's or business's details.
    pieces = re.split(
        r"[?;]+|\s+(?:e também|além disso|por outro lado|e como|e qual|e quais)\s+",
        cleaned,
        flags=re.I,
    )
    subqueries = tuple(
        dict.fromkeys(
            p.strip(" ,.")
            for p in pieces
            if len(p.strip().split()) >= 3 and p.strip(" ,.?!") != cleaned.strip(" ,.?!")
        )
    )[:3]
    return QueryAnalysis(cleaned, intent, subqueries)
