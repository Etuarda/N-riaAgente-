"""Offline retrieval benchmark for isolated corpora: synthetic labels, not generation quality."""

import json
import time

from app.config import ROOT, DATA
from app.retrieval import Knowledge
from app.branding import brand_retrieve
from app.semantic import rank, configured, index_ready, MODEL_KEY
from scripts.evaluate_retrieval import metrics


def evaluate(collection, entries, field, label):
    kb = Knowledge(collection)
    cases = []
    start = time.monotonic()
    for item in entries:
        q = item[field]
        rankings = {"lexical": [x["chunk_id"] for x in kb.search(q, 5, semantic=False)]}
        if configured() and index_ready(collection):
            rankings["semantic"] = [
                x[0] for x in rank(q, limit=5, use_pg=False, collection=collection)[0]
            ]
            rankings["hybrid"] = [x["chunk_id"] for x in kb.search(q, 5)]
        if collection == "branding":
            rankings["contextual"] = [x["chunk_id"] for x in brand_retrieve(q, item["evidence"])]
        cases.append(
            {"eval_id": item["eval_id"], "expected_chunk_ids": item[label], "rankings": rankings}
        )
    valid = {c["chunk_id"] for c in kb.cards}
    assert all(set(ids) <= valid for case in cases for ids in case["rankings"].values())
    return {
        "total": len(cases),
        "elapsed_seconds": round(time.monotonic() - start, 2),
        "metrics": {m: metrics(cases, m) for m in cases[0]["rankings"]},
        "cases": cases,
    }


def main():
    brand = [
        json.loads(l)
        for l in (ROOT / "tests/fixtures/branding_golden.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    sales = [
        json.loads(l) for l in (DATA / "golden.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    result = {
        "method": "Question-only baselines; contextual experiment with actual supplied fixture evidence and rule-based query hints. Original reference labels; corpus-separated; not qualitative evaluation.",
        "model": MODEL_KEY if configured() else None,
        "branding": evaluate("branding", brand, "question", "expected_relevant_cards"),
        "sales": evaluate("sales", sales, "input", "expected_chunk_ids"),
    }
    (ROOT / "docs/branding_retrieval_v07.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        json.dumps(
            {c: result[c]["metrics"] for c in ("branding", "sales")}, ensure_ascii=False, indent=2
        )
    )


if __name__ == "__main__":
    main()
