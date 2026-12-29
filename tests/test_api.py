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
        self.reports = Path(self.temp.name) / "results"
        self.reports.mkdir()
        handler = make_handler(self.store, lambda _timeout: FakePlanner(), self.reports)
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


    def write_report(self, report_id="evaluation_20261229T190046Z"):
        report = {
            "schema_version": 1,
            "created_at": "2026-12-29T19:00:46+00:00",
            "evaluation_type": "local_planner_sequential",
            "model": "qwen2.5:0.5b",
            "execution_performed": False,
            "summary": {"total_cases": 1, "valid_plans": 1, "failed_cases": 0, "human_scored_cases": 0},
            "results": [{
                "case_id": "dashboard-local", "goal": "PRIVATE GOAL MUST NOT APPEAR",
                "status": "valid_plan", "plan": {"summary": "PRIVATE MODEL OUTPUT MUST NOT APPEAR"},
                "model_response_excerpt": "PRIVATE EXCERPT MUST NOT APPEAR",
                "metrics": {"wall_duration_ns": 123456789, "model": "qwen2.5:0.5b"},
                "requirement_check": {"status": "needs_human_review"},
                "quality_diagnostics": {"flags": ["one_or_more_required_phrases_missing"]},
                "human_review": {"scored": False},
            }],
        }
        (self.reports / f"{report_id}.json").write_text(json.dumps(report), encoding="utf-8")
        return report_id

    def test_evaluation_list_and_detail_are_redacted(self):
        report_id = self.write_report()
        _, listing = self.get_json("/api/evaluations")
        self.assertEqual(listing["total"], 1)
        self.assertTrue(listing["redacted"])
        self.assertEqual(listing["items"][0]["id"], report_id)
        _, detail = self.get_json(f"/api/evaluations/{report_id}")
        encoded = json.dumps(detail)
        self.assertTrue(detail["redacted"])
        self.assertEqual(detail["cases"][0]["case_id"], "dashboard-local")
        self.assertEqual(detail["cases"][0]["duration_ms"], 123.46)
        self.assertNotIn("PRIVATE", encoded)
        self.assertNotIn("goal", detail["cases"][0])
        self.assertNotIn("plan", detail["cases"][0])

    def test_evaluation_list_pagination_and_query_validation(self):
        self.write_report()
        with self.assertRaises(HTTPError) as caught:
            self.get_json("/api/evaluations?limit=101")
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()
        _, page = self.get_json("/api/evaluations?limit=1&offset=0")
        self.assertEqual(page["count"], 1)
        self.assertEqual(page["limit"], 1)

    def test_evaluation_detail_rejects_traversal_and_unknown_ids(self):
        for path in ("/api/evaluations/../../README", "/api/evaluations/not-a-report"):
            with self.subTest(path=path):
                with self.assertRaises(HTTPError) as caught:
                    self.get_json(path)
                self.assertEqual(caught.exception.code, 404)
                caught.exception.close()

    def test_evaluation_symlink_is_not_served(self):
        report_id = self.write_report()
        target = self.reports / f"{report_id}.json"
        linked = self.reports / "evaluation_20261229T190047Z.json"
        linked.symlink_to(target)
        _, listing = self.get_json("/api/evaluations")
        self.assertEqual(listing["total"], 1)
        with self.assertRaises(HTTPError) as caught:
            self.get_json("/api/evaluations/evaluation_20261229T190047Z")
        self.assertEqual(caught.exception.code, 404)
        caught.exception.close()

    def test_public_bind_address_is_rejected(self):
        with self.assertRaises(ValueError):
            serve("0.0.0.0", 8765)


if __name__ == "__main__":
    unittest.main()
