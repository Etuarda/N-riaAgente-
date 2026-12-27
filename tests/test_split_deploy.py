"""Privacy, versioning, validation and failover contracts (synthetic fixtures)."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app import main, rag_client, rag_service
from app.collections import COLLECTIONS
from app.governance import approved_ids
from app.rag_contract import SearchRequest, fingerprint, topics_for
from app.retrieval import Knowledge

TOKEN = "fixture-rag-token-unique-0123456789"
ENV = {
    "NORIA_RAG_URL": "https://rag.example",
    "NORIA_RAG_TOKEN": TOKEN,
    "NORIA_SEMANTIC_ENABLED": "0",
}


class SplitDeployTests(unittest.TestCase):
    def setUp(self):
        rag_client.pause(0)
        self.addCleanup(rag_client.pause, 0)

    def bridge(self, tamper=None, seen=None):
        """Real service contract minus sockets; the integration script separately uses real HTTP."""
        service = TestClient(rag_service.app)
        original = httpx.Client

        def handler(request):
            if seen is not None:
                seen.append(request.content)
            with patch.dict(os.environ, {"NORIA_RAG_URL": ""}):
                response = service.request(
                    request.method,
                    request.url.path,
                    content=request.content,
                    headers=request.headers,
                )
            data = response.json()
            return httpx.Response(response.status_code, json=tamper(data) if tamper else data)

        return patch.object(
            rag_client.httpx,
            "Client",
            lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
        )

    def test_all_collections_and_private_projection(self):
        for collection, q in (
            ("sales", "preço e objeção"),
            ("branding", "posicionamento de marca"),
            ("specialists", "tráfego pago e anúncios"),
        ):
            seen = []
            private = "CLIENTE PRIVADO 123456789 EXEMPLO"
            with patch.dict(os.environ, ENV), self.bridge(seen=seen):
                cards = Knowledge(collection).search(q + " " + private, k=5)
                self.assertTrue(cards)
                self.assertTrue(
                    all(c["retrieval_mode"].startswith("remote_topic_fused_") for c in cards)
                )
            data = json.loads(seen[0])
            self.assertEqual(data["collection"], collection)
            self.assertEqual(data["topics"], topics_for(q + " " + private))
            self.assertNotIn(private, str(seen))
            self.assertEqual(set(data), {"collection", "topics", "k", "strategy"})

    def test_raw_text_extra_and_unknown_topics_rejected(self):
        env = {"NORIA_RAG_TOKEN": TOKEN, "NORIA_RAG_URL": "", "NORIA_SEMANTIC_ENABLED": "0"}
        with patch.dict(os.environ, env), TestClient(rag_service.app) as c:
            payload = {"collection": "sales", "topics": ["prospeccao"], "k": 5}
            h = {"Authorization": "Bearer " + TOKEN}
            self.assertEqual(c.post("/search", json=payload).status_code, 401)
            for bad in [
                {**payload, "query": "PRIVATE"},
                {**payload, "topics": ["PRIVATE"]},
                {**payload, "collection": "unknown"},
                {**payload, "k": 21},
                {**payload, "topics": ["prospeccao", "prospeccao"]},
            ]:
                r = c.post("/search", headers=h, json=bad)
                self.assertEqual(r.status_code, 422)
                self.assertNotIn("PRIVATE", r.text)
            self.assertEqual(c.post("/search", headers=h, content=b"x" * 5000).status_code, 413)
            self.assertEqual(c.post("/search", headers=h, json=payload).status_code, 200)
            self.assertEqual(c.get("/ready").status_code, 401)
            self.assertEqual(
                set(c.get("/ready", headers=h).json()["collections"]), set(COLLECTIONS)
            )

    def test_wrong_id_collection_version_and_rank_rejected(self):
        for tamper in (
            lambda d: {**d, "fingerprint": "0" * 64},
            lambda d: {**d, "collection": "branding"},
            lambda d: {**d, "items": [{"chunk_id": "invented", "rank": 1}]},
            lambda d: {**d, "items": [d["items"][0], d["items"][0]]},
            lambda d: {**d, "items": [{"chunk_id": d["items"][0]["chunk_id"], "rank": 2}]},
            lambda d: {**d, "items": [{**d["items"][0], "text": "injected"}]},
        ):
            rag_client.pause(0)
            with patch.dict(os.environ, ENV), self.bridge(tamper=tamper):
                cards = Knowledge().search("prospecção e qualificação", k=5)
                self.assertTrue(cards)
                self.assertTrue(
                    all(c["retrieval_mode"].endswith("_rag_unavailable") for c in cards)
                )
                self.assertTrue(rag_client.cooling())

    def test_no_topic_no_network_and_circuit(self):
        with (
            patch.dict(os.environ, ENV),
            patch.object(
                rag_client.httpx, "Client", side_effect=httpx.ConnectError("offline")
            ) as client,
        ):
            Knowledge().search("ZXY QZX")
            self.assertEqual(client.call_count, 0)
            for _ in range(3):
                cards = Knowledge().search("preço")
                self.assertTrue(cards[0]["retrieval_mode"].endswith("_rag_unavailable"))
            self.assertEqual(client.call_count, 1)

    def test_approval_and_fingerprint_gate(self):
        before = fingerprint("sales")
        with TemporaryDirectory() as td, patch("app.governance.DATA", Path(td)):
            self.assertNotEqual(fingerprint("sales"), before)
            with patch.dict(os.environ, ENV), patch.object(rag_client.httpx, "Client") as client:
                self.assertIsNone(
                    rag_client.search(
                        SearchRequest(collection="sales", topics=["spin"], k=5),
                        approved_ids("sales"),
                    )
                )
                client.assert_not_called()
            with (
                patch.dict(os.environ, {**ENV, "NORIA_RAG_URL": ""}),
                TestClient(rag_service.app) as c,
            ):
                self.assertEqual(
                    c.get("/ready", headers={"Authorization": "Bearer " + TOKEN}).status_code, 503
                )
                self.assertEqual(
                    c.post(
                        "/search",
                        headers={"Authorization": "Bearer " + TOKEN},
                        json={"collection": "sales", "topics": ["spin"], "k": 2},
                    ).status_code,
                    503,
                )

    def test_configuration(self):
        for url in (
            "http://not-local.example",
            "https://u:p@rag.example",
            "https://rag.example/path",
            "https://x:bad",
        ):
            with patch.dict(os.environ, {**ENV, "NORIA_RAG_URL": url}):
                self.assertRaises(RuntimeError, rag_client.settings)
        for origin in (
            "*",
            "https://*.example",
            "http://site.example",
            "https://x/path",
            "https://u:p@x",
        ):
            with patch.dict(os.environ, {"NORIA_CORS_ORIGINS": origin}):
                self.assertRaises(RuntimeError, main.cors_origins)
        with patch.dict(
            os.environ, {"NORIA_CORS_ORIGINS": "https://front.example,http://127.0.0.1:4173"}
        ):
            self.assertEqual(len(main.cors_origins()), 2)


if __name__ == "__main__":
    unittest.main()
