"""Synthetic contract cases. No customer data or claimed independent holdout."""

import json
import os
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import main
from app.storage import Database
from app.discovery import DiscoveryInput, analyze
from app import semantic


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.old = main.DB
        main.DB = Database("", Path(self.tmp.name) / "test.db")
        self.env = patch.dict(
            os.environ,
            {
                "NORIA_SEED_REFERENCE": "0",
                "NORIA_PUBLIC": "0",
                "NORIA_KNOWLEDGE_MODE": "lab",
                "NORIA_SEMANTIC_ENABLED": "0",
                "NORIA_LLM_ENABLED": "0",
                "NORIA_WORKSPACE_TOKENS_JSON": json.dumps(
                    {"a": "aaaaaaaaaaaaaaaa", "b": "bbbbbbbbbbbbbbbb"}
                ),
            },
        )
        self.env.start()
        self.client = TestClient(main.app)
        self.client.__enter__()
        self.a = {"Authorization": "Bearer aaaaaaaaaaaaaaaa"}
        self.b = {"Authorization": "Bearer bbbbbbbbbbbbbbbb"}

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        main.DB = self.old
        self.tmp.cleanup()

    def contact(self):
        res = self.client.post(
            "/api/crm/contacts",
            headers=self.a,
            json={
                "name": "Pessoa fixture",
                "company": "Negócio fixture",
                "initial_note": "Interação registrada",
            },
        )
        self.assertEqual(res.status_code, 200, res.text)
        return "/api/crm/contacts/" + res.json()["id"]

    def upload(self):
        r = self.client.post(
            "/api/datasets",
            headers=self.a,
            json={
                "content": "empresa;segmento;cidade;cnpj\nA;Serviços;Campina Grande;11222333000181\nB;Comércio;Campina Grande;11222333000181\nC;Comércio;Recife;123",
                "name": "Fixture",
                "mapping": {
                    "name": "empresa",
                    "segment": "segmento",
                    "city": "cidade",
                    "cnpj": "cnpj",
                },
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["id"]

    def test_unknown_and_scope(self):
        root = self.contact() + "/discovery"
        r = self.client.get(root, headers=self.a).json()
        self.assertEqual(r["coverage"], 0)
        self.assertEqual(r["stage"], "context")
        self.assertTrue(all(x["presence"] == "unknown" for x in r["inventory"]))
        self.assertEqual(self.client.get(root, headers=self.b).status_code, 404)
        self.assertEqual(self.client.post(root, headers=self.b, json={}).status_code, 404)

    def test_inventory_revision_and_adaptive(self):
        root = self.contact() + "/discovery"
        payload = {
            "objective": "Organizar atendimentos",
            "focus": "conversion",
            "assets": {
                "conversion": {
                    "presence": "present",
                    "adequacy": "problem",
                    "source": "client",
                    "captured_on": "2026-01-01",
                    "observation": "Relatou pedidos sem acompanhamento",
                }
            },
        }
        r = self.client.post(root, headers=self.a, json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["stage"], "problem")
        rev = r.json()["snapshot"]["revision"]
        payload.update(
            revision=rev,
            problem="Pedidos sem acompanhamento",
            impact="Equipe repete busca na planilha",
        )
        r = self.client.post(root, headers=self.a, json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["stage"], "need")
        self.assertEqual(self.client.post(root, headers=self.a, json=payload).status_code, 422)
        payload.update(
            revision=2, desired_change="Organizar retornos", readiness="ready", confirmed=True
        )
        r = self.client.post(root, headers=self.a, json=payload).json()
        self.assertEqual(r["recommendations"][0]["service_id"], "CD-02")
        self.assertTrue(r["draft"])
        self.assertFalse(r["delivery"]["sent"])
        self.assertTrue(r["sources"][0]["references"])
        self.assertEqual(self.client.get(root, headers=self.a).json()["snapshot"]["revision"], 3)

    def test_adequate_or_unknown_never_replacement(self):
        for presence, adequacy, expected in [
            ("present", "adequate", False),
            ("present", "unknown", False),
            ("not_applicable", "unknown", False),
            ("absent", "unknown", True),
            ("partial", "problem", True),
        ]:
            with self.subTest(presence=presence, adequacy=adequacy):
                p = DiscoveryInput.model_validate(
                    {
                        "objective": "Melhorar comunicação",
                        "focus": "website",
                        "problem": "Dificuldade relatada",
                        "impact": "Não medido",
                        "desired_change": "Melhorar acesso",
                        "readiness": "ready",
                        "confirmed": True,
                        "assets": {
                            "website": {
                                "presence": presence,
                                "adequacy": adequacy,
                                "observation": "Declaração fixture",
                                "captured_on": "2026-01-01",
                            }
                        },
                    }
                )
                self.assertEqual(bool(analyze(p)["recommendations"]), expected)

    def test_validation_and_accounting(self):
        root = self.contact() + "/discovery"
        for data in (
            {"assets": {"website": {"presence": "absent"}}},
            {
                "assets": {
                    "website": {
                        "presence": "present",
                        "adequacy": "problem",
                        "source": "url_reference",
                        "observation": "URL",
                        "captured_on": "2026-01-01",
                    }
                }
            },
            {"confirmed": True},
            {"assets": {"other": {}}},
        ):
            with self.subTest(data=data):
                self.assertEqual(self.client.post(root, headers=self.a, json=data).status_code, 422)
        r = self.client.post(
            root,
            headers=self.a,
            json={"accounting_interest": "requested", "readiness": "not_ready"},
        ).json()
        self.assertIn("indisponível", r["accounting"])
        self.assertFalse(r["draft"])

    def test_refusal_persists_and_approval(self):
        root = self.contact()
        r = self.client.post(
            root + "/discovery",
            headers=self.a,
            json={"problem": "Cliente pediu para não entrar mais em contato."},
        ).json()
        self.assertEqual(r["status"], "blocked")
        self.assertFalse(r["draft"])
        self.assertTrue(self.client.get(root + "/state", headers=self.a).json()["blocked"])
        with (
            patch.dict(os.environ, {"NORIA_KNOWLEDGE_MODE": "pilot"}),
            patch("app.governance.DATA", Path(self.tmp.name)),
        ):
            r = self.client.get(self.contact() + "/discovery", headers=self.a).json()
            self.assertEqual(r["status"], "approval_required")
            self.assertFalse(r["draft"])
            self.assertEqual(self.client.get("/api/readiness", headers=self.a).status_code, 503)

    def test_manifest_and_records(self):
        did = self.upload()
        r = self.client.get(f"/api/datasets/{did}/manifest", headers=self.a).json()
        self.assertEqual(r["valid_cnpj_count"], 2)
        self.assertEqual(r["invalid_cnpj_count"], 1)
        self.assertEqual(r["duplicate_cnpj_rows"], 1)
        payload = {
            "query": "Contagem",
            "operation": "count",
            "dataset_id": did,
            "segment": "Comércio",
            "city": "Recife",
        }
        r = self.client.post("/api/assistant/adaptive", headers=self.a, json=payload).json()
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["items"], [])
        self.assertEqual(
            self.client.post("/api/assistant/adaptive", headers=self.b, json=payload).status_code,
            404,
        )
        r = self.client.post(
            "/api/assistant/adaptive",
            headers=self.a,
            json={"query": "Quantas empresas de Recife", "dataset_id": did},
        ).json()
        self.assertEqual(r["plan"]["status"], "needs_clarification")

    def test_reimport_hold(self):
        did = self.upload()
        root = f"/api/datasets/{did}/records/r000001"
        r = self.client.post(
            root + "/discovery",
            headers=self.a,
            json={"problem": "Cliente pediu para não entrar mais em contato."},
        )
        self.assertEqual(r.status_code, 200, r.text)
        new = self.upload()
        r = self.client.get(f"/api/datasets/{new}/records/r000001/discovery", headers=self.a).json()
        self.assertEqual(r["status"], "blocked")
        self.assertFalse(r["draft"])

    def test_confirmed_events_idempotency_and_metrics(self):
        root = self.contact()
        now = datetime.now(timezone.utc)
        payload = {
            "stage": "contatado",
            "note": "Fixture confirmada",
            "channel": "whatsapp",
            "event_type": "sent_confirmed",
            "occurred_at": (now - timedelta(hours=2)).isoformat(),
            "idempotency_key": "sent-01",
        }
        for _ in range(2):
            r = self.client.post(root + "/events", headers=self.a, json=payload)
            self.assertEqual(r.status_code, 200, r.text)
        r = self.client.post(
            root + "/events", headers=self.a, json={**payload, "note": "Outro conteúdo"}
        )
        self.assertEqual(r.status_code, 422)
        response = {
            **payload,
            "event_type": "response_confirmed",
            "occurred_at": (now - timedelta(hours=1)).isoformat(),
            "idempotency_key": "response-01",
        }
        self.assertEqual(
            self.client.post(root + "/events", headers=self.a, json=response).status_code, 200
        )
        query = {
            "query": "Métricas",
            "operation": "analytics",
            "start": (now - timedelta(days=1)).isoformat(),
            "end": now.isoformat(),
        }
        r = self.client.post("/api/assistant/adaptive", headers=self.a, json=query).json()[
            "metrics"
        ]
        self.assertEqual(r["channels"][0]["sent_contacts"], 1)
        self.assertEqual(r["channels"][0]["response_rate"], 1)
        self.assertTrue(
            self.client.post("/api/assistant/adaptive", headers=self.b, json=query).json()[
                "metrics"
            ]["no_confirmed_sends"]
        )

    def test_incremental_embedding_cache(self):
        import numpy as np

        folder = Path(self.tmp.name)
        corpus = folder / "corpus.jsonl"
        index = folder / "vectors.npz"
        manifest = folder / "manifest.json"

        def write(ids):
            corpus.write_text(
                "\n".join(
                    json.dumps({"chunk_id": i, "title": i, "principle": "fixture"}) for i in ids
                )
            )

        def fake(texts, kind):
            vectors = np.zeros((len(texts), semantic.DIM), dtype=np.float32)
            vectors[:, 0] = 1
            return vectors

        with (
            patch.object(semantic, "corpus_path", return_value=corpus),
            patch.object(semantic, "index_paths", return_value=(index, manifest)),
            patch.object(semantic, "embed", side_effect=fake) as model,
        ):
            write(["a", "b"])
            semantic.build_local_index("sales")
            write(["b", "c"])
            semantic.build_local_index("sales")
            self.assertEqual(len(model.call_args.args[0]), 1)
            with np.load(index, allow_pickle=False) as f:
                self.assertEqual(f["ids"].tolist(), ["b", "c"])

    def test_sqlite_backup_restore_retains_hold_and_snapshot(self):
        import sqlite3

        did = self.upload()
        root = f"/api/datasets/{did}/records/r000001/discovery"
        r = self.client.post(
            root, headers=self.a, json={"problem": "Cliente pediu para não entrar mais em contato."}
        )
        self.assertEqual(r.status_code, 200, r.text)
        restore = Path(self.tmp.name) / "restore.db"
        with sqlite3.connect(restore) as target:
            with main.DB.connect() as source:
                source.backup(target)
        copied = Database("", restore)
        copied.init()
        from app.crm import CRMStore
        from app.discovery import DiscoveryStore

        self.assertTrue(CRMStore(copied).source_blocked("a", did, "r000001"))
        p, _ = DiscoveryStore(copied).get("a", "record", did, "r000001")
        self.assertEqual(p.revision, 1)
        self.assertEqual(copied.dataset(did, "a")["rows_count"], 3)
