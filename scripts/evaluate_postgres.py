"""Run with an actual PostgreSQL/pgvector server; only temporary isolated databases."""

import os, json, tempfile, pathlib
from app.config import ROOT, DEFAULT_DATASET
from app.storage import Database
from app.semantic import build_pg_index, rank
from fastapi.testclient import TestClient
from app import main


def run(uri):
    import psycopg

    os.environ["DATABASE_URL"] = uri
    count, dim = build_pg_index(uri)
    main.DB = Database(uri)
    with psycopg.connect(uri) as c:
        version = c.execute("SELECT version()").fetchone()[0]
        ext = c.execute("SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()[0]
    os.environ["NORIA_WORKSPACE_TOKENS_JSON"] = json.dumps(
        {
            "local": "fixture-local-12345678901234567890",
            "other": "fixture-other-12345678901234567890",
        }
    )
    loc = {"Authorization": "Bearer fixture-local-12345678901234567890"}
    other = {"Authorization": "Bearer fixture-other-12345678901234567890"}
    with TestClient(main.app) as client:
        s = client.get("/api/datasets/" + DEFAULT_DATASET + "/stats", headers=loc)
        assert s.status_code == 200 and s.json()["total"] == 5000, s.text
        assert (
            client.get("/api/datasets/" + DEFAULT_DATASET + "/stats", headers=other).status_code
            == 404
        )
        a = client.post(
            "/api/datasets",
            headers=other,
            json={
                "name": "fixture test only",
                "content": "empresa,segmento\nTeste,servicos",
                "mapping": {"name": "empresa", "segment": "segmento"},
            },
        )
        assert a.status_code == 201, a.text
        did = a.json()["id"]
        assert client.get("/api/datasets/" + did + "/records", headers=loc).status_code == 404
        assert client.get("/api/datasets/" + did + "/records", headers=other).json()["total"] == 1
        q = client.get("/api/knowledge", params={"q": "prospecção e qualificação"}, headers=loc)
        assert q.status_code == 200 and q.json()[0]["retrieval_mode"] == "hybrid_rrf_pgvector_e5", (
            q.text
        )
        experimental = client.get(
            "/api/knowledge",
            params={"q": "prospecção e como qualificar clientes", "strategy": "decomposed"},
            headers=loc,
        )
        assert experimental.status_code == 200 and experimental.json()[0][
            "retrieval_mode"
        ].startswith("decomposed_rerank_hybrid_rrf_pgvector"), experimental.text
    ranks, backend = rank("perguntas para descobrir necessidades", 5)
    local, _ = rank("perguntas para descobrir necessidades", 5, use_pg=False)
    assert backend == "pgvector_e5" and [x[0] for x in ranks] == [x[0] for x in local]
    out = {
        "database_version": version,
        "pgvector": ext,
        "indexed": count,
        "dimension": dim,
        "reference_records": 5000,
        "cross_workspace_access_denied": True,
        "csv_import_isolated": True,
        "pgvector_local_top5_equal": True,
        "api_hybrid_verified": True,
        "api_experimental_verified": True,
    }
    (ROOT / "docs" / "postgres_integration_v03.json").write_text(json.dumps(out, indent=2))
    print(out)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--url", required=True, help="URL de banco TEMPORÁRIO e VAZIO, nunca produção."
    )
    args = parser.parse_args()
    run(args.url)
