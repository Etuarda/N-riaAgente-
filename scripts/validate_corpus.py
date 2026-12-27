"""Offline integrity gate; not a substitute for qualitative owner review."""

import json
from app.governance import inventory, approved_ids
from app.collections import corpus_path
from app.config import DATA


def main():
    results = []
    for collection in ("sales", "branding", "specialists"):
        info = inventory(collection)
        cards = [
            json.loads(line)
            for line in corpus_path(collection).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        refs = json.loads(
            (
                DATA
                / (
                    {
                        "sales": "noria_references_v1.json",
                        "branding": "branding/branding_references.json",
                        "specialists": "specialists/references.json",
                    }[collection]
                )
            ).read_text(encoding="utf-8")
        )
        refs = refs["references"] if isinstance(refs, dict) else refs
        ids = {r["reference_id"] for r in refs}
        for card in cards:
            if (
                not card["title"].strip()
                or not card["principle"].strip()
                or not card["reference_ids"]
                or not set(card["reference_ids"]) <= ids
            ):
                raise SystemExit("Invalid card/reference in " + collection)
        results.append(
            {
                "collection": collection,
                "count": info["count"],
                "sha256": info["sha256"],
                "approved_count": len(approved_ids(collection)),
            }
        )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
