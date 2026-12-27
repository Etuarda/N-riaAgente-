"""Synthetic evaluation of specialist lexical recall and service-aware retrieval; no real leads."""

import json
from app.config import ROOT
from app.specialists import KNOWLEDGE, select


def main():
    cases = [
        json.loads(line)
        for line in (ROOT / "tests/fixtures/specialists_golden.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    hits = routed = 0
    for case in cases:
        global_rank = KNOWLEDGE.search(case["query"], 5, semantic=False)
        hits += any(c["domain"] == case["domain"] for c in global_rank)
        routed += any(
            c["domain"] == case["domain"] and c["service_id"] == case["service_id"]
            for c in select(case["service_id"], case["query"], 2)
        )
    print(
        json.dumps(
            {
                "synthetic_cases": len(cases),
                "global_domain_hit_at_5": hits,
                "routed_exact_service_hit_at_2": routed,
                "note": "Author-generated synthetic cases; routed result is not a measured classifier accuracy.",
            },
            ensure_ascii=False,
        )
    )
    if hits < 15 or routed != len(cases):
        raise SystemExit("Specialist retrieval regression (initial lab gate).")


if __name__ == "__main__":
    main()
