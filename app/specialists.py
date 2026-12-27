"""Original service-oriented guidance, separate from private evidence and the sales corpus."""

import json
from .config import DATA
from .governance import eligible
from .retrieval import Knowledge
from . import rag_client

REFERENCES = {
    r["reference_id"]: r
    for r in json.loads((DATA / "specialists/references.json").read_text(encoding="utf-8"))[
        "references"
    ]
}
SERVICES_EXTENSION = json.loads((DATA / "specialists/services.json").read_text(encoding="utf-8"))
KNOWLEDGE = Knowledge("specialists")
CARDS = {c["chunk_id"]: c for c in KNOWLEDGE.cards}
DOMAIN = {
    "BR-01": "branding",
    "BR-02": "branding",
    "MK-01": "marketing",
    "MK-02": "marketing",
    "PD-01": "web",
    "PD-02": "web",
    "CD-01": "conversion",
    "CD-02": "automation",
    "OI-01": "automation",
    "OI-02": "ai",
    "OI-03": "software",
    "AC-01": "accounting",
    "PM-01": "paid_media",
    "PM-02": "paid_media",
}


def select(service_id, query="", limit=2):
    domain = DOMAIN.get(service_id)
    if not domain:
        return []
    # Only public authorial knowledge receives the controlled query; no transcript index.
    ranked = KNOWLEDGE.search(query + " " + domain, k=len(CARDS), semantic=rag_client.configured())
    matching = [c for c in ranked if c["domain"] == domain]
    matching += [
        c
        for c in CARDS.values()
        if c["domain"] == domain and c["chunk_id"] not in {x["chunk_id"] for x in matching}
    ]
    matching.sort(key=lambda c: c["service_id"] != service_id)
    return [c for c in matching if eligible("specialists", c["chunk_id"])][:limit]


def citation(card):
    return dict(
        id=card["chunk_id"],
        title=card["title"],
        principle=card["principle"],
        references=[REFERENCES[r] for r in card["reference_ids"]],
    )
