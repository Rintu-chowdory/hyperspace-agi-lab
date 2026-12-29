from __future__ import annotations

import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from hyperspace_lab.api import make_handler, serve
from hyperspace_lab.memory import MemoryStore
from hyperspace_lab.planner import Plan, PlanTask


class FakePlanner:
    def create_plan(self, goal, *, model, max_tokens, memory_ids, requirements):
        return Plan(
            goal=goal,
            summary="A reviewable test proposal.",
            tasks=(
                PlanTask("Inspect inputs", "Review the supplied inputs.", "A checklist is produced.", ("R1",) if requirements else ()),
                PlanTask("Verify output", "Check the proposed result.", "A test report is produced.", ("R2",) if len(requirements) > 1 else ()),
            ),
            assumptions=(),
            risks=(),
            model=model,
            memory_ids=tuple(memory_ids),
        )


class APITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = MemoryStore(Path(self.temp.name) / "memory.sqlite3")
        self.memory = self.store.save("Explicit test memory", ["test"])
        handler = make_handler(self.store, lambda _timeout: FakePlanner())
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def get_json(self, path):
        with urlopen(self.base + path, timeout=2) as response:
            return response.status, json.loads(response.read())

    def post_json(self, path, payload, content_type="application/json"):
        request = Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": content_type},
            method="POST",
        )
        with urlopen(request, timeout=2) as response:
            return response.status, json.loads(response.read())

    def test_health_and_status(self):
        status, health = self.get_json("/health")
        self.assertEqual(status, 200)
        self.assertEqual(health["status"], "ok")
        _, info = self.get_json("/api/status")
        self.assertEqual(info["access"], "loopback-only")
        self.assertFalse(info["planner_execution"])

    def test_memory_list_and_get_are_read_only(self):
        _, listing = self.get_json("/api/memories")
        self.assertEqual(listing["count"], 1)
        self.assertEqual(listing["items"][0]["id"], self.memory.id)
        _, entry = self.get_json(f"/api/memories/{self.memory.id}")
        self.assertEqual(entry["content"], "Explicit test memory")
        self.assertEqual(len(self.store.list_entries()), 1)

    def test_memory_search_and_pagination_validation(self):
        _, result = self.get_json("/api/memories?q=Explicit")
        self.assertEqual(result["count"], 1)
        with self.assertRaises(HTTPError) as caught:
            self.get_json("/api/memories?limit=999")
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()

    def test_plan_request_uses_only_explicit_memory_ids(self):
        status, plan = self.post_json("/api/plans", {
            "goal": "Create a test dashboard",
            "memory_ids": [self.memory.id],
            "requirements": ["local-only", "verification"],
        })
        self.assertEqual(status, 200)
        self.assertEqual(plan["memory_ids"], [self.memory.id])
        self.assertFalse(plan["execution_performed"])

    def test_invalid_plan_request_is_rejected_before_planner(self):
        for payload in (
            {"goal": ""},
            {"goal": "A goal", "unknown": True},
            {"goal": "A goal", "memory_ids": [9999]},
            {"goal": "A goal", "max_tokens": 0},
            {"goal": "A goal", "memory_ids": [self.memory.id, self.memory.id]},
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(HTTPError) as caught:
                    self.post_json("/api/plans", payload)
                self.assertEqual(caught.exception.code, 400)
                caught.exception.close()

    def test_non_json_content_type_is_rejected(self):
        with self.assertRaises(HTTPError) as caught:
            self.post_json("/api/plans", {"goal": "A goal"}, "text/plain")
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()

    def test_unknown_route_returns_404(self):
        with self.assertRaises(HTTPError) as caught:
            self.get_json("/not-here")
        self.assertEqual(caught.exception.code, 404)
        caught.exception.close()

    def test_public_bind_address_is_rejected(self):
        with self.assertRaises(ValueError):
            serve("0.0.0.0", 8765)


if __name__ == "__main__":
    unittest.main()
