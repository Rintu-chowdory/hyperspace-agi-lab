import json
import unittest
from unittest.mock import patch

from hyperspace_lab.client import GenerationResult
from hyperspace_lab.planner import Planner, PlanningError, parse_plan_response


VALID = {
    "summary": "Build and verify a small local dashboard.",
    "tasks": [
        {
            "title": "Define the interface",
            "description": "List the pages and their responsibilities.",
            "success_criteria": "A short page and route specification exists.",
        },
        {
            "title": "Build a prototype",
            "description": "Implement a static prototype without connecting private data.",
            "success_criteria": "The prototype starts locally and its main views render.",
        },
    ],
    "assumptions": ["The first version runs locally."],
    "risks": ["The small model may omit details."],
}


class PlanParsingTests(unittest.TestCase):
    def test_valid_plan_is_structured_and_never_marks_execution(self):
        plan = parse_plan_response(json.dumps(VALID), goal="Build a dashboard", model="qwen2.5:0.5b", memory_ids=[1])
        data = plan.to_dict()
        self.assertEqual(len(plan.tasks), 2)
        self.assertEqual(data["memory_ids"], [1])
        self.assertFalse(data["execution_performed"])


    def test_compact_labeled_response_is_accepted_for_small_models(self):
        response = (
            "SUMMARY: Local dashboard prototype\n"
            "TASK: Define dashboard views\n"
            "DESCRIPTION: List pages and data needs\n"
            "SUCCESS: View specification is reviewed\n"
            "ASSUMPTIONS: none\nRISKS: none"
        )
        plan = parse_plan_response(response, goal="Build dashboard", model="qwen2.5:0.5b")
        self.assertEqual(plan.tasks[0].title, "Define dashboard views")
        self.assertEqual(plan.assumptions, ())
        self.assertEqual(plan.risks, ())


    def test_overlong_labeled_task_title_is_bounded_and_flagged(self):
        response = (
            "SUMMARY: Build dashboard\n"
            "TASK: " + "Create a comprehensive dashboard plan " * 8 + "\n"
            "DESCRIPTION: Define a reviewable next step\n"
            "SUCCESS: Human reviews the result\n"
            "ASSUMPTIONS: none\nRISKS: none"
        )
        plan = parse_plan_response(response, goal="Build dashboard", model="qwen2.5:0.5b")
        self.assertLessEqual(len(plan.tasks[0].title), 100)
        self.assertIn("Some plan fields used safe defaults or were shortened to fit limits.", plan.assumptions)

    def test_partial_labeled_response_uses_safe_defaults(self):
        response = "SUMMARY: Build a local dashboard\nTASK: Create dashboard\nSUCCESS: Dashboard successfully created"
        plan = parse_plan_response(response, goal="Build dashboard", model="qwen2.5:0.5b")
        self.assertEqual(plan.tasks[0].success_criteria, "A human verifies the proposed result.")
        self.assertIn("Some plan fields used safe defaults or were shortened to fit limits.", plan.assumptions)
        self.assertIn("Review the model output before acting.", plan.risks)

    def test_invalid_json_is_rejected(self):
        with self.assertRaises(PlanningError):
            parse_plan_response("not json", goal="x", model="test")

    def test_empty_or_excessive_tasks_are_rejected(self):
        for tasks in ([], VALID["tasks"] * 5):
            payload = dict(VALID, tasks=tasks)
            with self.assertRaises(PlanningError):
                parse_plan_response(json.dumps(payload), goal="x", model="test")

    def test_missing_task_fields_are_rejected(self):
        payload = dict(VALID, tasks=[{"title": "Only a title"}])
        with self.assertRaises(PlanningError):
            parse_plan_response(json.dumps(payload), goal="x", model="test")

    def test_assumptions_and_risks_are_bounded_lists(self):
        payload = dict(VALID, risks="not a list")
        with self.assertRaises(PlanningError):
            parse_plan_response(json.dumps(payload), goal="x", model="test")


class PlannerTests(unittest.TestCase):
    def test_planner_sends_bounded_prompt_and_returns_validated_plan(self):
        client = unittest.mock.Mock()
        client.generate.return_value = GenerationResult(
            model="qwen2.5:0.5b", response=json.dumps(VALID), done=True, total_duration_ns=123
        )
        planner = Planner(client)
        plan = planner.create_plan("Build a local dashboard", max_tokens=200)
        self.assertEqual(plan.goal, "Build a local dashboard")
        self.assertEqual(plan.model, "qwen2.5:0.5b")
        self.assertFalse(plan.to_dict()["execution_performed"])
        sent_prompt = client.generate.call_args.kwargs["prompt"]
        self.assertIn("Do not include code, commands, or claims", sent_prompt)
        self.assertIn("EXACTLY these six labeled lines", sent_prompt)
        self.assertIn("checkable outcome", sent_prompt)
        self.assertIn("no JSON or Markdown", sent_prompt)
        self.assertFalse(client.generate.call_args.kwargs.get("json_mode", False))
        self.assertEqual(client.generate.call_args.kwargs["num_ctx"], 1024)
        self.assertEqual(client.generate.call_args.kwargs["num_batch"], 64)
        self.assertEqual(client.generate.call_args.kwargs["num_thread"], 2)

    def test_requirements_are_included_as_explicit_constraints(self):
        client = unittest.mock.Mock()
        client.generate.return_value = GenerationResult(
            model="qwen2.5:0.5b", response=json.dumps(VALID), done=True, total_duration_ns=123
        )
        Planner(client).create_plan("Improve tests", requirements=["API compatibility", "regression tests"])
        prompt = client.generate.call_args.kwargs["prompt"]
        self.assertIn("REQUIREMENTS (include these exact phrases", prompt)
        self.assertIn("API compatibility", prompt)
        self.assertIn("regression tests", prompt)

    def test_requirements_are_bounded(self):
        planner = Planner(unittest.mock.Mock())
        with self.assertRaises(ValueError):
            planner.create_plan("Goal", requirements=["x" * 121])
        with self.assertRaises(ValueError):
            planner.create_plan("Goal", requirements=["ok"] * 11)

    def test_goal_validation(self):
        planner = Planner(unittest.mock.Mock())
        with self.assertRaises(ValueError):
            planner.create_plan(" ")
        with self.assertRaises(ValueError):
            planner.create_plan("x" * 4001)


if __name__ == "__main__":
    unittest.main()
