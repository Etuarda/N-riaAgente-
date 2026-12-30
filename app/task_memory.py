"""Private, versioned procedural memory. Recipes contain only allowlisted UI actions."""

import json
import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .storage import j, now

Action = Literal[
    "overview",
    "records",
    "records_filter",
    "crm",
    "pipeline",
    "knowledge",
    "data",
    "brand",
    "diagnosis",
    "metrics",
    "plan",
    "sales",
    "whatsapp",
    "csv",
]


class TaskInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: str = Field(min_length=1, max_length=100)
    steps: list[Action] = Field(min_length=1, max_length=30)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        name = value.strip()
        if not name or any(ord(c) < 32 for c in name):
            raise ValueError("Informe um nome válido.")
        return name


class TaskRevision(TaskInput):
    revision: int = Field(ge=1)


class RunInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: int = Field(ge=1)


class RunProgress(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    completed_steps: int = Field(ge=0, le=30)
    status: Literal["running", "completed", "cancelled", "failed"]


def task_dict(row):
    result = dict(row)
    result.pop("owner_id", None)
    result["steps"] = json.loads(result["steps"])
    return result


class TaskStore:
    def __init__(self, db, owner):
        self.db = db
        self.owner = owner

    def _get(self, connection, tid):
        row = self.db.sql(
            connection, "SELECT * FROM learned_tasks WHERE id=? AND owner_id=?", (tid, self.owner)
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Tarefa não encontrada.")
        return task_dict(row)

    def list(self):
        with self.db.connect() as c:
            return [
                task_dict(row)
                for row in self.db.sql(
                    c,
                    "SELECT * FROM learned_tasks WHERE owner_id=? ORDER BY updated_at DESC LIMIT 100",
                    (self.owner,),
                ).fetchall()
            ]

    def create(self, value):
        tid = str(uuid.uuid4())
        timestamp = now()
        with self.db.connect() as c:
            # Serialize the quota check with concurrent creates for the same workspace.
            if self.db.url:
                self.db.sql(
                    c, "SELECT pg_advisory_xact_lock(hashtext(?))", ("tasks:" + self.owner,)
                )
            else:
                self.db.sql(c, "BEGIN IMMEDIATE")
            count = self.db.sql(
                c, "SELECT COUNT(*) AS n FROM learned_tasks WHERE owner_id=?", (self.owner,)
            ).fetchone()["n"]
            if count >= 100:
                raise HTTPException(409, "Limite de tarefas atingido.")
            self.db.sql(
                c,
                "INSERT INTO learned_tasks VALUES (?,?,?,?,?,?,?)",
                (tid, self.owner, value.name, j(value.steps), 1, timestamp, timestamp),
            )
            return self._get(c, tid)

    def update(self, tid, value):
        with self.db.connect() as c:
            self._get(c, tid)
            changed = self.db.sql(
                c,
                "UPDATE learned_tasks SET name=?,steps=?,revision=revision+1,updated_at=? "
                "WHERE id=? AND owner_id=? AND revision=?",
                (value.name, j(value.steps), now(), tid, self.owner, value.revision),
            ).rowcount
            if changed != 1:
                raise HTTPException(409, "A tarefa mudou. Atualize antes de salvar.")
            return self._get(c, tid)

    def delete(self, tid):
        with self.db.connect() as c:
            self._get(c, tid)
            self.db.sql(c, "DELETE FROM learned_tasks WHERE id=? AND owner_id=?", (tid, self.owner))
        return {"deleted": True}

    def runs(self, tid):
        with self.db.connect() as c:
            self._get(c, tid)
            return [
                dict(row)
                for row in self.db.sql(
                    c,
                    "SELECT id,revision,total_steps,completed_steps,status,created_at,updated_at "
                    "FROM learned_task_runs WHERE task_id=? AND owner_id=? ORDER BY created_at DESC LIMIT 20",
                    (tid, self.owner),
                ).fetchall()
            ]

    def start(self, tid, revision):
        with self.db.connect() as c:
            task = self._get(c, tid)
            if task["revision"] != revision:
                raise HTTPException(409, "A tarefa mudou. Revise a versão atual.")
            rid, timestamp = str(uuid.uuid4()), now()
            self.db.sql(
                c,
                "INSERT INTO learned_task_runs VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    rid,
                    tid,
                    self.owner,
                    revision,
                    len(task["steps"]),
                    0,
                    "running",
                    timestamp,
                    timestamp,
                ),
            )
            # Bound history per task. Older unfinished runs are not automatically resumed.
            self.db.sql(
                c,
                "DELETE FROM learned_task_runs WHERE task_id=? AND owner_id=? AND id NOT IN "
                "(SELECT id FROM learned_task_runs WHERE task_id=? AND owner_id=? "
                "ORDER BY created_at DESC,id DESC LIMIT 50)",
                (tid, self.owner, tid, self.owner),
            )
            return {"id": rid, "task": task}

    def progress(self, tid, rid, value):
        with self.db.connect() as c:
            self._get(c, tid)
            row = self.db.sql(
                c,
                "SELECT * FROM learned_task_runs WHERE id=? AND task_id=? AND owner_id=?",
                (rid, tid, self.owner),
            ).fetchone()
            if row is None:
                raise HTTPException(404, "Execução não encontrada.")
            old, total = row["completed_steps"], row["total_steps"]
            if value.completed_steps == old and value.status == row["status"]:
                return {"status": row["status"], "completed_steps": old}
            if (
                row["status"] != "running"
                or not old <= value.completed_steps <= min(old + 1, total)
                or (value.status == "completed" and value.completed_steps != total)
            ):
                raise HTTPException(409, "Progresso incompatível com a execução.")
            changed = self.db.sql(
                c,
                "UPDATE learned_task_runs SET completed_steps=?,status=?,updated_at=? "
                "WHERE id=? AND owner_id=? AND status='running' AND completed_steps=?",
                (value.completed_steps, value.status, now(), rid, self.owner, old),
            ).rowcount
            if changed != 1:
                raise HTTPException(409, "Execução alterada. Atualize a lista.")
            return {"status": value.status, "completed_steps": value.completed_steps}


def task_router(get_database, auth, get_owner):
    router = APIRouter(prefix="/api/learned-tasks", dependencies=[Depends(auth)])

    def store():
        return TaskStore(get_database(), get_owner())

    @router.get("")
    def list_tasks():
        return store().list()

    @router.post("", status_code=201)
    def create_task(payload: TaskInput):
        return store().create(payload)

    @router.put("/{tid}")
    def revise_task(tid: str, payload: TaskRevision):
        return store().update(tid, payload)

    @router.delete("/{tid}")
    def delete_task(tid: str):
        return store().delete(tid)

    @router.get("/{tid}/runs")
    def list_runs(tid: str):
        return store().runs(tid)

    @router.post("/{tid}/runs", status_code=201)
    def start_run(tid: str, payload: RunInput):
        return store().start(tid, payload.revision)

    @router.put("/{tid}/runs/{rid}")
    def update_run(tid: str, rid: str, payload: RunProgress):
        return store().progress(tid, rid, payload)

    return router
