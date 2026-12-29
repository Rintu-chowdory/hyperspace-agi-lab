import unittest

from hyperspace_lab.research_intelligence import analyze_research_history, recommend_research_priorities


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

    def test_priorities_are_ranked_explainable_and_advisory(self):
        goals = [
            {"id": 1, "title": "No baseline", "status": "active"},
            {"id": 2, "title": "Completed work", "status": "active"},
            {"id": 3, "title": "Paused goal", "status": "paused"},
        ]
        experiments = [
            {"id": 20, "goal_id": 2, "status": "completed", "outcome": "", "has_evidence": False},
            {"id": 21, "goal_id": 2, "status": "completed", "outcome": "Observed result", "has_evidence": True},
        ]
        evidence = [
            {"experiment_id": 21, "report_id": "evaluation_a", "available": True,
             "summary": {"quality_flags": ["malformed_output"]}},
            {"experiment_id": 21, "report_id": "evaluation_b", "available": True,
             "summary": {"quality_flags": ["malformed_output"]}},
        ]
        result = recommend_research_priorities(goals, experiments, evidence)
        self.assertEqual(result["method"], "explainable_rule_priority_v1")
        self.assertEqual(result["recommendations"][0]["kind"], "baseline_experiment_gap")
        self.assertEqual(result["recommendations"][0]["priority_score"], 75)
        kinds = {item["kind"] for item in result["recommendations"]}
        self.assertIn("completed_without_evidence", kinds)
        self.assertIn("completed_without_outcome", kinds)
        self.assertIn("recurring_diagnostic_flag", kinds)
        self.assertNotIn("baseline_experiment_gap", {item["kind"] for item in result["recommendations"] if item["goal"]["id"] == 3})
        self.assertEqual(len({item["id"] for item in result["recommendations"]}), len(result["recommendations"]))
        for item in result["recommendations"]:
            self.assertTrue(item["approval_required"])
            self.assertFalse(item["automatic_action"])
            self.assertTrue(item["reasons"])
            self.assertTrue(item["score_components"])

    def test_priority_scores_have_stable_order_and_missing_evidence_is_not_negative(self):
        result = recommend_research_priorities(
            [{"id": 1, "title": "Goal", "status": "active"}],
            [{"id": 4, "goal_id": 1, "status": "completed", "outcome": "done"}],
            [{"experiment_id": 4, "report_id": "evaluation_missing", "available": False}],
        )
        self.assertEqual(result["recommendations"][0]["kind"], "unavailable_evidence")
        self.assertIn("not a negative result", " ".join(result["limitations"]))
        self.assertEqual(result["recommendations"][0]["evidence_refs"][0]["report_id"], "evaluation_missing")

    def test_empty_history_is_safe_and_read_only(self):
        result = analyze_research_history([], [], [])
        self.assertEqual(result["sample"]["experiment_count"], 0)
        self.assertEqual(result["recurring_diagnostic_flags"], [])
        self.assertEqual(result["recurring_outcome_terms"], [])
        self.assertEqual(result["method"], "descriptive_research_history_v1")


if __name__ == "__main__":
    unittest.main()
