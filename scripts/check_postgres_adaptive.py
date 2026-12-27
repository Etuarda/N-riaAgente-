"""Offline PostgreSQL contract smoke for a dedicated, empty CI database only."""

import os
import base64
from concurrent.futures import ThreadPoolExecutor
from app.conversation import ConversationStore, ImportInput
from datetime import datetime, timezone, timedelta
from app.storage import Database
from app.crm import CRMStore, CRMCreate, CRMEvent
from app.discovery import DiscoveryStore, DiscoveryInput
from app.adaptive import AdaptiveInput, execute, metrics


def main():
    url = os.environ["NORIA_TEST_DATABASE_URL"]
    os.environ["NORIA_SEED_REFERENCE"] = "0"
    db = Database(url)
    db.init()
    db.init()
    ds = db.ingest(
        "Fixture",
        ["name", "segment"],
        [{"name": "Synthetic", "segment": "A"}],
        {"name": "name", "segment": "segment"},
        "CI fixture",
        owner_id="ci",
    )
    q = AdaptiveInput(query="Count", dataset_id=ds["id"], operation="count", segment="A")
    assert execute(db, "ci", q)["total"] == 1
    try:
        execute(db, "foreign", q)
    except LookupError:
        pass
    else:
        raise AssertionError("Workspace isolation failed")
    store = CRMStore(db)
    c = store.create(
        "ci", CRMCreate(name="Synthetic", company="CI fixture", initial_note="Recorded interaction")
    )
    snapshot, _ = DiscoveryStore(db).save(
        "ci", "crm", c["id"], c["id"], DiscoveryInput(objective="Organizar atendimento")
    )
    assert snapshot.revision == 1
    t = datetime.now(timezone.utc)
    e = CRMEvent(
        stage="contatado",
        note="Synthetic sent",
        channel="whatsapp",
        event_type="sent_confirmed",
        occurred_at=t - timedelta(minutes=5),
        idempotency_key="ci-send",
    )
    store.event("ci", c["id"], e)
    store.event("ci", c["id"], e)
    r = metrics(db, "ci", t - timedelta(days=1), t)
    assert r["channels"][0]["sent_contacts"] == 1
    assert metrics(db, "foreign", t - timedelta(days=1), t)["no_confirmed_sends"]
    export = "01/12/2026 09:00 - Operador Fixture: Olá\n01/12/2026 09:01 - Cliente Fixture: Tenho interesse em tráfego pago.\n"
    memory = ConversationStore(db)
    payload = ImportInput(
        content_b64=base64.b64encode(export.encode()).decode(),
        customer="Cliente Fixture",
        operator="Operador Fixture",
        confirmed=True,
    )
    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(lambda _: memory.ingest("ci", c["id"], payload), range(4)))
    assert sorted(r["inserted"] for r in outcomes) == [0, 0, 0, 2]
    assert memory.ingest("ci", c["id"], payload)["inserted"] == 0
    assert memory.status("ci", c["id"])["total"] == 2
    try:
        memory.status("foreign", c["id"])
    except LookupError:
        pass
    else:
        raise AssertionError("Conversation isolation failed")
    with db.connect() as conn:
        extension = db.sql(conn, "CREATE EXTENSION IF NOT EXISTS vector")
        assert extension is not None
        assert db.sql(conn, "SELECT extversion FROM pg_extension WHERE extname='vector'").fetchone()
        # Exercise the actual pgvector type/operator, not just the container tag.
        distance = db.sql(conn, "SELECT '[1,0]'::vector <=> '[1,0]'::vector AS d").fetchone()["d"]
        assert distance == 0
    assert memory.delete("ci", c["id"])["total"] == 0
    print("PostgreSQL contract smoke passed: concurrent imports, isolation, pgvector and deletion")


if __name__ == "__main__":
    main()
