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

    def request(self, method, path, body=None, headers=None):
        data = None if body is None else body
        request = Request(self.base + path, data=data, headers=headers or {}, method=method)
        try:
            with urlopen(request, timeout=2) as response:
                raw = response.read()
                return response.status, response.headers, (json.loads(raw) if raw else None)
        except HTTPError as exc:
            try:
                raw = exc.read()
                return exc.code, exc.headers, (json.loads(raw) if raw else None)
            finally:
                exc.close()

    def post_json(self, path, payload, content_type="application/json"):
        request = Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": content_type},
            method="POST",
        )
        with urlopen(request, timeout=2) as response:
            return response.status, json.loads(response.read())

    def test_dashboard_and_assets_are_served_same_origin(self):
        web = Path(self.temp.name) / "web"
        (web / "assets").mkdir(parents=True)
        (web / "index.html").write_text("<!doctype html><title>Test dashboard</title>", encoding="utf-8")
        (web / "assets" / "app.js").write_text("console.log('local');", encoding="utf-8")
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        handler = make_handler(self.store, lambda _timeout: FakePlanner(), self.reports, web)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        request = Request(self.base + "/", method="GET")
        with urlopen(request, timeout=2) as response:
            self.assertEqual(response.status, 200)
            self.assertIn("text/html", response.headers.get("Content-Type", ""))
            self.assertIn("frame-ancestors 'none'", response.headers.get("Content-Security-Policy", ""))
            self.assertIn(b"Test dashboard", response.read())
        request = Request(self.base + "/assets/app.js", method="GET")
        with urlopen(request, timeout=2) as response:
            self.assertIn(b"local", response.read())

    def test_dashboard_path_traversal_is_not_served(self):
        status, _, body = self.request("GET", "/assets/%2e%2e/README.md")
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")

    def test_cycle_decision_api_requires_explicit_approval_before_registration(self):
        status, goal = self.post_json("/api/research/goals", {"title": "Approval workflow goal"})
        self.assertEqual(status, 201)
        base = {"proposal_id": "proposal-api-1", "goal_id": goal["id"], "title": "Reviewed experiment",
                "hypothesis": "A measurable hypothesis", "method": "A bounded test"}
        status, decision = self.post_json("/api/research/cycle-decisions", {**base, "decision": "rejected"})
        self.assertEqual(status, 201)
        status, _, error = self.request("POST", f"/api/research/cycle-decisions/{decision['id']}/register",
                                        json.dumps({}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 409)
        self.assertEqual(error["error"]["code"], "research_conflict")

        approved_base = {**base, "proposal_id": "proposal-api-2"}
        status, approved = self.post_json("/api/research/cycle-decisions", {**approved_base, "decision": "approved"})
        self.assertEqual(status, 201)
        status, _, registered = self.request("POST", f"/api/research/cycle-decisions/{approved['id']}/register",
                                              json.dumps({}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 201)
        self.assertEqual(registered["experiment"]["status"], "planned")
        self.assertFalse(registered["executed"])
        status, _, duplicate = self.request("POST", f"/api/research/cycle-decisions/{approved['id']}/register",
                                             json.dumps({}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 409)
        status, _, duplicate_decision = self.request("POST", "/api/research/cycle-decisions",
            json.dumps({**approved_base, "decision": "rejected"}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 409)

    def test_research_orchestration_endpoint_returns_read_only_human_gated_cycle(self):
        status, _, goal = self.request("POST", "/api/research/goals",
            json.dumps({"title": "Orchestration goal"}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 201)
        status, result = self.get_json("/api/research/orchestration")
        self.assertEqual(status, 200)
        self.assertEqual(result["method"], "deterministic_human_gated_research_cycle_v1")
        self.assertEqual(result["sample"]["cycle_draft_count"], 1)
        self.assertTrue(result["safety"]["read_only"])
        self.assertFalse(result["safety"]["experiment_execution"])
        self.assertTrue(result["cycles"][0]["approval_required"])
        self.assertFalse(result["cycles"][0]["automatic_action"])
        self.assertFalse(result["cycles"][0]["execution_ready"])
        status, _, body = self.request("GET", "/api/research/orchestration?limit=1")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_query")

    def test_research_priorities_endpoint_returns_explainable_advisory_items(self):
        status, _, goal = self.request("POST", "/api/research/goals",
            json.dumps({"title": "Priority goal"}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 201)
        status, result = self.get_json("/api/research/priorities")
        self.assertEqual(status, 200)
        self.assertEqual(result["method"], "explainable_rule_priority_v1")
        self.assertEqual(result["recommendations"][0]["kind"], "baseline_experiment_gap")
        self.assertTrue(result["recommendations"][0]["approval_required"])
        self.assertFalse(result["recommendations"][0]["automatic_action"])
        status, _, body = self.request("GET", "/api/research/priorities?limit=1")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_query")

    def test_research_improvement_endpoint_compares_only_matching_config_and_case_ids(self):
        base = {"schema_version":1,"evaluation_type":"local_planner_sequential","model":"qwen2.5:0.5b","max_tokens":96,"timeout_seconds":120.0,"execution_performed":False,"summary":{"total_cases":1,"valid_plans":0,"failed_cases":1,"human_scored_cases":0}}
        old = {**base,"created_at":"2026-01-01T00:00:00+00:00","results":[{"case_id":"same","status":"failed","human_review":{"scored":True,"score_0_to_10":4},"goal":"same goal","expected_properties":["one"],"metrics":{"wall_duration_ns":1000000,"memory_ids":[1]},"quality_diagnostics":{"flags":["timeout"]}}]}
        new = {**base,"created_at":"2026-01-02T00:00:00+00:00","results":[{"case_id":"same","status":"valid_plan","human_review":{"scored":True,"score_0_to_10":7},"goal":"same goal","expected_properties":["one"],"requirement_check":{"status":"all_phrases_present"},"metrics":{"wall_duration_ns":900000,"memory_ids":[1]},"quality_diagnostics":{"flags":[]}}]}
        (self.reports / "evaluation_20260101T000000Z.json").write_text(json.dumps(old), encoding="utf-8")
        (self.reports / "evaluation_20260102T000000Z.json").write_text(json.dumps(new), encoding="utf-8")
        status, result = self.get_json("/api/research/improvement")
        self.assertEqual(status, 200)
        self.assertEqual(result["method"], "exact_configuration_paired_case_comparison_v1")
        self.assertEqual(result["sample"]["comparable_case_pairs"], 1)
        pair = result["comparisons"][0]
        self.assertEqual(pair["structural_status"]["improved"], 1)
        self.assertEqual(pair["human_review"]["mean_score_delta"], 3.0)
        self.assertEqual(pair["evidence_refs"], ["evaluation_20260101T000000Z", "evaluation_20260102T000000Z"])
        status, _, body = self.request("GET", "/api/research/improvement?limit=1")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_query")

    def test_research_insights_endpoint_is_read_only_and_validates_query(self):
        status, _, goal = self.request("POST", "/api/research/goals",
            json.dumps({"title": "Insight API goal"}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 201)
        status, _, experiment = self.request("POST", "/api/research/experiments",
            json.dumps({"goal_id": goal["id"], "title": "Baseline", "hypothesis": "Baseline is repeatable"}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 201)
        status, result = self.get_json("/api/research/insights")
        self.assertEqual(status, 200)
        self.assertEqual(result["method"], "descriptive_research_history_v1")
        self.assertEqual(result["sample"]["experiment_count"], 1)
        self.assertEqual(result["coverage"]["experiments_without_evidence_link"], 1)
        self.assertEqual(self.get_json("/api/research/experiments?goal_id=" + str(goal["id"]))[1]["count"], 1)
        status, _, body = self.request("GET", "/api/research/insights?limit=1")
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_query")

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

    def test_explainable_memory_search_returns_ranked_diagnostics_without_injection(self):
        self.store.save("Local-first research architecture", ["architecture"])
        status, result = self.get_json("/api/memories/search?q=local-first")
        self.assertEqual(status, 200)
        self.assertEqual(result["ranking"], "lexical_heuristic_v1")
        self.assertFalse(result["memory_injection"])
        self.assertGreaterEqual(result["count"], 1)
        self.assertEqual(result["items"][0]["score_components"]["exact_phrase_content"], 100)
        self.assertIn("memory", result["items"][0])

    def test_explainable_memory_search_rejects_bad_query_parameters(self):
        for path in ("/api/memories/search", "/api/memories/search?q=%21%21%21",
                     "/api/memories/search?q=test&q=again",
                     "/api/memories/search?q=test&unknown=1",
                     "/api/memories/search?q=test&limit=101"):
            status, _, body = self.request("GET", path)
            self.assertEqual(status, 400, path)
            self.assertEqual(body["error"]["code"], "invalid_query")

    def test_memory_update_and_revision_history(self):
        status, _, updated = self.request("PUT", f"/api/memories/{self.memory.id}",
            json.dumps({"content": "Updated through API", "tags": ["api"], "expected_updated_at": self.memory.updated_at}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(updated["content"], "Updated through API")
        _, history = self.get_json(f"/api/memories/{self.memory.id}/history")
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["items"][0]["content"], "Explicit test memory")

    def test_memory_restore_endpoint_preserves_current_version(self):
        status, _, updated = self.request("PUT", f"/api/memories/{self.memory.id}",
            json.dumps({"content": "New content", "expected_updated_at": self.memory.updated_at}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        _, history = self.get_json(f"/api/memories/{self.memory.id}/history")
        revision_id = history["items"][0]["revision_id"]
        status, _, restored = self.request("POST", f"/api/memories/{self.memory.id}/restore",
            json.dumps({"revision_id": revision_id, "expected_updated_at": updated["updated_at"]}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(restored["content"], "Explicit test memory")
        _, new_history = self.get_json(f"/api/memories/{self.memory.id}/history")
        self.assertEqual(new_history["count"], 2)

    def test_memory_update_requires_concurrency_token(self):
        status, _, body = self.request("PUT", f"/api/memories/{self.memory.id}",
            json.dumps({"content": "no token"}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "invalid_request")

    def test_memory_update_rejects_invalid_fields_and_stale_snapshot(self):
        status, _, _ = self.request("PUT", f"/api/memories/{self.memory.id}",
            json.dumps({"content": "first edit", "expected_updated_at": self.memory.updated_at}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        status, _, body = self.request("PUT", f"/api/memories/{self.memory.id}",
            json.dumps({"content": "stale edit", "expected_updated_at": self.memory.updated_at}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 409)
        self.assertEqual(body["error"]["code"], "memory_conflict")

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

    def test_memory_informed_suggestions_are_read_only_and_use_explicit_memory_ids(self):
        _, goal = self.post_json("/api/research/goals", {"title": "Improve test memory reliability", "description": "Research planner tests"})
        status, result = self.post_json("/api/research/suggestions", {"goal_id": goal["id"], "memory_ids": [self.memory.id]})
        self.assertEqual(status, 200)
        self.assertEqual(result["selected_memory_ids"], [self.memory.id])
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["suggestions"][0]["supporting_memory"]["id"], self.memory.id)
        self.assertEqual(self.store.list_entries()[0].id, self.memory.id)
        _, experiments = self.get_json(f"/api/research/experiments?goal_id={goal['id']}")
        self.assertEqual(experiments["count"], 0)

    def test_memory_informed_suggestions_reject_invalid_or_unselected_memories(self):
        _, goal = self.post_json("/api/research/goals", {"title": "Suggestion validation"})
        for payload in ({"goal_id": goal["id"], "memory_ids": []},
                        {"goal_id": goal["id"], "memory_ids": [999]},
                        {"goal_id": goal["id"], "memory_ids": [self.memory.id, self.memory.id]},
                        {"goal_id": 999, "memory_ids": [self.memory.id]}):
            status, _, body = self.request("POST", "/api/research/suggestions",
                json.dumps(payload).encode(), {"Content-Type": "application/json"})
            self.assertIn(status, (400, 404))
            self.assertIn("error", body)

    def test_research_goal_and_experiment_api_flow(self):
        status, goal = self.post_json("/api/research/goals", {
            "title": "Improve planner reliability", "description": "Track offline evidence."
        })
        self.assertEqual(status, 201)
        self.assertEqual(goal["status"], "active")
        _, goals = self.get_json("/api/research/goals")
        self.assertEqual(goals["items"][0]["id"], goal["id"])
        status, experiment = self.post_json("/api/research/experiments", {
            "goal_id": goal["id"], "title": "Fixture regression", "hypothesis": "Tests catch parser regressions.",
            "method": "Run offline tests."
        })
        self.assertEqual(status, 201)
        self.assertEqual(experiment["status"], "planned")
        _, experiments = self.get_json(f"/api/research/experiments?goal_id={goal['id']}")
        self.assertEqual(experiments["count"], 1)
        status, _, updated = self.request("PUT", f"/api/research/experiments/{experiment['id']}/status",
            json.dumps({"status": "completed", "outcome": "All checks passed.", "notes": "Reviewed.",
                        "expected_updated_at": experiment["updated_at"]}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(updated["outcome"], "All checks passed.")

    def test_research_api_rejects_unknown_fields_missing_goal_and_stale_updates(self):
        status, _, body = self.request("POST", "/api/research/goals",
            json.dumps({"title": "Valid", "unexpected": True}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        status, _, body = self.request("POST", "/api/research/experiments",
            json.dumps({"goal_id": 9999, "title": "Orphan", "hypothesis": "No parent."}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 404)
        _, goal = self.post_json("/api/research/goals", {"title": "Concurrency"})
        status, _, updated = self.request("PUT", f"/api/research/goals/{goal['id']}/status",
            json.dumps({"status": "paused", "expected_updated_at": goal["updated_at"]}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        status, _, body = self.request("PUT", f"/api/research/goals/{goal['id']}/status",
            json.dumps({"status": "completed", "expected_updated_at": goal["updated_at"]}).encode(),
            {"Content-Type": "application/json"})
        self.assertEqual(status, 409)
        self.assertEqual(body["error"]["code"], "research_conflict")

    def _write_evidence_report(self):
        report_id = "evaluation_20261229T190046Z"
        payload = {
            "created_at": "2026-12-29T19:00:46+00:00", "evaluation_type": "local_planner_sequential",
            "model": "qwen2.5:0.5b", "execution_performed": True,
            "summary": {"total_cases": 2, "valid_plans": 1, "failed_cases": 1, "human_scored_cases": 0},
            "results": [
                {"case_id": "case-a", "status": "valid_plan", "metrics": {"wall_duration_ns": 1000000000},
                 "requirement_check": {"status": "all_phrases_present"}, "quality_diagnostics": {"flags": ["heuristic_flag"]},
                 "human_review": {"scored": False}},
                {"case_id": "case-b", "status": "failed", "metrics": {"wall_duration_ns": 3000000000},
                 "requirement_check": {"status": "unavailable"}, "quality_diagnostics": {"flags": []},
                 "human_review": {"scored": False}},
            ],
        }
        (self.reports / f"{report_id}.json").write_text(json.dumps(payload), encoding="utf-8")
        return report_id

    def test_evidence_link_api_and_aggregated_summary(self):
        _, goal = self.post_json("/api/research/goals", {"title": "Evidence summary"})
        _, experiment = self.post_json("/api/research/experiments", {
            "goal_id": goal["id"], "title": "Link report", "hypothesis": "Selected cases provide measurable evidence."
        })
        report_id = self._write_evidence_report()
        status, link = self.post_json(f"/api/research/experiments/{experiment['id']}/evidence", {
            "report_id": report_id, "case_ids": ["case-a", "case-b"], "note": "Both outcomes matter."
        })
        self.assertEqual(status, 201)
        self.assertEqual(link["case_ids"], ["case-a", "case-b"])
        _, result = self.get_json(f"/api/research/experiments/{experiment['id']}/evidence")
        summary = result["items"][0]["summary"]
        self.assertEqual(summary["selected_case_count"], 2)
        self.assertEqual(summary["valid_plans"], 1)
        self.assertEqual(summary["failed_cases"], 1)
        self.assertEqual(summary["exact_phrase_all_present"], 1)
        self.assertEqual(summary["mean_wall_duration_ms"], 2000.0)
        self.assertIn("heuristic_flag", summary["quality_flags"])
        self.assertEqual(result["method"], "redacted_report_case_aggregation_v1")

    def test_evidence_link_rejects_missing_report_unknown_case_and_duplicates(self):
        _, goal = self.post_json("/api/research/goals", {"title": "Evidence validation"})
        _, experiment = self.post_json("/api/research/experiments", {
            "goal_id": goal["id"], "title": "Evidence", "hypothesis": "Invalid links are rejected."
        })
        path = f"/api/research/experiments/{experiment['id']}/evidence"
        status, _, _ = self.request("POST", path, json.dumps({"report_id": "evaluation_20261229T190046Z", "case_ids": ["case-a"]}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 404)
        report_id = self._write_evidence_report()
        status, _, _ = self.request("POST", path, json.dumps({"report_id": report_id, "case_ids": ["missing"]}).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 400)
        payload = {"report_id": report_id, "case_ids": ["case-a"]}
        self.assertEqual(self.request("POST", path, json.dumps(payload).encode(), {"Content-Type": "application/json"})[0], 201)
        status, _, body = self.request("POST", path, json.dumps(payload).encode(), {"Content-Type": "application/json"})
        self.assertEqual(status, 409)
        self.assertEqual(body["error"]["code"], "research_conflict")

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


    def test_errors_use_consistent_json_envelope(self):
        status, headers, body = self.request("GET", "/missing")
        self.assertEqual(status, 404)
        self.assertEqual(body["error"]["code"], "not_found")
        self.assertIn("message", body["error"])
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")

    def test_unsupported_methods_return_405_and_allow_header(self):
        for method in ("PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"):
            with self.subTest(method=method):
                path = "/api/plans" if method == "PUT" else "/api/memories"
                status, headers, body = self.request(method, path)
                self.assertEqual(status, 405)
                self.assertEqual(headers.get("Allow"), "GET, POST, PUT")
                if method != "HEAD":
                    self.assertEqual(body["error"]["code"], "method_not_allowed")

    def test_memory_query_rejects_unknown_duplicate_and_out_of_range_parameters(self):
        for path in (
            "/api/memories?unexpected=1",
            "/api/memories?limit=1&limit=2",
            "/api/memories?limit=101",
            "/api/memories?offset=-1",
        ):
            with self.subTest(path=path):
                status, _, body = self.request("GET", path)
                self.assertEqual(status, 400)
                self.assertEqual(body["error"]["code"], "invalid_query")

    def test_plan_rejects_non_finite_timeout(self):
        request = Request(
            self.base + "/api/plans",
            data=b'{"goal":"A goal","timeout":NaN}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)
        body = json.loads(caught.exception.read())
        self.assertEqual(body["error"]["code"], "invalid_request")
        caught.exception.close()

    def test_plan_rejects_duplicate_json_keys(self):
        request = Request(
            self.base + "/api/plans",
            data=b'{"goal":"first","goal":"second"}',
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as caught:
            urlopen(request, timeout=2)
        self.assertEqual(caught.exception.code, 400)
        body = json.loads(caught.exception.read())
        self.assertEqual(body["error"]["code"], "invalid_request")
        caught.exception.close()

    def test_no_cross_origin_access_headers_are_emitted(self):
        status, headers, _ = self.request("GET", "/health", headers={"Origin": "https://example.invalid"})
        self.assertEqual(status, 200)
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))

    def test_public_bind_address_is_rejected(self):
        with self.assertRaises(ValueError):
            serve("0.0.0.0", 8765)


if __name__ == "__main__":
    unittest.main()
