"""Named, immutable public collections. Private brand evidence is never indexed."""

from pathlib import Path
import os
from .config import DATA, ROOT

COLLECTIONS = {
    "sales": DATA / "knowledge.jsonl",
    "branding": DATA / "branding" / "branding_knowledge.jsonl",
}


def corpus_path(collection="sales"):
    if collection not in COLLECTIONS:
        raise ValueError("Coleção de conhecimento desconhecida.")
    return COLLECTIONS[collection]


def index_paths(collection="sales"):
    corpus_path(collection)
    if collection == "sales":
        return DATA / "knowledge_vectors.npz", DATA / "knowledge_vectors_manifest.json"
    directory = Path(
        os.getenv("NORIA_BRANDING_INDEX_DIR", str(ROOT / "instance" / "branding_index"))
    )
    return directory / "branding_vectors.npz", directory / "branding_vectors_manifest.json"
