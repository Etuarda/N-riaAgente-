"""Compare baseline and experimental rankers on unchanged reference fixtures."""

import json
import math
import statistics
import time
from app.agent import KNOWLEDGE
from app.config import DATA, ROOT
from app.semantic import configured, index_ready, MODEL_KEY, rank


def metrics(rows, mode):
    hits, recalls, reciprocal, ndcg = [], [], [], []
    for row in rows:
        expected = set(row["expected_chunk_ids"])
        ranks = row["rankings"][mode]
        matches = [i for i, item in enumerate(ranks, 1) if item in expected]
        hits.append(bool(matches))
        recalls.append(len(matches) / len(expected))
        reciprocal.append(1 / matches[0] if matches else 0)
        ideal = sum(1 / math.log2(i + 1) for i in range(1, min(5, len(expected)) + 1))
        ndcg.append(sum(1 / math.log2(i + 1) for i in matches) / ideal)
    return {
        "hit_at_5_count": sum(hits),
        "hit_at_5_pct": round(100 * statistics.mean(hits), 2),
        "mean_recall_at_5_pct": round(100 * statistics.mean(recalls), 2),
        "mrr_at_5": round(statistics.mean(reciprocal), 4),
        "ndcg_at_5": round(statistics.mean(ndcg), 4),
    }


def main():
    if not configured() or not index_ready():
        raise SystemExit("Prepare local model first.")
    entries = [
        json.loads(line)
        for line in (DATA / "golden.jsonl").read_text().splitlines()
        if line.strip()
    ]
    rows = []
    start = time.monotonic()
    for e in entries:
        q = e["input"]
        rankings = {
            "lexical": [x["chunk_id"] for x in KNOWLEDGE.search(q, 5, semantic=False)],
            "semantic": [x[0] for x in rank(q, limit=5, use_pg=False)[0]],
            "hybrid": [x["chunk_id"] for x in KNOWLEDGE.search(q, 5)],
            "decomposed_rerank": [
                x["chunk_id"] for x in KNOWLEDGE.search(q, 5, strategy="decomposed")
            ],
        }
        rows.append(
            {
                "eval_id": e["eval_id"],
                "expected_chunk_ids": e["expected_chunk_ids"],
                "rankings": rankings,
            }
        )
    out = {
        "evaluation_type": "retrieval_reference_labels_not_generation_quality",
        "model": MODEL_KEY,
        "total": len(rows),
        "elapsed_seconds": round(time.monotonic() - start, 2),
        "metrics": {mode: metrics(rows, mode) for mode in rows[0]["rankings"]},
        "cases": rows,
        "note": "Experimental strategy is not a replacement for baseline until evaluated on an independent holdout.",
    }
    (ROOT / "docs" / "retrieval_evaluation_v03.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2)
    )
    print(out["metrics"])


if __name__ == "__main__":
    main()
