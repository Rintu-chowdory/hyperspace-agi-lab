import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from hyperspace_lab.evaluation import evaluate_case, load_cases, run_evaluation
from hyperspace_lab.planner import Plan, PlanTask

class EvaluationTests(unittest.TestCase):
    def test_load_cases_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.json"
            path.write_text(json.dumps({"cases": [
                {"id": "same", "goal": "one"}, {"id": "same", "goal": "two"}
            ]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                load_cases(path)

    def test_run_evaluation_records_metrics_and_requires_human_review(self):
        planner = Mock()
        planner.create_plan.return_value = Plan(
            goal="Build a dashboard", summary="Plan dashboard",
            tasks=(PlanTask("Design", "Define layout", "Review layout"),),
            assumptions=(), risks=(), model="qwen2.5:0.5b", memory_ids=(),
            inference_duration_ns=123,
        )
        report = run_evaluation(
            [{"id": "dashboard", "goal": "Build a dashboard", "expected_properties": ["local", "verification"]}],
            planner, model="qwen2.5:0.5b", max_tokens=96, timeout=120,
        )
        self.assertEqual(report["summary"]["valid_plans"], 1)
        self.assertFalse(report["results"][0]["human_review"]["scored"])
        self.assertIsNone(report["results"][0]["human_review"]["score_0_to_10"])
        self.assertGreater(report["results"][0]["metrics"]["wall_duration_ns"], 0)
        self.assertFalse(report["execution_performed"])
        self.assertEqual(report["results"][0]["requirement_check"]["status"], "needs_human_review")
        self.assertEqual(report["results"][0]["requirement_check"]["missing_phrases"], ["local", "verification"])

    def test_failed_case_is_recorded_without_aborting_report(self):
        planner = Mock()
        planner.create_plan.side_effect = RuntimeError("offline")
        result = evaluate_case({"id": "x", "goal": "test"}, planner,
                               model="qwen2.5:0.5b", max_tokens=96, timeout=120)
        self.assertEqual(result["status"], "failed")
        self.assertIn("offline", result["error"])

if __name__ == "__main__":
    unittest.main()
