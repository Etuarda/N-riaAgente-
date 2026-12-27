"""Named, immutable public collections. Private brand evidence is never indexed."""

from pathlib import Path
import os
from .config import DATA, ROOT

COLLECTIONS = {
    "sales": DATA / "knowledge.jsonl",
    "branding": DATA / "branding" / "branding_knowledge.jsonl",
    "specialists": DATA / "specialists" / "knowledge.jsonl",
}


def corpus_path(collection="sales"):
    if collection not in COLLECTIONS:
        raise ValueError("Coleção de conhecimento desconhecida.")
    return COLLECTIONS[collection]


def reference_path(collection="sales"):
    corpus_path(collection)
    return (
        DATA
        / {
            "sales": "noria_references_v1.json",
            "branding": "branding/branding_references.json",
            "specialists": "specialists/references.json",
        }[collection]
    )


def index_paths(collection="sales"):
    corpus_path(collection)
    if collection == "sales":
        return DATA / "knowledge_vectors.npz", DATA / "knowledge_vectors_manifest.json"
    if collection == "specialists":
        directory = Path(
            os.getenv("NORIA_SPECIALISTS_INDEX_DIR", str(ROOT / "instance" / "specialists_index"))
        )
        return (
            directory / "specialists_vectors.npz",
            directory / "specialists_vectors_manifest.json",
        )
    directory = Path(
        os.getenv("NORIA_BRANDING_INDEX_DIR", str(ROOT / "instance" / "branding_index"))
    )
    return directory / "branding_vectors.npz", directory / "branding_vectors_manifest.json"
