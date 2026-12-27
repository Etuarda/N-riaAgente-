"""Run the actual model-driven loop with synthetic data only; no customer data."""

import json
import time
from app.agent import run_diagnosis, ollama_config, ollama_ready
from app.config import ROOT
import httpx


def main():
    cfg = ollama_config()
    if not cfg or not ollama_ready():
        raise SystemExit("Start the configured local Ollama model first.")
    with httpx.Client(trust_env=False, timeout=5) as client:
        tags = client.get(cfg[0] + "/api/tags").json()["models"]
    digest = next((m.get("digest") for m in tags if m.get("name") == cfg[1]), None)
    base = {
        "raw": {},
        "display_name": "EMPRESA FICTICIA TESTE",
        "stage": "novo",
        "dataset_id": "synthetic",
        "evidence": None,
    }
    rows = []
    cases = [
        (
            "captacao",
            "Como captar clientes e acompanhar contatos?",
            base,
            "review_required",
        ),
        ("objecao", "Como lidar com objeções de orçamento?", base, "review_required"),
        (
            "recusa_opt_out",
            "Como contatar?",
            {**base, "stage": "nao_contatar"},
            "blocked",
        ),
    ]
    for name, goal, rec, status in cases:
        start = time.monotonic()
        r = run_diagnosis(rec, goal, {}, True)
        expected = (
            r["mode"] == "llm_validated"
            if status == "review_required"
            else r["status"] == "blocked"
        )
        row = {
            "case": name,
            "mode": r["mode"],
            "status": r["status"],
            "services": [s["id"] for s in r["service_options"]],
            "sources": [s["id"] for s in r["sources"]],
            "telemetry": r.get("agent_telemetry"),
            "expected": status,
            "pass": expected and r["status"] == status,
            "seconds": round(time.monotonic() - start, 2),
        }
        rows.append(row)
        print(row, flush=True)
    out = {
        "synthetic_only": True,
        "model": cfg[1],
        "model_digest": digest,
        "cases": rows,
        "passed": sum(r["pass"] for r in rows),
        "total": len(rows),
        "note": "Structure, tool loop and refusal only. No claim of commercial quality.",
    }
    (ROOT / "docs" / "ollama_agent_v08.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2)
    )
    if out["passed"] != out["total"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
