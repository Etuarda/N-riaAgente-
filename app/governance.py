"""Version-bound knowledge approval; lab is explicit, pilot fails closed."""

import hashlib
import json
import os
from .collections import corpus_path, reference_path
from .config import DATA


def operating_mode():
    return (
        "pilot"
        if os.getenv("NORIA_KNOWLEDGE_MODE", "lab") == "pilot" or os.getenv("NORIA_PUBLIC") == "1"
        else "lab"
    )


def inventory(collection):
    raw = corpus_path(collection).read_bytes()
    cards = [json.loads(line) for line in raw.splitlines() if line.strip()]
    ids = [c["chunk_id"] for c in cards]
    if len(ids) != len(set(ids)):
        raise ValueError("IDs duplicados no corpus.")
    return {
        "collection": collection,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "count": len(ids),
        "card_ids": ids,
    }


def approved_ids(collection):
    info = inventory(collection)
    try:
        manifest = json.loads((DATA / "corpus_approvals.json").read_text(encoding="utf-8"))
        if (
            manifest.get("status") != "approved_owner_applied"
            or manifest.get("schema_version") != 2
        ):
            return set()
        spec = manifest["collections"][collection]
        if (
            spec["sha256"] == info["sha256"]
            and spec["references_sha256"]
            == hashlib.sha256(reference_path(collection).read_bytes()).hexdigest()
            and spec["approved_by"].strip()
            and spec["approved_at"]
            and set(spec["card_ids"]) <= set(info["card_ids"])
        ):
            return set(spec["card_ids"])
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        pass
    return set()


def eligible(collection, card_id):
    return operating_mode() == "lab" or card_id in approved_ids(collection)
