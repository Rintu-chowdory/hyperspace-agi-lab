import unittest

from hyperspace_lab.research_intelligence import analyze_research_history


class ResearchIntelligenceTests(unittest.TestCase):
    def test_aggregates_statuses_and_goal_coverage(self):
        result = analyze_research_history(
            [{"id": 1, "title": "Goal A", "status": "active"},
             {"id": 2, "title": "Goal B", "status": "paused"}],
            [{"id": 10, "goal_id": 1, "status": "completed", "outcome": "Baseline stable", "has_evidence": True},
             {"id": 11, "goal_id": 1, "status": "planned", "outcome": "", "has_evidence": False}],
            [],
        )
        self.assertEqual(result["sample"]["experiment_count"], 2)
        self.assertEqual(result["experiment_status_counts"], {"completed": 1, "planned": 1})
        self.assertEqual(result["coverage"]["goals_without_experiments"], 1)
        self.assertEqual(result["coverage"]["experiments_without_outcome"], 1)
        self.assertEqual(result["coverage"]["experiments_without_evidence_link"], 1)

    def test_only_repeated_flags_and_outcome_terms_are_reported(self):
        evidence = [
            {"available": True, "summary": {"selected_case_count": 2, "quality_flags": ["timeout", "malformed"]}},
            {"available": True, "summary": {"selected_case_count": 3, "quality_flags": ["timeout"]}},
            {"available": False, "summary": None},
        ]
        experiments = [
            {"id": 1, "goal_id": 1, "status": "completed", "outcome": "Latency improved baseline", "has_evidence": True},
            {"id": 2, "goal_id": 1, "status": "completed", "outcome": "Baseline latency stable", "has_evidence": True},
        ]
        result = analyze_research_history([], experiments, evidence)
        self.assertEqual(result["sample"]["available_evidence_link_count"], 2)
        self.assertEqual(result["sample"]["unavailable_evidence_link_count"], 1)
        self.assertEqual(result["sample"]["selected_case_count_across_links"], 5)
        self.assertEqual(result["recurring_diagnostic_flags"], [{"flag": "timeout", "link_count": 2}])
        self.assertTrue(any(item["term"] == "baseline" for item in result["recurring_outcome_terms"]))
        self.assertIn("not sentiment", " ".join(result["interpretation"]))

    def test_empty_history_is_safe_and_read_only(self):
        result = analyze_research_history([], [], [])
        self.assertEqual(result["sample"]["experiment_count"], 0)
        self.assertEqual(result["recurring_diagnostic_flags"], [])
        self.assertEqual(result["recurring_outcome_terms"], [])
        self.assertEqual(result["method"], "descriptive_research_history_v1")


if __name__ == "__main__":
    unittest.main()
