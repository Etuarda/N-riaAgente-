import os
import tempfile
import unittest
from contextvars import ContextVar
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI, Header, HTTPException
from fastapi.testclient import TestClient

from app.storage import Database
from app.task_memory import task_router


class TaskMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Database(url="", path=Path(self.tmp.name) / "task.sqlite")
        with patch.dict(os.environ, {"NORIA_SEED_REFERENCE": "0"}):
            self.db.init()
            self.db.init()
        scope = ContextVar("task_owner")

        async def auth(authorization: str = Header(default="")):
            if authorization not in ("a", "b"):
                raise HTTPException(401)
            token = scope.set(authorization)
            try:
                yield
            finally:
                scope.reset(token)

        app = FastAPI()
        app.include_router(task_router(lambda: self.db, auth, scope.get))
        self.client = TestClient(app)
        self.path = "/api/learned-tasks"
        self.a = {"Authorization": "a"}
        self.b = {"Authorization": "b"}

    def create(self):
        response = self.client.post(
            self.path,
            headers=self.a,
            json={"name": "Rotina", "steps": ["crm", "records_filter", "plan"]},
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    def test_auth_and_workspace_isolation(self):
        task = self.create()
        path = self.path + "/" + task["id"]
        self.assertEqual(self.client.get(self.path).status_code, 401)
        self.assertEqual(self.client.get(self.path, headers=self.b).json(), [])
        self.assertEqual(self.client.get(path + "/runs", headers=self.b).status_code, 404)
        self.assertEqual(
            self.client.post(path + "/runs", headers=self.b, json={"revision": 1}).status_code, 404
        )
        self.assertEqual(self.client.delete(path, headers=self.b).status_code, 404)
        self.assertEqual(
            self.client.put(
                path, headers=self.b, json={"name": "Outra", "steps": ["crm"], "revision": 1}
            ).status_code,
            404,
        )

    def test_allowlist_and_no_private_payload(self):
        for body in [
            {"name": "Tarefa", "steps": ["send_whatsapp"]},
            {"name": "Tarefa", "steps": [{"action": "crm", "password": "x"}]},
            {"name": "Tarefa", "steps": ["crm"], "owner_id": "b"},
            {"name": "Tarefa", "steps": ["crm"] * 31},
            {"name": "Tarefa", "steps": []},
        ]:
            with self.subTest(body=body):
                self.assertEqual(
                    self.client.post(self.path, headers=self.a, json=body).status_code, 422
                )

    def test_revision_and_persistence(self):
        task = self.create()
        path = self.path + "/" + task["id"]
        update = {"name": "Revisada", "steps": ["brand", "diagnosis"], "revision": 1}
        result = self.client.put(path, headers=self.a, json=update)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["revision"], 2)
        self.assertEqual(self.client.put(path, headers=self.a, json=update).status_code, 409)
        self.assertEqual(
            self.client.post(path + "/runs", headers=self.a, json={"revision": 1}).status_code, 409
        )
        self.assertEqual(
            self.client.get(self.path, headers=self.a).json()[0]["steps"], update["steps"]
        )

    def test_run_progress_history_and_delete(self):
        task = self.create()
        path = self.path + "/" + task["id"]
        result = self.client.post(path + "/runs", headers=self.a, json={"revision": 1})
        self.assertEqual(result.status_code, 201, result.text)
        run = result.json()
        progress = path + "/runs/" + run["id"]
        self.assertEqual(
            self.client.put(
                progress, headers=self.b, json={"completed_steps": 1, "status": "running"}
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.put(
                progress, headers=self.a, json={"completed_steps": 2, "status": "completed"}
            ).status_code,
            409,
        )
        for n in range(1, 4):
            body = {"completed_steps": n, "status": "completed" if n == 3 else "running"}
            self.assertEqual(self.client.put(progress, headers=self.a, json=body).status_code, 200)
            self.assertEqual(self.client.put(progress, headers=self.a, json=body).status_code, 200)
        self.assertEqual(
            self.client.put(
                progress, headers=self.a, json={"completed_steps": 1, "status": "running"}
            ).status_code,
            409,
        )
        history = self.client.get(path + "/runs", headers=self.a).json()
        self.assertEqual((history[0]["status"], history[0]["completed_steps"]), ("completed", 3))
        self.assertEqual(self.client.delete(path, headers=self.a).status_code, 200)
        with self.db.connect() as conn:
            self.assertEqual(
                conn.execute("SELECT COUNT(*) FROM learned_task_runs").fetchone()[0], 0
            )

    def test_cancel_is_terminal(self):
        task = self.create()
        path = self.path + "/" + task["id"]
        run = self.client.post(path + "/runs", headers=self.a, json={"revision": 1}).json()
        progress = path + "/runs/" + run["id"]
        self.assertEqual(
            self.client.put(
                progress, headers=self.a, json={"completed_steps": 0, "status": "cancelled"}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.put(
                progress, headers=self.a, json={"completed_steps": 1, "status": "running"}
            ).status_code,
            409,
        )


if __name__ == "__main__":
    unittest.main()
