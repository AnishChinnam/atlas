import json
import os
import secrets
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from workspace import create


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        with patch.dict(os.environ, {"REDIS_URL": ""}):
            self.app = create("sqlite:///" + temp.name + "/test.db", use_models=False)
        self.addCleanup(self.app.state.engine.dispose)
        self.client = TestClient(self.app, headers={"X-Atlas": "1"})
        self.addCleanup(self.client.close)
        self.data = dict(name="alexa", password=secrets.token_hex())
        self.register()

    def register(self):
        self.assertEqual(
            self.client.post("/api/auth/register", json=self.data).status_code, 200
        )

    def run_question(self, **kwargs):
        response = self.client.post("/api/run", json=kwargs)
        events = [json.loads(line) for line in response.iter_lines()]
        self.assertEqual(events[-1]["kind"], "done", events[-1])
        return events

    def upload(self, name="book.md", body="Escalate to finance after 30 days."):
        return self.client.post(
            "/api/files", headers={"X-Filename": name}, content=body
        )

    @patch.dict(os.environ, ATLAS_ACTIONS_REPO="", ATLAS_DOCKER_CONTAINER="")
    def test_deployment_trace(self):
        result = self.run_question(q="Why did the latest deployment fail?")[-1][
            "value"
        ]["result"]
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["source"], "Simulated deployment")
        self.assertEqual(
            {e["function"] for e in result["events"]},
            {"workflow_failure", "related_changes", "container_signals"},
        )
        self.assertIn("#42", result["answer"])
        self.assertTrue(
            all(line.endswith("]") for line in result["answer"].splitlines())
        )

    @patch.dict(
        os.environ, ATLAS_ACTIONS_REPO="example/atlas", ATLAS_OPERATORS="operator"
    )
    def test_diagnostics_require_permission(self):
        self.assertEqual(
            self.client.post("/api/run", json={"q": "Docker logs"}).status_code, 403
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/register", json=dict(self.data, name="operator")
            ).status_code,
            403,
        )

    def test_index_lifecycle(self):
        from workspace import query

        self.assertEqual(self.upload().status_code, 200)
        file_id = self.client.get("/api/state").json()["files"][0]["id"]
        with self.app.state.engine.begin() as db:
            self.assertEqual(len(query(db, "select file_id from passages")), 1)
        self.client.delete("/api/files/" + file_id)
        with self.app.state.engine.begin() as db:
            self.assertEqual(query(db, "select file_id from passages"), [])

    def test_private_history_and_files(self):
        self.assertEqual(self.upload().status_code, 200)
        file_id = self.client.get("/api/state").json()["files"][0]["id"]
        result = self.run_question(q="finance", library=True)[-1]["value"]
        path = "/api/threads/" + result["thread"]
        self.assertIn("book.md", result["result"]["answer"])
        old = self.client.cookies.get("atlas_sid")
        self.client.post("/api/auth/logout", json={})
        self.assertEqual(
            self.client.get(path, headers={"Cookie": "atlas_sid=" + old}).status_code,
            401,
        )
        original = self.data.copy()
        self.data["name"] = "ben"
        self.register()
        self.assertEqual(self.client.get("/api/state").json()["files"], [])
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.delete(path).status_code, 404)
        self.client.delete("/api/files/" + file_id)
        self.assertEqual(
            self.client.post(
                "/api/run", json={"q": "finance", "library": True}
            ).status_code,
            400,
        )
        self.client.post("/api/auth/login", json=original)
        self.assertEqual(len(self.client.get(path).json()), 1)
        self.assertEqual(
            self.client.get("/api/state").json()["files"][0]["id"], file_id
        )
        self.assertEqual(self.client.delete(path).status_code, 200)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.delete("/api/files/" + file_id).status_code, 200)
        self.assertFalse(self.client.get("/api/state").json()["files"])

    def test_invalid_input(self):
        for name, body in [
            ("bad.exe", "a"),
            ("x.md", b"\xff"),
            ("bad.txt", "a\0"),
            ("x.txt", "x" * 262145),
            ("../name.md", "text"),
        ]:
            self.assertEqual(self.upload(name, body).status_code, 400)
        self.assertEqual(self.upload().status_code, 200)
        self.assertEqual(self.upload().status_code, 409)
        self.assertEqual(
            self.client.post("/api/run", json={"q": "a" * 401}).status_code, 400
        )
        self.assertEqual(
            self.run_question(q="zebra", library=True)[-1]["value"]["result"]["status"],
            "no match",
        )

    def test_session_protection(self):
        self.assertEqual(
            self.client.post(
                "/api/auth/login",
                json=self.data,
                headers={"origin": "https://example.org"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/auth/login", json={**self.data, "password": "incorrect1234"}
            ).status_code,
            401,
        )
        self.assertEqual(
            self.client.post("/api/auth/register", json=self.data).status_code, 409
        )
        self.assertEqual(
            self.client.get("/api/state").headers["cache-control"], "no-store"
        )

    def test_trace_and_followup(self):
        events = self.run_question(q="What is the checkout failure rate?")
        kinds = [e["kind"] for e in events]
        for kind in ("started", "plan", "tool", "review", "done"):
            self.assertIn(kind, kinds)
        first = events[-1]["value"]
        self.assertIn("8%", first["result"]["answer"])
        follow = self.run_question(q="What about its recovery?", thread=first["thread"])
        self.assertIn("Checkout recovery", follow[-1]["value"]["result"]["answer"])

        self.run_question(q="What is the search failure rate?", thread=first["thread"])
        latest = self.run_question(q="What about its recovery?", thread=first["thread"])
        self.assertIn("Search recovery", latest[-1]["value"]["result"]["answer"])

    def test_lab_has_a_direct_return_route(self):
        page = self.client.get("/lab")
        self.assertEqual(page.status_code, 200)
        self.assertIn('class="return-link" href="/atlas/workspace/"', page.text)
        self.assertIn("Back to workspace</a>", page.text)
        self.assertIn(">Incidents</button>", page.text)
        self.assertNotIn(">Workspace</button>", page.text)
