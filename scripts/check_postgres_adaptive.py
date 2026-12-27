"""Offline PostgreSQL contract smoke for a dedicated, empty CI database only."""

import os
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
    print("PostgreSQL contract smoke passed")


if __name__ == "__main__":
    main()
