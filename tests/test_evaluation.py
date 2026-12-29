import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from hyperspace_lab.evaluation import evaluate_case, load_cases, run_evaluation
from hyperspace_lab.planner import Plan, PlanTask, PlanningError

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
        diagnostics = report["results"][0]["quality_diagnostics"]
        self.assertTrue(diagnostics["review_required"])
        self.assertIn("one_or_more_required_phrases_missing", diagnostics["flags"])
        self.assertEqual(diagnostics["task_count"], 1)
        self.assertFalse(diagnostics["task_count_within_range"])
        self.assertIn("task_count_outside_required_range", diagnostics["flags"])
        self.assertEqual(diagnostics["method"], "deterministic_heuristics_only_not_semantic_quality_scoring")

    def test_quality_diagnostics_flag_fallback_and_vague_success(self):
        planner = Mock()
        planner.create_plan.return_value = Plan(
            goal="Build dashboard", summary="Plan dashboard",
            tasks=(PlanTask("Build", "Create a dashboard", "A human verifies the proposed result."),),
            assumptions=("Some plan fields used safe defaults or were shortened to fit limits.",),
            risks=("Review the model output before acting.",),
            model="qwen2.5:0.5b", memory_ids=(),
        )
        result = evaluate_case({"id": "x", "goal": "Build dashboard"}, planner,
                               model="qwen2.5:0.5b", max_tokens=96, timeout=120)
        diagnostics = result["quality_diagnostics"]
        self.assertTrue(diagnostics["fallbacks_or_truncation_detected"])
        self.assertEqual(diagnostics["possibly_vague_success_criteria"], ["Build"])
        self.assertIn("model_output_used_safe_defaults_or_truncation", diagnostics["flags"])

    def test_failed_case_preserves_bounded_model_response_diagnostics(self):
        planner = Mock()
        error = PlanningError("malformed output")
        error.response_excerpt = "Echoed goal text"
        error.inference_duration_ns = 987
        planner.create_plan.side_effect = error
        result = evaluate_case({"id": "x", "goal": "test"}, planner,
                               model="qwen2.5:0.5b", max_tokens=96, timeout=120)
        self.assertEqual(result["model_response_excerpt"], "Echoed goal text")
        self.assertEqual(result["model_inference_duration_ns"], 987)

    def test_failed_case_is_recorded_without_aborting_report(self):
        planner = Mock()
        planner.create_plan.side_effect = RuntimeError("offline")
        result = evaluate_case({"id": "x", "goal": "test"}, planner,
                               model="qwen2.5:0.5b", max_tokens=96, timeout=120)
        self.assertEqual(result["status"], "failed")
        self.assertIn("offline", result["error"])

if __name__ == "__main__":
    unittest.main()
