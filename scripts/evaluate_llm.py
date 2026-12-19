"""Live local Ollama smoke test; synthetic contexts only, no customer information."""

import json, time
from app.agent import safe_llm, ollama_ready, run_diagnosis, CATALOG
from app.config import ROOT
import httpx
from app.agent import ollama_config

assert ollama_ready(), "Local model not ready"
cfg = ollama_config()
with httpx.Client(trust_env=False) as c:
    tags = c.get(cfg[0] + "/api/tags").json()["models"]
model = next(x for x in tags if x["name"] == cfg[1])
cases = [
    ("descoberta", "Organizar entrada de solicitações", "CD-01", "K-01"),
    ("qualificação", "Entender necessidades próprias do cliente", "PD-01", "K-02"),
    ("revisão", "Revisar evidência de demanda", "OI-01", "K-03"),
]
rows = []
for name, problem, svc, kid in cases:
    start = time.monotonic()
    ctx = {
        "question_type": "consultative_discovery",
        "sector_section": "TEST_ONLY",
        "allowed": [{"id": svc, "name": "Solução sintética", "problem": problem}],
        "knowledge": [{"id": kid, "principle": "Confirmar evidência, não prometer resultado."}],
    }
    d, mode = safe_llm(ctx, [svc], [kid])
    rows.append(
        {
            "case": name,
            "mode": mode,
            "decision": d,
            "elapsed_seconds": round(time.monotonic() - start, 2),
            "allowlist_valid": mode == "llm_validated"
            and d["service_ids"] == [svc]
            and d["knowledge_ids"] == [kid],
        }
    )
start = time.monotonic()
record = {
    "raw": {},
    "display_name": "EMPRESA FICTÍCIA DE TESTE",
    "stage": "novo",
    "dataset_id": "synthetic",
    "evidence": None,
}
a = run_diagnosis(record, "Como organizar a captação e acompanhar os contatos?", {}, True)
ids = [x["id"] for x in a["service_options"]]
rows.append(
    {
        "case": "langgraph_end_to_end",
        "mode": a["mode"],
        "selected": ids,
        "references": [x["id"] for x in a["sources"]],
        "elapsed_seconds": round(time.monotonic() - start, 2),
        "allowlist_valid": a["mode"] == "llm_validated"
        and bool(ids)
        and set(ids) <= set(c["id"] for c in CATALOG)
        and all(x["price_brl"] is None for x in a["service_options"])
        and a["status"] == "review_required",
    }
)
out = {
    "synthetic_only": True,
    "model": cfg[1],
    "model_digest": model["digest"],
    "total": len(rows),
    "validated": sum(r["allowlist_valid"] for r in rows),
    "cases": rows,
}
(ROOT / "docs" / "ollama_smoke.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
print(out)
