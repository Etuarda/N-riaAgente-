"""Workspace-scoped persistence, immutable evidence revisions and reviewed handoff."""

import json
from uuid import uuid4
from ..storage import now
from .analysis import audit
from .models import MAX_EVIDENCE, MAX_PROJECTS, MAX_AUDITS


class BrandStore:
    def __init__(self, db):
        self.db = db

    def _brand(self, conn, owner, bid):
        r = self.db.sql(
            conn, "SELECT * FROM brands WHERE owner_id=? AND id=?", (owner, bid)
        ).fetchone()
        if not r:
            raise LookupError("Marca não encontrada.")
        item = dict(r)
        item.pop("owner_id")
        return item

    def _evidence(self, conn, owner, bid):
        self._brand(conn, owner, bid)
        return [
            dict(r)
            for r in self.db.sql(
                conn,
                "SELECT e.* FROM brand_evidence e JOIN brands b ON b.id=e.brand_id WHERE b.owner_id=? AND b.id=? ORDER BY e.created_at,e.id",
                (owner, bid),
            ).fetchall()
        ]

    def _audits(self, conn, owner, bid):
        self._brand(conn, owner, bid)
        rows = self.db.sql(
            conn,
            "SELECT a.* FROM brand_audits a JOIN brands b ON b.id=a.brand_id WHERE b.owner_id=? AND b.id=? ORDER BY a.created_at DESC,a.id",
            (owner, bid),
        ).fetchall()
        return [
            {
                **{k: v for k, v in dict(r).items() if k != "payload"},
                "result": json.loads(r["payload"]),
            }
            for r in rows
        ]

    def list(self, owner):
        with self.db.connect() as conn:
            return [
                {k: v for k, v in dict(r).items() if k != "owner_id"}
                for r in self.db.sql(
                    conn,
                    "SELECT * FROM brands WHERE owner_id=? ORDER BY updated_at DESC,id",
                    (owner,),
                ).fetchall()
            ]

    def create(self, owner, p):
        bid = str(uuid4())
        with self.db.connect() as conn:
            count = self.db.sql(
                conn, "SELECT COUNT(*) AS n FROM brands WHERE owner_id=?", (owner,)
            ).fetchone()["n"]
            if count >= MAX_PROJECTS:
                raise ValueError("Limite de projetos atingido.")
            self.db.sql(
                conn,
                "INSERT INTO brands(id,owner_id,name,objective,crm_contact_id,created_at,updated_at,revision) VALUES (?,?,?,?,?,?,?,0)",
                (bid, owner, p.name, p.objective, p.crm_contact_id, now(), now()),
            )
            return self._brand(conn, owner, bid)

    def detail(self, owner, bid):
        with self.db.connect() as conn:
            brand = self._brand(conn, owner, bid)
            return {
                **brand,
                "evidence": self._evidence(conn, owner, bid),
                "audits": self._audits(conn, owner, bid),
            }

    def update(self, owner, bid, p):
        with self.db.connect() as conn:
            self.db.sql(
                conn,
                "UPDATE brands SET updated_at=updated_at WHERE id=? AND owner_id=?",
                (bid, owner),
            )
            before = self._brand(conn, owner, bid)
            if p.crm_contact_id:
                contact = self.db.sql(
                    conn,
                    "SELECT source_dataset,source_record FROM crm_contacts WHERE owner_id=? AND id=?",
                    (owner, p.crm_contact_id),
                ).fetchone()
                if not contact:
                    raise LookupError("Contato não encontrado.")
                link = self.db.sql(
                    conn,
                    "SELECT dataset_id,record_id FROM brand_record_links WHERE brand_id=?",
                    (bid,),
                ).fetchone()
                if (
                    link
                    and link["dataset_id"]
                    and contact["source_dataset"]
                    and (link["dataset_id"], link["record_id"])
                    != (contact["source_dataset"], contact["source_record"])
                ):
                    raise ValueError("O contato pertence a outro registro da base.")
            if before["crm_contact_id"] != p.crm_contact_id:
                self.db.sql(conn, "DELETE FROM brand_chat_turns WHERE brand_id=?", (bid,))
            self.db.sql(
                conn,
                "UPDATE brands SET name=?,objective=?,crm_contact_id=?,updated_at=?,revision=revision+1 WHERE id=? AND owner_id=?",
                (p.name, p.objective, p.crm_contact_id, now(), bid, owner),
            )
            return self._brand(conn, owner, bid)

    def add_evidence(self, owner, bid, p):
        eid = str(uuid4())
        with self.db.connect() as conn:
            self._brand(conn, owner, bid)
            # Serialize mutations per brand (also on PostgreSQL).
            self.db.sql(
                conn,
                "UPDATE brands SET revision=revision+1,updated_at=? WHERE id=? AND owner_id=?",
                (now(), bid, owner),
            )
            existing = self._evidence(conn, owner, bid)
            if len(existing) >= MAX_EVIDENCE:
                raise ValueError("Limite de evidências atingido.")
            superseded = {e["supersedes_id"] for e in existing if e["supersedes_id"]}
            if p.supersedes_id and (
                p.supersedes_id not in {e["id"] for e in existing} or p.supersedes_id in superseded
            ):
                raise ValueError("Versão anterior inexistente ou já substituída.")
            self.db.sql(
                conn,
                "INSERT INTO brand_evidence(id,brand_id,kind,title,content,source,captured_on,supersedes_id,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    eid,
                    bid,
                    p.kind,
                    p.title,
                    p.content,
                    p.source,
                    p.captured_on.isoformat() if p.captured_on else None,
                    p.supersedes_id,
                    now(),
                ),
            )
            return next(e for e in self._evidence(conn, owner, bid) if e["id"] == eid)

    def delete_evidence(self, owner, bid, eid):
        with self.db.connect() as conn:
            self._brand(conn, owner, bid)
            self.db.sql(
                conn,
                "UPDATE brands SET revision=revision+1,updated_at=? WHERE id=? AND owner_id=?",
                (now(), bid, owner),
            )
            existing = self._evidence(conn, owner, bid)
            if eid not in {e["id"] for e in existing}:
                raise LookupError("Evidência não encontrada.")
            # Delete every descendant revision as well as derived audits. No orphaned excerpts.
            ids = {eid}
            for _ in existing:
                ids |= {e["id"] for e in existing if e["supersedes_id"] in ids}
            for i in ids:
                self.db.sql(conn, "DELETE FROM brand_evidence WHERE brand_id=? AND id=?", (bid, i))
            self.db.sql(conn, "DELETE FROM brand_audits WHERE brand_id=?", (bid,))
            self.db.sql(conn, "DELETE FROM brand_chat_turns WHERE brand_id=?", (bid,))
            return {"deleted": len(ids), "derived_audits_removed": True}

    def delete(self, owner, bid):
        with self.db.connect() as conn:
            self._brand(conn, owner, bid)
            self.db.sql(conn, "DELETE FROM brands WHERE id=? AND owner_id=?", (bid, owner))
            return {"deleted": True}

    def run(self, owner, bid, p):
        with self.db.connect() as conn:
            b = self._brand(conn, owner, bid)
            evidence = self._evidence(conn, owner, bid)
            old = {e["supersedes_id"] for e in evidence if e["supersedes_id"]}
            current = {e["id"]: e for e in evidence if e["id"] not in old}
            if set(p.evidence_ids) - current.keys():
                raise ValueError("Evidência fora do projeto ou substituída.")
            selected = [current[i] for i in p.evidence_ids]
        result = audit(b, selected, p)
        aid = str(uuid4())
        with self.db.connect() as conn:
            # Lock brand row before confirming the snapshot is still current.
            self.db.sql(
                conn,
                "UPDATE brands SET updated_at=updated_at WHERE owner_id=? AND id=?",
                (owner, bid),
            )
            latest = self._brand(conn, owner, bid)
            if latest["revision"] != b["revision"]:
                raise ValueError("As evidências mudaram. Gere a análise novamente.")
            if len(self._audits(conn, owner, bid)) >= MAX_AUDITS:
                raise ValueError("Limite de análises atingido; exclua uma análise anterior.")
            self.db.sql(
                conn,
                "INSERT INTO brand_audits(id,brand_id,revision,question,mode,status,payload,created_at,approved_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    aid,
                    bid,
                    b["revision"],
                    p.question,
                    p.mode,
                    "draft",
                    json.dumps(result, ensure_ascii=False),
                    now(),
                    None,
                ),
            )
            return next(a for a in self._audits(conn, owner, bid) if a["id"] == aid)

    def delete_audit(self, owner, bid, aid):
        with self.db.connect() as conn:
            self._brand(conn, owner, bid)
            r = self.db.sql(conn, "DELETE FROM brand_audits WHERE brand_id=? AND id=?", (bid, aid))
            if not r.rowcount:
                raise LookupError("Análise não encontrada.")
            return {"deleted": True}

    def approve(self, owner, bid, aid):
        with self.db.connect() as conn:
            self.db.sql(
                conn,
                "UPDATE brands SET updated_at=updated_at WHERE owner_id=? AND id=?",
                (owner, bid),
            )
            b = self._brand(conn, owner, bid)
            a = next((x for x in self._audits(conn, owner, bid) if x["id"] == aid), None)
            if not a:
                raise LookupError("Análise não encontrada.")
            if a["revision"] != b["revision"] or not a["result"]["evidence_ids"]:
                raise ValueError("Análise desatualizada ou sem evidências; gere novamente.")
            self.db.sql(
                conn,
                "UPDATE brand_audits SET status='approved',approved_at=? WHERE id=? AND brand_id=? AND status='draft'",
                (now(), aid, bid),
            )
            return next(x for x in self._audits(conn, owner, bid) if x["id"] == aid)

    def handoff(self, owner, bid, aid):
        detail = self.detail(owner, bid)
        a = next((x for x in detail["audits"] if x["id"] == aid), None)
        if not a:
            raise LookupError("Análise não encontrada.")
        if a["status"] != "approved" or a["revision"] != detail["revision"]:
            raise ValueError("Aprove uma análise atual para preparar o contexto comercial.")
        supported = [f for f in a["result"]["findings"] if f["kind"] == "observed"]
        context = "; ".join(f["title"] + ": " + f["detail"] for f in supported)[:600]
        # No raw client excerpts, URLs, or direct allegations in sales prompt.
        return {
            "crm_contact_id": detail["crm_contact_id"],
            "question": (
                "Crie uma abordagem consultiva de qualificação para branding, sem afirmar falhas da empresa. "
                "Objetivo declarado da marca: "
                + detail["objective"][:300]
                + (
                    ". Contexto limitado ao material fornecido: " + context
                    if context
                    else ". Ainda não há melhoria comprovada."
                )
                + ". Pergunte sobre a prioridade antes de sugerir uma solução."
            ),
            "audit_id": aid,
            "sent": False,
        }
