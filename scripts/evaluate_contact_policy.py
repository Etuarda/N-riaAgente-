"""Reproducible synthetic goldens, not a real-world accuracy estimate."""

import json
from collections import Counter
from pathlib import Path
from app.contact_policy import classify_contact


def main():
    path = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "contact_policy.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    counts = Counter((r["label"], classify_contact(r["text"]).signal) for r in rows)
    labels = ("refusal", "review", "none")
    result = {label: {p: counts[label, p] for p in labels} for label in labels}
    print(
        json.dumps(
            {"synthetic_only": True, "total": len(rows), "confusion_matrix": result}, indent=2
        )
    )
    if any(counts[a, b] for a in labels for b in labels if a != b):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
