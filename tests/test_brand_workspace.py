"""Project lifecycle: real storage, scope, confirmed decisions, trends and chat."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
import base64

from fastapi.testclient import TestClient
from app import main
from app.storage import Database


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.old = main.DB
        main.DB = Database("", Path(self.tmp.name) / "workspace.sqlite")
        self.env = patch.dict(
            "os.environ",
            {
                "NORIA_SEED_REFERENCE": "0",
                "NORIA_LLM_ENABLED": "0",
                "NORIA_WORKSPACE_TOKENS_JSON": '{"a":"aaaaaaaaaaaaaaaa","b":"bbbbbbbbbbbbbbbb"}',
            },
        )
        self.env.start()
        self.client = TestClient(main.app)
        self.client.__enter__()
        self.a = {"Authorization": "Bearer aaaaaaaaaaaaaaaa"}
        self.b = {"Authorization": "Bearer bbbbbbbbbbbbbbbb"}

    def tearDown(self):
        self.client.__exit__(None, None, None)
        main.DB = self.old
        self.env.stop()
        self.tmp.cleanup()

    def post(self, path, data, headers=None, code=200):
        r = self.client.post("/api" + path, json=data, headers=headers or self.a)
        self.assertEqual(r.status_code, code, r.text)
        return r.json()

    def brand(self, **data):
        return self.post(
            "/brands", {"name": "Marca sintética", "objective": "Mais pedidos de orçamento", **data}
        )["id"]

    def get(self, path, headers=None, code=200):
        r = self.client.get("/api" + path, headers=headers or self.a)
        self.assertEqual(r.status_code, code, r.text)
        return r.json()

    def service(self, bid, **kw):
        return self.post(
            "/brands/" + bid + "/services",
            {
                "service_id": "MK-01",
                "presence": "partial",
                "need": "recommended",
                "stage": "not_discussed",
                "observation": "O cliente confirmou conteúdo irregular.",
                "source": "Reunião sintética",
                "reason": "Cliente deseja organizar divulgação",
                "next_action": "",
                "observed_on": str(date.today()),
                "confirmed": True,
                "revision": 0,
                **kw,
            },
        )

    def test_R83_links_reuse_isolation_and_legacy(self):
        d = main.DB.ingest(
            "Fixture",
            ["name", "segment"],
            [{"name": "Studio fixture", "segment": "Arquitetura"}],
            {"name": "name", "segment": "segment"},
            "Fixture",
            owner_id="a",
        )
        rid = main.DB.list_rows(d["id"])["items"][0]["record_id"]
        p = {"dataset_id": d["id"], "record_id": rid, "objective": "Avaliar comunicação"}
        first = self.post("/brands/from-origin", p)
        self.assertTrue(first["created"])
        self.assertEqual(self.post("/brands/from-origin", p)["id"], first["id"])
        self.post("/brands/from-origin", p, self.b, 404)
        bid = first["id"]
        view = self.get("/brands/" + bid + "/workspace")
        self.assertEqual(view["segment"], "Arquitetura")
        self.assertEqual(view["indicators"]["coverage"], 0)
        self.get("/brands/" + bid + "/workspace", self.b, 404)
        foreign = self.brand()
        r = self.client.put(
            "/api/brands/" + foreign + "/record",
            headers=self.b,
            json={"dataset_id": d["id"], "record_id": rid},
        )
        self.assertEqual(r.status_code, 404)
        main.DB.init()
        self.assertEqual(self.get("/brands/" + bid + "/workspace")["record"]["record_id"], rid)

    def test_R84_opportunities_independent_and_confirmed(self):
        bid = self.brand()
        view = self.service(bid)
        self.assertEqual(view["indicators"]["unexplored"], 1)
        self.assertEqual(view["indicators"]["coverage"], 1)
        self.assertIsNone(view["indicators"]["win_rate"])
        p = {
            "service_id": "MK-01",
            "presence": "partial",
            "need": "recommended",
            "stage": "won",
            "observation": "Contrato confirmado",
            "source": "Contrato fixture",
            "reason": "Escopo confirmado",
            "observed_on": str(date.today()),
            "confirmed": True,
            "revision": 1,
        }
        self.post("/brands/" + bid + "/services", p, code=422)
        self.post("/brands/" + bid + "/services", {**p, "scope_confirmed": True})
        self.post("/brands/" + bid + "/services", {**p, "scope_confirmed": True}, code=422)
        self.service(
            bid,
            service_id="PD-01",
            presence="present",
            need="adequate",
            stage="lost",
            reason="Oferta recusada",
        )
        # No invented success from presence; actual decisions drive the rate.
        view = self.get("/brands/" + bid + "/workspace")
        self.assertEqual(view["indicators"]["win_rate"], 0.5)
        self.assertEqual(len(view["history"]), 3)
        self.assertEqual(self.get("/brand-dashboard")["stages"]["won"], 1)
        self.assertEqual(self.get("/brand-dashboard", self.b)["brands"], 0)
        self.assertEqual(
            self.post("/brands/" + bid + "/services", {**p, "scope_confirmed": True}, self.b, 404)[
                "detail"
            ],
            "Marca, evidência ou análise não encontrada.",
        )

    def test_R85_metrics_materials_repeated_period_and_chat(self):
        bid = self.brand()
        self.service(bid)
        path = "/brands/" + bid
        base = {
            "service_id": "MK-01",
            "metric": "leads",
            "source": "Relatório fixture",
            "confirmed": True,
        }
        self.post(path + "/metrics", {**base, "period": "2025-11", "value": 10, "target": 12})
        self.post(path + "/metrics", {**base, "period": "2025-12", "value": 18, "target": 15})
        view = self.post(
            path + "/metrics", {**base, "period": "2025-12", "value": 20, "target": 15}
        )
        self.assertEqual(len(view["metrics"]), 2)
        self.assertEqual(view["metrics"][-1]["delta"], 10)
        self.assertTrue(view["metrics"][-1]["target_met"])
        p = {
            "service_id": "MK-01",
            "month": "2025-12",
            "title": "Calendário de conteúdo",
            "material": "Texto autoral de planejamento fixture",
            "status": "planned",
            "confirmed": True,
        }
        view = self.post(path + "/plans", p)
        p["item_id"] = view["plans"][0]["item_id"]
        self.post(path + "/plans", {**p, "status": "delivered"}, code=422)
        view = self.post(
            path + "/plans", {**p, "status": "delivered", "result": "Entrega aprovada no fixture"}
        )
        self.assertEqual(view["indicators"]["delivered"], 1)
        self.assertEqual(len(view["plans"]), 1)
        r = self.post(
            path + "/chat", {"question": "Quais métricas da marca?", "llm_consent": False}
        )
        self.assertIn("20 contatos", r["answer"])
        self.assertEqual(r["brand_context"]["brand_id"], bid)
        self.assertEqual(len(self.get(path + "/chat")), 1)
        r = self.post(path + "/chat", {"question": "planejamento mensal", "llm_consent": False})
        self.assertIn("Calendário de conteúdo", r["answer"])
        self.get(path + "/chat", self.b, 404)
        self.post(path + "/chat", {"question": "diagnóstico", "crm_contact_id": "other"}, code=422)
        self.assertEqual(len(self.get(path + "/chat")), 2)
        self.client.delete("/api" + path + "/chat", headers=self.a)
        self.assertEqual(self.get(path + "/chat"), [])
        self.client.delete("/api" + path, headers=self.a)
        self.get(path + "/workspace", code=404)
        with main.DB.connect() as conn:
            self.assertEqual(
                main.DB.sql(
                    conn,
                    "SELECT COUNT(*) AS n FROM brand_workspace_events WHERE brand_id=?",
                    (bid,),
                ).fetchone()["n"],
                0,
            )

    def test_R87_linked_whatsapp_dedup_scope_and_delete(self):
        contact = self.post(
            "/crm/contacts",
            {
                "name": "Cliente fixture",
                "company": "Empresa fixture",
                "segment": "Arquitetura",
                "initial_note": "Contato sintético confirmado",
            },
        )
        cid = contact["id"]
        bid = self.post(
            "/brands/from-origin", {"crm_contact_id": cid, "objective": "Organizar captação"}
        )["id"]
        self.assertEqual(
            self.post(
                "/brands/from-origin", {"crm_contact_id": cid, "objective": "Organizar captação"}
            )["id"],
            bid,
        )
        export = "01/12/2026 09:00 - Operador Fixture: Olá\n01/12/2026 09:01 - Cliente Fixture: O site não dá retorno.\n"
        data = {
            "content_b64": base64.b64encode(export.encode()).decode(),
            "customer": "Cliente Fixture",
            "operator": "Operador Fixture",
            "confirmed": True,
        }
        self.assertEqual(
            self.post("/crm/contacts/" + cid + "/conversation/import", data)["inserted"], 2
        )
        self.assertEqual(
            self.post("/crm/contacts/" + cid + "/conversation/import", data)["inserted"], 0
        )
        response = self.post(
            "/brands/" + bid + "/chat", {"question": "O que respondo?", "llm_consent": False}
        )
        self.assertEqual(response["crm_contact_id"], cid)
        self.assertEqual(response["intent"], "results")
        self.assertIn("portfólio", response["draft"].lower())
        history = self.get("/brands/" + bid + "/chat")
        self.assertFalse(history[0]["response"].get("evidence"))
        self.assertEqual(history[0]["response"]["draft"], "")
        self.get("/brands/" + bid + "/chat", self.b, 404)
        suggestion = self.get("/brands/" + bid + "/plan-draft?service_id=PD-03&month=2027-01")
        self.assertIn("headline", suggestion["material"])
        self.assertTrue(suggestion["sources"])
        self.assertEqual(self.get("/brands/" + bid + "/workspace")["plans"], [])
        self.post("/crm/contacts/" + cid + "/conversation/delete", {"confirmed": True})
        self.assertEqual(self.get("/brands/" + bid + "/chat"), [])

    def test_R86_feedback_focus_and_new_subject(self):
        history = []
        for q in [
            "Crie uma abordagem consultiva para oferecer automação de agendamentos a uma psicóloga.",
            "contorno site caro",
            "diagnostico pra um arquiteto",
            "mais voltado as redes sociais so que site",
        ]:
            r = self.post(
                "/assistant/chat", {"question": q, "history": history, "llm_consent": False}
            )
            history.append(q)
        self.assertEqual(r["intent"], "discovery")
        self.assertEqual(r["context_used"]["sector"], "architecture")
        self.assertEqual(r["context_used"]["service"], "Criativos e conteúdo visual")
        self.assertIn("portfólio", r["draft"])
        self.assertIn("redes sociais", r["draft"])
