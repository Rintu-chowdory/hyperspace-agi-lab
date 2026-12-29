
import json
import unittest
from hyperspace_lab.client import GenerationResult
from hyperspace_lab.planner import Planner, PlanningError, parse_plan_response

VALID = {
    "summary": "Build and verify a small local dashboard.",
    "tasks": [
        {"title": "Define the interface", "description": "List the pages and their responsibilities.", "success_criteria": "A short page and route specification exists."},
        {"title": "Build a prototype", "description": "Implement a static prototype without connecting private data.", "success_criteria": "The prototype starts locally and its main views render."},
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
        self.assertEqual(data["tasks"][0]["requirement_ids"], [])

    def test_labeled_two_task_response_maps_all_requirement_ids(self):
        response = "\n".join([
            "TASK_1: Define dashboard data boundaries",
            "DESCRIPTION_1: Specify separate data access and local-only storage boundaries",
            "SUCCESS_1: A reviewed data-flow specification lists local storage paths",
            "COVERS_1: R1,R2",
            "TASK_2: Verify dashboard behavior",
            "DESCRIPTION_2: Add checks for status, memory count, and experiment results",
            "SUCCESS_2: Automated tests verify all three views without network access",
            "COVERS_2: R3",
            "ASSUMPTIONS: Existing local data sources are available",
            "RISKS: Data formats may change",
        ])
        plan = parse_plan_response(response, goal="Build dashboard", model="test", expected_requirement_ids=["R1", "R2", "R3"])
        self.assertEqual(len(plan.tasks), 2)
        self.assertEqual(plan.tasks[0].requirement_ids, ("R1", "R2"))
        self.assertEqual(plan.tasks[1].requirement_ids, ("R3",))

    def test_unlabeled_extra_content_is_rejected(self):
        response = "Here is your plan:\\nSUMMARY: Plan\\nTASK_1: First\\nDESCRIPTION_1: Do first\\nSUCCESS_1: First artifact exists\\nCOVERS_1: none"
        with self.assertRaisesRegex(PlanningError, "Unexpected content"):
            parse_plan_response(response, goal="x", model="test")

    def test_markdown_wrapped_response_is_normalized_but_still_validated(self):
        response = """- **TASK_1**: Define local data access
- **DESCRIPTION_1**: Separate project data from interface code.
- **SUCCESS_1**: Data access tests pass.
- **COVERS_1**: R1: separate data access, R2: local-only

- **TASK_2**: Verify dashboard behavior
- **DESCRIPTION_2**: Check displayed status and saved results.
- **SUCCESS_2**: Dashboard verification tests pass.
- **COVERS_2**: R3: verification, R4: proposal only"""
        plan = parse_plan_response(response, goal="Build dashboard", model="test", expected_requirement_ids=["R1", "R2", "R3", "R4"])
        self.assertTrue(plan.summary.startswith("Two-task proposal for:"))
        self.assertEqual(plan.tasks[0].requirement_ids, ("R1", "R2"))
        self.assertEqual(plan.tasks[1].requirement_ids, ("R3", "R4"))

    def test_missing_task_block_is_rejected(self):
        response = "SUMMARY: Plan\nTASK_1: First\nDESCRIPTION_1: Do first\nSUCCESS_1: First artifact exists\nCOVERS_1: none"
        with self.assertRaisesRegex(PlanningError, "2-4"):
            parse_plan_response(response, goal="x", model="test")

    def test_missing_task_field_is_rejected_without_defaults(self):
        response = "SUMMARY: Plan\nTASK_1: First\nDESCRIPTION_1: Do first\nSUCCESS_1: First artifact exists\nCOVERS_1: none\nTASK_2: Second\nSUCCESS_2: Second artifact exists\nCOVERS_2: none"
        with self.assertRaisesRegex(PlanningError, "tasks\\[2\\]\\.description"):
            parse_plan_response(response, goal="x", model="test")

    def test_unknown_requirement_id_is_rejected(self):
        payload = dict(VALID)
        payload["tasks"] = [dict(VALID["tasks"][0], requirement_ids=["R1"]), dict(VALID["tasks"][1], requirement_ids=["R9"])]
        with self.assertRaisesRegex(PlanningError, "unknown requirement"):
            parse_plan_response(json.dumps(payload), goal="x", model="test", expected_requirement_ids=["R1", "R2"])

    def test_missing_requirement_coverage_is_rejected(self):
        payload = dict(VALID)
        payload["tasks"] = [dict(VALID["tasks"][0], requirement_ids=["R1"]), dict(VALID["tasks"][1], requirement_ids=[])]
        with self.assertRaisesRegex(PlanningError, "at least one requirement"):
            parse_plan_response(json.dumps(payload), goal="x", model="test", expected_requirement_ids=["R1", "R2"])

    def test_duplicate_requirement_mapping_is_rejected(self):
        payload = dict(VALID)
        payload["tasks"] = [dict(VALID["tasks"][0], requirement_ids=["R1"]), dict(VALID["tasks"][1], requirement_ids=["R1"])]
        with self.assertRaisesRegex(PlanningError, "more than once"):
            parse_plan_response(json.dumps(payload), goal="x", model="test", expected_requirement_ids=["R1"])

    def test_json_requirement_coverage_is_validated(self):
        payload = dict(VALID)
        payload["tasks"] = [dict(VALID["tasks"][0], requirement_ids=["R1"]), dict(VALID["tasks"][1], requirement_ids=["R2"])]
        plan = parse_plan_response(json.dumps(payload), goal="x", model="test", expected_requirement_ids=["R1", "R2"])
        self.assertEqual(plan.tasks[1].requirement_ids, ("R2",))

    def test_duplicate_requirement_input_is_rejected(self):
        with self.assertRaisesRegex(PlanningError, "unique"):
            parse_plan_response(json.dumps(VALID), goal="x", model="test", expected_requirement_ids=["R1", "R1"])

    def test_invalid_json_is_rejected(self):
        with self.assertRaises(PlanningError):
            parse_plan_response("not json", goal="x", model="test")

    def test_task_count_outside_two_to_four_is_rejected(self):
        for tasks in ([], VALID["tasks"][:1], VALID["tasks"] * 3):
            with self.assertRaises(PlanningError):
                parse_plan_response(json.dumps(dict(VALID, tasks=tasks)), goal="x", model="test")

    def test_missing_task_fields_are_rejected(self):
        payload = dict(VALID, tasks=[{"title": "Only a title"}, VALID["tasks"][1]])
        with self.assertRaises(PlanningError):
            parse_plan_response(json.dumps(payload), goal="x", model="test")

    def test_duplicate_task_titles_are_rejected(self):
        payload = dict(VALID)
        payload["tasks"] = [dict(VALID["tasks"][0]), dict(VALID["tasks"][1], title=VALID["tasks"][0]["title"])]
        with self.assertRaisesRegex(PlanningError, "duplicate task titles"):
            parse_plan_response(json.dumps(payload), goal="x", model="test")

    def test_assumptions_and_risks_are_bounded_lists(self):
        with self.assertRaises(PlanningError):
            parse_plan_response(json.dumps(dict(VALID, risks="not a list")), goal="x", model="test")

class PlannerTests(unittest.TestCase):
    def test_planner_sends_strict_task_protocol_and_returns_validated_plan(self):
        from unittest.mock import Mock
        client = Mock()
        response = dict(VALID)
        response["tasks"] = [dict(VALID["tasks"][0], requirement_ids=["R1"]), dict(VALID["tasks"][1], requirement_ids=["R2"])]
        client.generate.return_value = GenerationResult(model="qwen2.5:0.5b", response=json.dumps(response), done=True, total_duration_ns=123)
        plan = Planner(client).create_plan("Build a local dashboard", max_tokens=220, requirements=["local-only", "verification"])
        self.assertEqual(len(plan.tasks), 2)
        prompt = client.generate.call_args.kwargs["prompt"]
        self.assertIn("Return ONLY these 8 labeled lines", prompt)
        self.assertIn("COVERS_1: R1", prompt)
        self.assertIn("COVERS_2: R2", prompt)
        self.assertLess(len(prompt), 1000)
        self.assertIn("R1: local-only", prompt)
        self.assertIn("R2: verification", prompt)
        self.assertIn("do not invent IDs", prompt)
        self.assertIn("claims of completed work", prompt)
        self.assertFalse(client.generate.call_args.kwargs.get("json_mode", False))
        self.assertEqual(client.generate.call_args.kwargs["num_ctx"], 768)
        self.assertEqual(client.generate.call_args.kwargs["num_batch"], 64)
        self.assertEqual(client.generate.call_args.kwargs["num_thread"], 2)

    def test_planner_error_retains_bounded_model_response_for_diagnostics(self):
        from unittest.mock import Mock
        client = Mock()
        client.generate.return_value = GenerationResult(model="qwen2.5:0.5b", response="Unexpected preface\n" + "x" * 2000, done=True, total_duration_ns=456)
        with self.assertRaises(PlanningError) as caught:
            Planner(client).create_plan("Build dashboard", max_tokens=128)
        self.assertEqual(caught.exception.response_excerpt, "Unexpected preface\n" + "x" * (1200 - len("Unexpected preface\n")))
        self.assertEqual(caught.exception.inference_duration_ns, 456)

    def test_requirements_are_bounded_and_unique(self):
        from unittest.mock import Mock
        planner = Planner(Mock())
        with self.assertRaises(ValueError): planner.create_plan("Goal", requirements=["x" * 121])
        with self.assertRaises(ValueError): planner.create_plan("Goal", requirements=["ok"] * 11)
        with self.assertRaises(ValueError): planner.create_plan("Goal", requirements=["same", "same"])

    def test_goal_validation(self):
        from unittest.mock import Mock
        planner = Planner(Mock())
        with self.assertRaises(ValueError): planner.create_plan(" ")
        with self.assertRaises(ValueError): planner.create_plan("x" * 4001)

if __name__ == "__main__":
    unittest.main()
