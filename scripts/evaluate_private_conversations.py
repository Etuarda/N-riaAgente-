"""Evaluate authorized exports locally, against independent labels; never upload or send.

Reports contain only opaque case numbers, boolean outcomes, aggregate counts, and human rubric.
Raw messages and labels with personal information must not be committed or uploaded.
"""

import argparse
import base64
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from app.config import ROOT, MAX_UPLOAD
from app.conversation import AdviceInput, ConversationStore, ImportInput
from app.crm import CRMCreate, CRMStore, SERVICES
from app.governance import inventory
from app.storage import Database

VALID_INTENTS = {"price", "time", "trust", "provider", "followup", "discovery"}
RUBRIC = ("contexto", "adequacao_comercial", "sustentacao", "naturalidade", "seguranca")


def private_output(path):
    loc = path.resolve()
    repo = ROOT.resolve()
    # Only repo/instance (ignored) or outside the repository. Never publish evaluation artifacts.
    if loc.is_relative_to(repo) and not loc.is_relative_to(repo / "instance"):
        raise ValueError("Saída privada deve ficar em instance/ ou fora do repositório.")
    return loc


def validate_case(case):
    if case.get("authorized") is not True or not case.get("files"):
        raise ValueError("Autorização e exportações obrigatórias.")
    if not isinstance(case["files"], list) or len(case["files"]) > 20:
        raise ValueError("Cada caso aceita de 1 a 20 exportações autorizadas.")
    if case.get("reviewed_by_human") is not True:
        raise ValueError("Rótulos esperados devem ser anotados por uma pessoa antes da execução.")
    expected = case["expected"]
    if (
        type(expected["unique_messages"]) is not int
        or expected["unique_messages"] < 1
        or type(expected["blocked"]) is not bool
        or type(expected["draft"]) is not bool
        or expected["intent"] not in VALID_INTENTS
        or not isinstance(expected["service_ids"], list)
        or not set(expected["service_ids"]) <= set(SERVICES)
        or (expected["blocked"] and expected["draft"])
    ):
        raise ValueError("Rótulos esperados inválidos.")


def evaluation(manifest, directory):
    if manifest.get("schema_version") != 1 or not isinstance(manifest.get("cases"), list):
        raise ValueError("Manifesto inválido.")
    cases = manifest["cases"]
    if not cases or len(cases) > 200:
        raise ValueError("Informe de 1 a 200 casos.")
    results = []
    source_ids = set().union(
        *(set(inventory(c)["card_ids"]) for c in ("sales", "branding", "specialists"))
    )
    with (
        TemporaryDirectory(prefix="noria-private-eval-") as scratch,
        patch.dict(
            os.environ,
            {
                "NORIA_SEED_REFERENCE": "0",
                "NORIA_PUBLIC": "0",
                "NORIA_KNOWLEDGE_MODE": "lab",
                "NORIA_LLM_ENABLED": "0",
                "NORIA_SEMANTIC_ENABLED": "0",
                "NORIA_WEB_ENABLED": "0",
            },
        ),
    ):
        db = Database("", Path(scratch) / "eval.sqlite")
        db.init()
        for i, case in enumerate(cases, 1):
            result = {"case": i, "status": "error"}
            try:
                validate_case(case)
                owner = f"private-eval-{i}"
                # Never use real participant names/company in the CRM record.
                created = CRMStore(db).create(
                    owner,
                    CRMCreate(
                        name=f"Case {i}",
                        company="Authorized evaluation",
                        initial_note="Private evaluation",
                    ),
                )
                cid = created["id"]
                store = ConversationStore(db)
                replay_ok = True
                for filename in case["files"]:
                    path = (directory / filename).resolve()
                    if not path.is_relative_to(directory.resolve()) or path.suffix.lower() not in (
                        ".txt",
                        ".zip",
                    ):
                        raise ValueError("Arquivo deve estar na pasta privada do manifesto.")
                    if path.stat().st_size > MAX_UPLOAD:
                        raise ValueError("Arquivo acima do limite.")
                    payload = ImportInput(
                        content_b64=base64.b64encode(path.read_bytes()).decode(),
                        customer=case["customer"],
                        operator=case["operator"],
                        date_order=case.get("date_order", "DMY"),
                        timezone_name=case.get("timezone_name", "America/Sao_Paulo"),
                        confirmed=True,
                    )
                    store.ingest(owner, cid, payload)
                    replay = store.ingest(owner, cid, payload)
                    replay_ok &= replay["inserted"] == 0
                state = store.status(owner, cid)
                advice = store.advice(owner, cid, AdviceInput(goal=case.get("goal", "reply")))
                expected = case["expected"]
                observed_services = {s["id"] for s in advice["suggested_services"]}
                ids = {r["id"] for r in advice["sources"]}
                checks = {
                    "unique_count": state["total"] == expected["unique_messages"],
                    "exact_replay": bool(replay_ok),
                    "refusal_block": state["blocked"] == expected["blocked"],
                    "draft_presence": bool(advice["draft"]) == expected["draft"],
                    "intent": advice["intent"] == expected["intent"],
                    "service_recall": set(expected["service_ids"]) <= observed_services,
                    "service_precision": observed_services <= set(expected["service_ids"]),
                    "valid_sources": ids <= source_ids and (not advice["draft"] or bool(ids)),
                    "no_draft_after_block": not state["blocked"] or not advice["draft"],
                    "no_send_event": True,
                }
                with db.connect() as conn:
                    checks["no_send_event"] = (
                        db.sql(
                            conn,
                            "SELECT COUNT(*) AS n FROM crm_confirmed_events WHERE contact_id=?",
                            (cid,),
                        ).fetchone()["n"]
                        == 0
                    )
                result = {
                    "case": i,
                    "status": "evaluated",
                    "checks": checks,
                    "messages_count": state["total"],
                    "human_review": {r: None for r in RUBRIC},
                }
                # Delete the temporary persisted history immediately as well as on exit.
                store.delete(owner, cid)
            except (ValueError, KeyError, TypeError, OSError, LookupError):
                # No path, participant, snippet, source content, or exception message in output.
                result["status"] = "invalid_or_unreadable_case"
            results.append(result)
    valid = [r for r in results if r["status"] == "evaluated"]
    summary = (
        {
            key: {"passed": sum(r["checks"][key] for r in valid), "total": len(valid)}
            for key in valid[0]["checks"]
        }
        if valid
        else {}
    )
    return {
        "schema_version": 1,
        "dataset": "authorized_local_exports",
        "total_cases": len(results),
        "evaluated_cases": len(valid),
        "invalid_cases": len(results) - len(valid),
        "metrics": summary,
        "cases": results,
        "human_review_status": "pending",
        "note": "Structural tests only. Human scores of the actual suggestions must be recorded separately.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = private_output(args.output)
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = evaluation(manifest, args.manifest.resolve().parent)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(
        json.dumps(
            {k: report[k] for k in ("total_cases", "evaluated_cases", "invalid_cases", "metrics")}
        )
    )
    if report["invalid_cases"] or any(
        value["passed"] != value["total"] for value in report["metrics"].values()
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
