import unittest

from hyperspace_lab.research_intelligence import analyze_research_history, recommend_research_priorities, build_research_orchestration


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


    def test_orchestration_builds_reviewable_cycle_without_actions(self):
        goals = [{"id": 1, "title": "Improve planner reliability", "description": "", "status": "active"}]
        priorities = recommend_research_priorities(goals, [], [])
        result = build_research_orchestration(goals, [], priorities)
        self.assertEqual(result["method"], "deterministic_human_gated_research_cycle_v1")
        self.assertEqual(result["sample"]["cycle_draft_count"], 1)
        cycle = result["cycles"][0]
        self.assertIn("baseline", cycle["research_question"].lower())
        self.assertTrue(cycle["approval_required"])
        self.assertFalse(cycle["automatic_action"])
        self.assertFalse(cycle["execution_ready"])
        self.assertTrue(result["safety"]["read_only"])
        self.assertFalse(result["safety"]["model_inference"])
        self.assertFalse(result["safety"]["experiment_execution"])

    def test_empty_history_is_safe_and_read_only(self):
        result = analyze_research_history([], [], [])
        self.assertEqual(result["sample"]["experiment_count"], 0)
        self.assertEqual(result["recurring_diagnostic_flags"], [])
        self.assertEqual(result["recurring_outcome_terms"], [])
        self.assertEqual(result["method"], "descriptive_research_history_v1")


if __name__ == "__main__":
    unittest.main()

class AdaptiveImprovementTests(unittest.TestCase):
    def test_compares_only_exact_configuration_and_matching_case_ids(self):
        from hyperspace_lab.research_intelligence import analyze_adaptive_improvement
        base = {"evaluation_type":"local_planner_sequential", "model":"qwen2.5:0.5b", "max_tokens":96, "timeout_seconds":120.0}
        reports = [
            {**base, "id":"old", "created_at":"2026-01-01", "cases":[
                {"case_id":"a", "status":"failed", "requirement_check":"needs_human_review", "quality_flags":["timeout"], "human_score":4, "case_definition_fingerprint":"same", "memory_ids":[1]},
                {"case_id":"b", "status":"valid_plan", "requirement_check":"all_phrases_present", "quality_flags":[], "case_definition_fingerprint":"same", "memory_ids":[1]}]},
            {**base, "id":"new", "created_at":"2026-01-02", "cases":[
                {"case_id":"a", "status":"valid_plan", "requirement_check":"all_phrases_present", "quality_flags":[], "human_score":7, "case_definition_fingerprint":"same", "memory_ids":[1]},
                {"case_id":"c", "status":"failed", "requirement_check":"needs_human_review", "quality_flags":["timeout"], "case_definition_fingerprint":"same", "memory_ids":[1]}]},
            {**base, "id":"other-model", "created_at":"2026-01-03", "model":"llama3.2:latest", "cases":[
                {"case_id":"a", "status":"failed"}]},
        ]
        result = analyze_adaptive_improvement(reports)
        self.assertEqual(result["sample"]["compatible_report_pairs"], 1)
        self.assertEqual(result["sample"]["comparable_case_pairs"], 1)
        pair = result["comparisons"][0]
        self.assertEqual(pair["structural_status"], {"improved":1,"regressed":0,"unchanged":0})
        self.assertEqual(pair["exact_phrase_check"]["improved"], 1)
        self.assertEqual(pair["human_review"]["mean_score_delta"], 3.0)
        self.assertEqual(pair["sample"]["previous_only_cases"], 1)
        self.assertEqual(pair["sample"]["current_only_cases"], 1)
        self.assertEqual(pair["sample"]["same_id_but_incompatible_definition_or_memory_context"], 0)
        self.assertEqual(pair["evidence_refs"], ["old", "new"])

    def test_does_not_compare_different_token_or_timeout_settings(self):
        from hyperspace_lab.research_intelligence import analyze_adaptive_improvement
        base = {"evaluation_type":"local_planner_sequential", "model":"qwen", "timeout_seconds":120.0,
                "cases":[{"case_id":"same", "status":"failed"}]}
        result = analyze_adaptive_improvement([
            {**base,"id":"a","created_at":"1","max_tokens":96},
            {**base,"id":"b","created_at":"2","max_tokens":128},
            {**base,"id":"c","created_at":"3","max_tokens":96,"timeout_seconds":90.0},
        ])
        self.assertEqual(result["comparisons"], [])
        self.assertEqual(result["sample"]["compatible_report_pairs"], 0)

    def test_empty_and_unscored_samples_are_safe(self):
        from hyperspace_lab.research_intelligence import analyze_adaptive_improvement
        result = analyze_adaptive_improvement([])
        self.assertEqual(result["sample"]["comparison_count"], 0)
        base = {"evaluation_type":"x", "model":"m", "max_tokens":1, "timeout_seconds":1}
        result = analyze_adaptive_improvement([
            {**base,"id":"a","created_at":"1","cases":[{"case_id":"x","status":"failed","human_score":None}]},
            {**base,"id":"b","created_at":"2","cases":[{"case_id":"x","status":"failed","human_score":None}]},
        ])
        self.assertIsNone(result["comparisons"][0]["human_review"]["mean_score_delta"])
        self.assertEqual(result["comparisons"][0]["sample"]["human_scored_pairs"], 0)
