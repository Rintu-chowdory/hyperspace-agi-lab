import unittest

from hyperspace_lab.suggestions import suggest_experiments


class SuggestionTests(unittest.TestCase):
    def test_suggestions_use_only_supplied_memories_and_explain_lexical_matches(self):
        result = suggest_experiments(
            {"id": 4, "title": "Improve local planner reliability", "description": "Track research tests"},
            [{"id": 7, "content": "Local planner tests should track reliability", "tags": ["research"]}],
            [],
        )
        self.assertEqual(result["selected_memory_ids"], [7])
        self.assertEqual(result["suggestions"][0]["memory_id"], 7)
        self.assertIn("local", result["suggestions"][0]["matched_goal_terms"])
        self.assertIn("lexical", result["method"])
        self.assertTrue(any("not semantic" in item for item in result["limitations"]))

    def test_suggestions_are_bounded_and_do_not_claim_memory_is_true(self):
        memories = [{"id": i, "content": f"Observation {i} about planner tests", "tags": []} for i in range(1, 8)]
        result = suggest_experiments({"id": 1, "title": "Planner tests"}, memories, [])
        self.assertEqual(result["count"], 5)
        self.assertIn("not as a verified fact", result["suggestions"][0]["why_suggested"])


if __name__ == "__main__":
    unittest.main()
