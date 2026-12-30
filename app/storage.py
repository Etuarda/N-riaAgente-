from contextlib import contextmanager
import os, sqlite3, json, uuid, csv, datetime, unicodedata, re, hashlib, collections
from .config import *


def j(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def norm(s):
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(s).lower()) if not unicodedata.combining(c)
    )


def valid_cnpj(s):
    s = re.sub(r"[^0-9]", "", s or "")
    if len(s) != 14 or len(set(s)) == 1:
        return False

    def dv(d, w):
        a = sum(int(x) * y for x, y in zip(d, w)) % 11
        return "0" if a < 2 else str(11 - a)

    return s[-2:] == dv(s[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]) + dv(
        s[:13], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    )


class Database:
    def __init__(self, url=DB_URL, path=DB_PATH):
        self.url = url
        self.path = path

    @contextmanager
    def connect(self):
        if self.url:
            import psycopg
            from psycopg.rows import dict_row

            c = psycopg.connect(self.url, row_factory=dict_row, connect_timeout=5)
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            c = sqlite3.connect(self.path, timeout=20)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA busy_timeout=20000")
        try:
            yield c
            c.commit()
        except:
            c.rollback()
            raise
        finally:
            c.close()

    def sql(self, db, sql, params=()):
        return db.execute(sql.replace("?", "%s") if self.url else sql, params)

    def init(self):
        ddl = [
            "CREATE TABLE IF NOT EXISTS discovery_snapshots(owner_id TEXT NOT NULL,kind TEXT NOT NULL,scope_id TEXT NOT NULL,target_id TEXT NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(owner_id,kind,scope_id,target_id))",
            "CREATE TABLE IF NOT EXISTS record_holds(owner_id TEXT NOT NULL,identity_key TEXT NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(owner_id,identity_key))",
            "CREATE TABLE IF NOT EXISTS learned_tasks(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,name TEXT NOT NULL,steps TEXT NOT NULL,revision INTEGER NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_learned_tasks_owner ON learned_tasks(owner_id,updated_at)",
            "CREATE TABLE IF NOT EXISTS learned_task_runs(id TEXT PRIMARY KEY,task_id TEXT NOT NULL REFERENCES learned_tasks(id) ON DELETE CASCADE,owner_id TEXT NOT NULL,revision INTEGER NOT NULL,total_steps INTEGER NOT NULL,completed_steps INTEGER NOT NULL,status TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_learned_task_runs ON learned_task_runs(owner_id,task_id,created_at)",
            "CREATE TABLE IF NOT EXISTS schema_versions(version INTEGER PRIMARY KEY,applied_at TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS datasets(id TEXT PRIMARY KEY,name TEXT NOT NULL,created_at TEXT NOT NULL,source TEXT NOT NULL,headers TEXT NOT NULL,mapping TEXT NOT NULL,rows_count INTEGER NOT NULL,origin TEXT NOT NULL,owner_id TEXT NOT NULL DEFAULT 'local')",
            "CREATE TABLE IF NOT EXISTS dataset_manifests(dataset_id TEXT PRIMARY KEY REFERENCES datasets(id),payload TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS records(dataset_id TEXT NOT NULL REFERENCES datasets(id),record_id TEXT NOT NULL,ordinal INTEGER NOT NULL,display_name TEXT NOT NULL,segment TEXT NOT NULL,city TEXT NOT NULL,cnpj TEXT,raw TEXT NOT NULL,search_text TEXT NOT NULL,PRIMARY KEY(dataset_id,record_id))",
            "CREATE INDEX IF NOT EXISTS idx_records_ds_segment ON records(dataset_id,segment)",
            "CREATE INDEX IF NOT EXISTS idx_records_ds_ordinal ON records(dataset_id,ordinal)",
            "CREATE TABLE IF NOT EXISTS evidence(dataset_id TEXT NOT NULL,record_id TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(dataset_id,record_id),FOREIGN KEY(dataset_id,record_id) REFERENCES records(dataset_id,record_id))",
            "CREATE TABLE IF NOT EXISTS leads(dataset_id TEXT NOT NULL,record_id TEXT NOT NULL,stage TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(dataset_id,record_id),FOREIGN KEY(dataset_id,record_id) REFERENCES records(dataset_id,record_id))",
            "CREATE TABLE IF NOT EXISTS interactions(id TEXT PRIMARY KEY,dataset_id TEXT NOT NULL,record_id TEXT NOT NULL,stage TEXT NOT NULL,note TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(dataset_id,record_id) REFERENCES records(dataset_id,record_id))",
            "CREATE TABLE IF NOT EXISTS sdr_profiles(dataset_id TEXT NOT NULL,record_id TEXT NOT NULL,payload TEXT NOT NULL,updated_at TEXT NOT NULL,PRIMARY KEY(dataset_id,record_id),FOREIGN KEY(dataset_id,record_id) REFERENCES records(dataset_id,record_id))",
            "CREATE TABLE IF NOT EXISTS crm_contacts(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,source_dataset TEXT NOT NULL,source_record TEXT NOT NULL,stage TEXT NOT NULL,objection TEXT NOT NULL,next_action TEXT NOT NULL,due_at TEXT,payload TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 0)",
            "CREATE INDEX IF NOT EXISTS idx_crm_owner_due ON crm_contacts(owner_id,due_at)",
            "CREATE TABLE IF NOT EXISTS crm_events(id TEXT PRIMARY KEY,contact_id TEXT NOT NULL REFERENCES crm_contacts(id),stage TEXT NOT NULL,channel TEXT NOT NULL,note TEXT NOT NULL,objection TEXT NOT NULL,created_at TEXT NOT NULL,schedule TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_crm_events_contact ON crm_events(contact_id,created_at)",
            "CREATE TABLE IF NOT EXISTS crm_confirmed_events(event_id TEXT PRIMARY KEY REFERENCES crm_events(id),contact_id TEXT NOT NULL REFERENCES crm_contacts(id),channel TEXT NOT NULL,event_type TEXT NOT NULL,occurred_at TEXT NOT NULL,confirmed_by TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_confirmed_events_contact_time ON crm_confirmed_events(contact_id,occurred_at,channel,event_type)",
            "CREATE TABLE IF NOT EXISTS crm_contact_holds(contact_id TEXT PRIMARY KEY REFERENCES crm_contacts(id),signal TEXT NOT NULL,created_at TEXT NOT NULL,resolved_at TEXT)",
            "CREATE TABLE IF NOT EXISTS wa_imports(owner_id TEXT NOT NULL,contact_id TEXT NOT NULL REFERENCES crm_contacts(id) ON DELETE CASCADE,file_hash TEXT NOT NULL,config_hash TEXT NOT NULL,created_at TEXT NOT NULL,parsed_count INTEGER NOT NULL,inserted_count INTEGER NOT NULL,PRIMARY KEY(owner_id,file_hash))",
            "CREATE TABLE IF NOT EXISTS wa_messages(owner_id TEXT NOT NULL,contact_id TEXT NOT NULL REFERENCES crm_contacts(id) ON DELETE CASCADE,id TEXT NOT NULL,occurred_at TEXT NOT NULL,role TEXT NOT NULL,body TEXT NOT NULL,fingerprint TEXT NOT NULL,occurrence INTEGER NOT NULL,position INTEGER NOT NULL,PRIMARY KEY(owner_id,contact_id,id),UNIQUE(owner_id,contact_id,fingerprint,occurrence))",
            "CREATE INDEX IF NOT EXISTS idx_wa_messages_timeline ON wa_messages(owner_id,contact_id,occurred_at,position)",
            "CREATE TABLE IF NOT EXISTS brands(id TEXT PRIMARY KEY,owner_id TEXT NOT NULL,name TEXT NOT NULL,objective TEXT NOT NULL,crm_contact_id TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,revision INTEGER NOT NULL DEFAULT 0)",
            "CREATE INDEX IF NOT EXISTS idx_brands_owner ON brands(owner_id,updated_at)",
            "CREATE TABLE IF NOT EXISTS brand_record_links(brand_id TEXT PRIMARY KEY REFERENCES brands(id) ON DELETE CASCADE,dataset_id TEXT NOT NULL,record_id TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS brand_workspace_events(brand_id TEXT NOT NULL REFERENCES brands(id) ON DELETE CASCADE,sequence INTEGER NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(brand_id,sequence))",
            "CREATE TABLE IF NOT EXISTS brand_chat_turns(brand_id TEXT NOT NULL REFERENCES brands(id) ON DELETE CASCADE,sequence INTEGER NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(brand_id,sequence))",
            "CREATE TABLE IF NOT EXISTS brand_chat_guards(brand_id TEXT PRIMARY KEY REFERENCES brands(id) ON DELETE CASCADE,epoch TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS brand_evidence(id TEXT PRIMARY KEY,brand_id TEXT NOT NULL REFERENCES brands(id) ON DELETE CASCADE,kind TEXT NOT NULL,title TEXT NOT NULL,content TEXT NOT NULL,source TEXT NOT NULL,captured_on TEXT,supersedes_id TEXT NOT NULL,created_at TEXT NOT NULL)",
            "CREATE INDEX IF NOT EXISTS idx_brand_evidence ON brand_evidence(brand_id,created_at)",
            "CREATE TABLE IF NOT EXISTS brand_audits(id TEXT PRIMARY KEY,brand_id TEXT NOT NULL REFERENCES brands(id) ON DELETE CASCADE,revision INTEGER NOT NULL,question TEXT NOT NULL,mode TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL,created_at TEXT NOT NULL,approved_at TEXT)",
            "CREATE INDEX IF NOT EXISTS idx_brand_audits ON brand_audits(brand_id,created_at)",
            "CREATE TABLE IF NOT EXISTS analyses(id TEXT PRIMARY KEY,dataset_id TEXT NOT NULL,record_id TEXT NOT NULL,payload TEXT NOT NULL,created_at TEXT NOT NULL,FOREIGN KEY(dataset_id,record_id) REFERENCES records(dataset_id,record_id))",
        ]
        with self.connect() as db:
            for s in ddl:
                self.sql(db, s)
            if self.url:
                self.sql(
                    db,
                    "ALTER TABLE datasets ADD COLUMN IF NOT EXISTS owner_id TEXT NOT NULL DEFAULT 'local'",
                )
            elif "owner_id" not in {
                r["name"] for r in self.sql(db, "PRAGMA table_info(datasets)").fetchall()
            }:
                self.sql(
                    db,
                    "ALTER TABLE datasets ADD COLUMN owner_id TEXT NOT NULL DEFAULT 'local'",
                )
            self.sql(
                db, "INSERT INTO schema_versions VALUES (?,?) ON CONFLICT DO NOTHING", (12, now())
            )
            exists = self.sql(
                db, "SELECT id FROM datasets WHERE id=?", (DEFAULT_DATASET,)
            ).fetchone()
        if not exists and os.getenv("NORIA_SEED_REFERENCE", "1") == "1":
            with (DATA / "companies.csv").open(encoding="utf-8-sig", newline="") as f:
                r = csv.DictReader(f)
                headers = list(r.fieldnames)
                rows = list(r)
            self.ingest(
                "Campina Grande · CNPJ 11/2026",
                headers,
                rows,
                {
                    "name": "nome_fantasia",
                    "fallback_name": "razao_social",
                    "segment": "cnae_secao_descricao",
                    "city": "municipio",
                    "cnpj": "cnpj",
                },
                "Dados abertos CNPJ (espelho Transformaí/RFB, 2026-11)",
                DEFAULT_DATASET,
                "reference",
            )
            with self.connect() as db:
                for e in json.loads((DATA / "enrichment.json").read_text()):
                    self.sql(
                        db,
                        "INSERT INTO evidence VALUES (?,?,?) ON CONFLICT DO NOTHING",
                        (DEFAULT_DATASET, e["cnpj"], j(e)),
                    )

    def ingest(
        self,
        name,
        headers,
        rows,
        mapping,
        source,
        dataset_id=None,
        origin="upload",
        owner_id="local",
    ):
        did = dataset_id or str(uuid.uuid4())
        with self.connect() as db:
            self.sql(
                db,
                "INSERT INTO datasets(id,name,created_at,source,headers,mapping,rows_count,origin,owner_id) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    did,
                    name,
                    now(),
                    source,
                    j(headers),
                    j(mapping),
                    len(rows),
                    origin,
                    owner_id,
                ),
            )
            payload = []
            for idx, r in enumerate(rows, 1):
                get = lambda field: str(r.get(mapping.get(field, ""), "") or "").strip()
                display = get("name") or get("fallback_name") or f"Registro {idx}"
                cnpj = re.sub(r"\D", "", get("cnpj"))
                if not valid_cnpj(cnpj):
                    cnpj = None
                rid = cnpj if origin == "reference" else f"r{idx:06d}"
                if origin == "reference" and cnpj is None:
                    raise ValueError("CNPJ inválido na referência")
                segment = get("segment") or "Não classificado"
                city = get("city")
                payload.append(
                    (
                        did,
                        rid,
                        idx,
                        display,
                        segment,
                        city,
                        cnpj,
                        j(r),
                        norm(" ".join(str(v) for v in r.values())),
                    )
                )
            ids = collections.Counter(row[6] for row in payload if row[6])
            supplied_cnpj = mapping.get("cnpj")
            metadata = {
                "schema_version": 1,
                "content_sha256": hashlib.sha256(
                    j({"headers": headers, "rows": rows, "mapping": mapping}).encode()
                ).hexdigest(),
                "row_count": len(rows),
                "valid_cnpj_count": sum(ids.values()),
                "invalid_cnpj_count": sum(
                    bool(r.get(supplied_cnpj, "")) and not valid_cnpj(str(r.get(supplied_cnpj)))
                    for r in rows
                )
                if supplied_cnpj
                else None,
                "duplicate_cnpj_rows": sum(n - 1 for n in ids.values() if n > 1),
                "source": source,
            }
            self.sql(db, "INSERT INTO dataset_manifests VALUES (?,?)", (did, j(metadata)))
            sql = "INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?)"
            if self.url:
                with db.cursor() as cur:
                    cur.executemany(sql.replace("?", "%s"), payload)
            else:
                db.executemany(sql, payload)
        return self.dataset(did, owner_id)

    def dataset(self, did, owner_id="local"):
        with self.connect() as db:
            r = self.sql(
                db, "SELECT * FROM datasets WHERE id=? AND owner_id=?", (did, owner_id)
            ).fetchone()
        return self.dataset_dict(r) if r else None

    @staticmethod
    def dataset_dict(r):
        d = dict(r)
        d.pop("owner_id", None)
        d["headers"] = json.loads(d["headers"])
        d["mapping"] = json.loads(d["mapping"])
        return d

    def datasets(self, owner_id="local"):
        with self.connect() as db:
            return [
                self.dataset_dict(r)
                for r in self.sql(
                    db,
                    "SELECT * FROM datasets WHERE owner_id=? ORDER BY created_at,id",
                    (owner_id,),
                ).fetchall()
            ]

    @staticmethod
    def record_dict(r, detail=False):
        d = dict(r)
        d.pop("search_text", None)
        raw = json.loads(d.pop("raw"))
        if detail:
            d["raw"] = raw
        return d

    def list_rows(self, did, q="", segment="", offset=0, limit=30):
        clauses = ["r.dataset_id=?"]
        args = [did]
        if q:
            tokens = norm(q).split()[:8]
            for t in tokens:
                clauses.append("r.search_text LIKE ? ESCAPE '!'")
                args.append("%" + t.replace("!", "!!").replace("%", "!%").replace("_", "!_") + "%")
        if segment:
            clauses.append("r.segment=?")
            args.append(segment)
        where = " AND ".join(clauses)
        with self.connect() as db:
            total = self.sql(
                db, "SELECT count(*) AS total FROM records r WHERE " + where, args
            ).fetchone()["total"]
            result = self.sql(
                db,
                "SELECT r.*, l.stage, e.payload AS evidence_json FROM records r LEFT JOIN leads l ON l.dataset_id=r.dataset_id AND l.record_id=r.record_id LEFT JOIN evidence e ON e.dataset_id=r.dataset_id AND e.record_id=r.record_id WHERE "
                + where
                + " ORDER BY r.ordinal LIMIT ? OFFSET ?",
                args + [limit, offset],
            ).fetchall()
        out = []
        for r in result:
            d = self.record_dict(r)
            e = d.pop("evidence_json")
            d["website_status"] = json.loads(e)["website_status"] if e else "not_researched"
            d["stage"] = d["stage"] or "novo"
            out.append(d)
        return {"total": total, "offset": offset, "items": out}

    def record(self, did, rid):
        with self.connect() as db:
            row = self.sql(
                db,
                "SELECT r.*,l.stage,e.payload AS evidence_json FROM records r LEFT JOIN leads l ON l.dataset_id=r.dataset_id AND l.record_id=r.record_id LEFT JOIN evidence e ON e.dataset_id=r.dataset_id AND e.record_id=r.record_id WHERE r.dataset_id=? AND r.record_id=?",
                (did, rid),
            ).fetchone()
        if not row:
            return None
        d = self.record_dict(row, True)
        e = d.pop("evidence_json")
        d["evidence"] = json.loads(e) if e else None
        d["stage"] = d["stage"] or "novo"
        return d

    def stats(self, did):
        with self.connect() as db:
            rows = self.sql(
                db,
                "SELECT segment AS name,count(*) AS count FROM records WHERE dataset_id=? GROUP BY segment ORDER BY count DESC,segment",
                (did,),
            ).fetchall()
            leads = self.sql(
                db,
                "SELECT stage,count(*) AS count FROM leads WHERE dataset_id=? GROUP BY stage",
                (did,),
            ).fetchall()
            ev = self.sql(db, "SELECT payload FROM evidence WHERE dataset_id=?", (did,)).fetchall()
            rc = self.sql(
                db, "SELECT count(*) AS total FROM records WHERE dataset_id=?", (did,)
            ).fetchone()["total"]
        counts = {s: 0 for s in STAGES}
        for r in leads:
            counts[r["stage"]] = r["count"]
        counts["novo"] += rc - sum(counts.values())
        est = {}
        for e in ev:
            k = json.loads(e["payload"])["website_status"]
            est[k] = est.get(k, 0) + 1
        return {
            "total": rc,
            "segments": [dict(r) for r in rows],
            "pipeline": counts,
            "evidence": est,
            "researched": len(ev),
        }

    def update_lead(self, did, rid, stage, note):
        t = now()
        with self.connect() as db:
            old = self.sql(
                db,
                "SELECT stage FROM leads WHERE dataset_id=? AND record_id=?",
                (did, rid),
            ).fetchone()
            if old and old["stage"] == "nao_contatar" and stage != "nao_contatar":
                raise ValueError(
                    "Registro bloqueado para contato; reativação requer procedimento administrativo."
                )
            self.sql(
                db,
                "INSERT INTO leads VALUES (?,?,?,?) ON CONFLICT(dataset_id,record_id) DO UPDATE SET stage=excluded.stage,updated_at=excluded.updated_at",
                (did, rid, stage, t),
            )
            self.sql(
                db,
                "INSERT INTO interactions VALUES (?,?,?,?,?,?)",
                (str(uuid.uuid4()), did, rid, stage, note, t),
            )
        return self.record(did, rid)

    def history(self, did, rid):
        with self.connect() as db:
            return [
                dict(x)
                for x in self.sql(
                    db,
                    "SELECT stage,note,created_at FROM interactions WHERE dataset_id=? AND record_id=? ORDER BY created_at DESC",
                    (did, rid),
                ).fetchall()
            ]

    def save_analysis(self, did, rid, payload):
        with self.connect() as db:
            self.sql(
                db,
                "INSERT INTO analyses VALUES (?,?,?,?,?)",
                (str(uuid.uuid4()), did, rid, j(payload), now()),
            )

    def sdr_profile(self, did, rid):
        with self.connect() as db:
            r = self.sql(
                db,
                "SELECT payload FROM sdr_profiles WHERE dataset_id=? AND record_id=?",
                (did, rid),
            ).fetchone()
        return json.loads(r["payload"]) if r else None

    def save_sdr_profile(self, did, rid, payload):
        with self.connect() as db:
            self.sql(
                db,
                "INSERT INTO sdr_profiles VALUES (?,?,?,?) ON CONFLICT(dataset_id,record_id) DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at",
                (did, rid, j(payload), now()),
            )
        return payload
