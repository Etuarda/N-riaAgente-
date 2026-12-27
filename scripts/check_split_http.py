"""Check the real split API/RAG path using synthetic fixtures only."""

import argparse
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase", choices=("up", "down"), default="up")
    p.add_argument("--expect-pgvector", action="store_true")
    p.add_argument("--api-port", type=int, default=8000)
    args = p.parse_args()
    assert os.getenv("NORIA_CI_DISPOSABLE") == "1", "Disallowed against nonfixture instances."
    token = os.environ["NORIA_API_TOKEN"]
    base = f"http://127.0.0.1:{args.api_port}"

    def request(path, method="GET", body=None, expected=200, authenticated=True, headers=None):
        h = {"Origin": "http://127.0.0.1:4173", "Content-Type": "application/json"}
        if authenticated:
            h["Authorization"] = "Bearer " + token
        h.update(headers or {})
        req = Request(
            base + path,
            method=method,
            headers=h,
            data=json.dumps(body).encode() if body is not None else None,
        )
        try:
            resp = urlopen(req, timeout=45)
        except HTTPError as error:
            resp = error
        with resp:
            assert resp.status == expected, (method, path, resp.status)
            raw = resp.read()
            return (
                json.loads(raw)
                if raw and resp.headers.get("content-type", "").startswith("application/json")
                else raw,
                resp.headers,
            )

    health, _ = request("/api/health", authenticated=False)
    assert health["rag"] == "remote"
    request("/api/crm/contacts", expected=401, authenticated=False)
    for method in ("PUT", "DELETE"):
        _, headers = request(
            "/api/brands/x",
            method="OPTIONS",
            authenticated=False,
            headers={
                "Access-Control-Request-Method": method,
                "Access-Control-Request-Headers": "Authorization,Content-Type",
            },
        )
        assert headers["Access-Control-Allow-Origin"] == "http://127.0.0.1:4173"
        assert method in headers["Access-Control-Allow-Methods"]
    _, denied = request(
        "/api/brands",
        method="OPTIONS",
        authenticated=False,
        expected=400,
        headers={"Origin": "https://untrusted.example", "Access-Control-Request-Method": "GET"},
    )
    assert not denied.get("Access-Control-Allow-Origin")
    print("PASS CORS preflight GET/PUT/DELETE + disallowed origin + token auth")
    ready, _ = request("/api/readiness")
    assert ready["knowledge_ready"] and not ready["llm_enabled"]
    if args.phase == "up":
        assert ready["rag"]["connected"] and set(ready["rag"]["collections"]) == {
            "sales",
            "branding",
            "specialists",
        }
        if args.expect_pgvector:
            assert ready["retrieval_mode"] == "remote_hybrid"
            assert all(
                c["semantic"] and c["pgvector"] for c in ready["rag"]["collections"].values()
            )
    else:
        assert ready["retrieval_mode"] == "lexical_rag_unavailable"
    for collection, question in (
        ("sales", "prospecção e qualificação"),
        ("branding", "posicionamento marca"),
        ("specialists", "tráfego pago anúncios"),
    ):
        cards, _ = request("/api/knowledge?" + urlencode({"q": question, "collection": collection}))
        assert cards, collection
        modes = {x["retrieval_mode"] for x in cards}
        if args.phase == "up":
            assert all(m.startswith("remote_topic_fused_") for m in modes), modes
            if args.expect_pgvector:
                assert all("pgvector_e5" in m for m in modes), modes
        else:
            assert all(m.endswith("_rag_unavailable") for m in modes), modes
        print(f"PASS {collection}: {sorted(modes)}")
    chat, _ = request(
        "/api/assistant/chat", method="POST", body={"question": "Cliente achou caro o site."}
    )
    assert chat["draft"] and chat["sources"]
    print("PASS controlled chat with citations without Ollama")
    if args.phase == "up":
        brand, _ = request(
            "/api/brands",
            method="POST",
            body={"name": "Split Fixture", "objective": "Melhorar posicionamento"},
        )
        bid = brand["id"]
        edited, _ = request(
            "/api/brands/" + bid,
            method="PUT",
            body={"name": "Split Fixture Updated", "objective": "Diagnóstico"},
        )
        assert edited["name"] == "Split Fixture Updated"
        request("/api/brands/" + bid, method="DELETE")
        request("/api/brands/" + bid, expected=404)
        print("PASS brand CRUD through split API")


if __name__ == "__main__":
    main()
