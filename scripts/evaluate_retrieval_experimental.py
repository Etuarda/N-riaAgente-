"""Local lexical comparison. Semantic quality and generation are separate tests."""

import json
import time
from app.agent import KNOWLEDGE
from app.config import DATA
from scripts.evaluate_retrieval import metrics


def main():
    entries = [
        json.loads(line)
        for line in (DATA / "golden.jsonl").read_text().splitlines()
        if line.strip()
    ]
    modes = ("baseline", "decomposed", "diverse")
    elapsed = dict.fromkeys(modes, 0.0)
    rows = []
    for e in entries:
        rankings = {}
        for mode in modes:
            start = time.monotonic()
            rankings[mode] = [
                c["chunk_id"]
                for c in KNOWLEDGE.search(e["input"], 5, semantic=False, strategy=mode)
            ]
            elapsed[mode] += time.monotonic() - start
        rows.append({"expected_chunk_ids": e["expected_chunk_ids"], "rankings": rankings})
    if metrics(rows, "baseline")["hit_at_5_count"] < 42 or len(rows) != 50:
        raise SystemExit("Regressão do benchmark lexical congelado (50 casos, mínimo 42 hits).")
    print(
        json.dumps(
            {
                "synthetic_reference_labels": True,
                "semantic": False,
                "total": len(rows),
                "metrics": {m: metrics(rows, m) for m in modes},
                "elapsed_ms": {m: round(v * 1000, 2) for m, v in elapsed.items()},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
