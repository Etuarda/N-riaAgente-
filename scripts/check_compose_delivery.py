"""Synthetic-only deployment smoke. Never point this at a production instance."""

import argparse
import base64
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

URL = "http://127.0.0.1:8000"
OWNER = "ci-workspace-a"
OTHER = "ci-workspace-b"
EXPORT = (
    "01/12/2026 09:00 - Operator Fixture: Olá\n"
    "01/12/2026 09:01 - Customer Fixture: Tenho interesse em tráfego pago.\n"
    "01/12/2026 09:02 - Customer Fixture: Acho caro.\n"
)


def request(path, token=None, payload=None, expected=200):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(
        URL + path,
        data=json.dumps(payload).encode() if payload is not None else None,
        headers=headers,
    )
    try:
        response = urlopen(req, timeout=30)
    except HTTPError as exc:
        response = exc
    with response:
        assert response.status == expected, f"HTTP {response.status}, expected {expected}: {path}"
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("seed", "verify", "pilot-approved", "pilot-unapproved"))
    parser.add_argument("--state", required=True, type=Path)
    args = parser.parse_args()
    assert os.getenv("NORIA_CI_DISPOSABLE") == "1", "Disposable CI only."
    tokens = json.loads(os.environ["NORIA_WORKSPACE_TOKENS_JSON"])
    a, b = tokens[OWNER], tokens[OTHER]
    health = request("/api/health")
    assert health["database"] == "postgresql"
    assert health["workspace_mode"] == "token_isolated"
    request("/api/crm/contacts", expected=401)
    readiness = request(
        "/api/readiness", a, expected=503 if args.phase == "pilot-unapproved" else 200
    )
    if args.phase == "seed":
        assert readiness["status"] == "ready"
        contact = request(
            "/api/crm/contacts",
            a,
            {
                "name": "CI Customer Fixture",
                "company": "CI Company Fixture",
                "initial_note": "Synthetic CI deployment only",
            },
        )
        cid = contact["id"]
        root = f"/api/crm/contacts/{cid}/conversation"
        payload = {
            "content_b64": base64.b64encode(EXPORT.encode()).decode(),
            "customer": "Customer Fixture",
            "operator": "Operator Fixture",
            "confirmed": True,
        }
        assert request(root + "/import", a, payload)["inserted"] == 3
        assert request(root + "/import", a, payload)["inserted"] == 0
        assert request(root + "/advice", a, {})["draft"]
        brand = request(
            "/api/brands/from-origin",
            a,
            {"crm_contact_id": cid, "objective": "Synthetic CI lifecycle"},
        )
        bid = brand["id"]
        project = f"/api/brands/{bid}"
        request(
            project + "/metrics",
            a,
            {
                "service_id": "PD-01",
                "metric": "leads",
                "period": "2025-12",
                "value": 12,
                "target": 15,
                "source": "Fixture",
                "confirmed": True,
            },
        )
        request(
            project + "/plans",
            a,
            {
                "service_id": "PD-01",
                "month": "2025-12",
                "title": "Fixture plan",
                "material": "Synthetic site content",
                "confirmed": True,
            },
        )
        args.state.write_text(json.dumps({"contact_id": cid, "brand_id": bid}), encoding="utf-8")
    else:
        fixture = json.loads(args.state.read_text(encoding="utf-8"))
        cid, bid = fixture["contact_id"], fixture["brand_id"]
        project = f"/api/brands/{bid}"
        root = f"/api/crm/contacts/{cid}/conversation"
        if args.phase == "pilot-unapproved":
            assert readiness["status"] == "degraded"
            assert not readiness["knowledge_ready"]
            assert not request(root + "/advice", a, {})["draft"]
            request("/api/assistant/chat", a, {"question": "Olá"}, expected=503)
        elif args.phase == "pilot-approved":
            assert readiness["status"] == "ready"
            assert readiness["knowledge_ready"]
            advice = request(root + "/advice", a, {})
            assert advice["draft"] and advice["sources"]
            chat = request("/api/assistant/chat", a, {"question": "Cliente achou caro o site."})
            assert chat["draft"] and chat["sources"]
    assert request(root, a)["total"] == 3
    assert len(request(root + "/messages", a)) == 3
    request(root, b, expected=404)
    view = request(project + "/workspace", a)
    assert view["metrics"][0]["value"] == 12
    assert view["plans"][0]["material"] == "Synthetic site content"
    request(project + "/workspace", b, expected=404)
    print(f"PASS Compose deployment {args.phase}: PostgreSQL/auth/isolation/persistence/readiness")


if __name__ == "__main__":
    main()
