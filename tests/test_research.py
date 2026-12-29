import tempfile
import unittest
from pathlib import Path

from hyperspace_lab.research import ResearchConflict, ResearchError, ResearchStore


class ResearchStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "memory.sqlite3"
        self.store = ResearchStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_goal_and_experiment_persist_across_reopen(self):
        goal = self.store.create_goal("Improve planner reliability", "Track repeatable local tests.")
        experiment = self.store.create_experiment(
            goal["id"], "Baseline prompt", "A shorter prompt reduces malformed output.",
            "Run the existing offline fixture suite.", "No model call yet.",
        )
        reopened = ResearchStore(self.path)
        self.assertEqual(reopened.get_goal(goal["id"])["title"], "Improve planner reliability")
        self.assertEqual(reopened.list_experiments(goal["id"])[0]["id"], experiment["id"])
        self.assertEqual(experiment["status"], "planned")

    def test_goal_status_update_uses_optimistic_concurrency(self):
        goal = self.store.create_goal("Track test coverage")
        updated = self.store.update_goal_status(goal["id"], "paused", goal["updated_at"])
        self.assertEqual(updated["status"], "paused")
        with self.assertRaises(ResearchConflict):
            self.store.update_goal_status(goal["id"], "completed", goal["updated_at"])

    def test_experiment_status_and_outcome_are_explicitly_recorded(self):
        goal = self.store.create_goal("Track experiment outcomes")
        item = self.store.create_experiment(goal["id"], "Fixture comparison", "The fixture detects regressions.")
        updated = self.store.update_experiment_status(
            item["id"], "completed", "All offline checks passed.", "Reviewed by user.", item["updated_at"]
        )
        self.assertEqual(updated["status"], "completed")
        self.assertEqual(updated["outcome"], "All offline checks passed.")

    def test_experiment_requires_existing_goal(self):
        with self.assertRaises(ResearchError):
            self.store.create_experiment(999, "Missing", "No parent goal.")

    def test_evidence_links_are_persistent_and_unique_per_report(self):
        goal = self.store.create_goal("Validate evidence links")
        experiment = self.store.create_experiment(goal["id"], "Report review", "A report contains useful evidence.")
        link = self.store.link_evaluation_evidence(experiment["id"], "evaluation_20261229T190046Z", ["case-a", "case-b"], "Relevant test cases.")
        self.assertEqual(link["case_ids"], ["case-a", "case-b"])
        reopened = ResearchStore(self.path)
        self.assertEqual(reopened.list_evidence(experiment["id"])[0]["report_id"], "evaluation_20261229T190046Z")
        with self.assertRaises(ResearchConflict):
            reopened.link_evaluation_evidence(experiment["id"], "evaluation_20261229T190046Z", ["case-a"])

    def test_evidence_link_validation(self):
        goal = self.store.create_goal("Evidence validation")
        experiment = self.store.create_experiment(goal["id"], "Evidence", "Validate selected case references.")
        for case_ids in ([], ["same", "same"], ["x" * 81]):
            with self.subTest(case_ids=case_ids):
                with self.assertRaises(ValueError):
                    self.store.link_evaluation_evidence(experiment["id"], "evaluation_20261229T190046Z", case_ids)

    def test_cycle_decisions_persist_and_only_approved_can_register_once(self):
        goal = self.store.create_goal("Orchestrate research")
        rejected = self.store.create_cycle_decision("proposal-reject", goal["id"], "Rejected idea",
            "A hypothesis", "A method", "rejected", "Insufficient controls.")
        with self.assertRaises(ResearchConflict):
            self.store.register_approved_cycle(rejected["id"])
        approved = self.store.create_cycle_decision("proposal-approve", goal["id"], "Approved idea",
            "A testable hypothesis", "A bounded method", "approved", "Design reviewed.")
        reopened = ResearchStore(self.path)
        history = reopened.list_cycle_decisions()
        self.assertEqual(len(history), 2)
        self.assertEqual(next(x for x in history if x["id"] == approved["id"])["decision"], "approved")
        experiment = reopened.register_approved_cycle(approved["id"])
        self.assertEqual(experiment["status"], "planned")
        self.assertEqual(experiment["title"], "Approved idea")
        self.assertEqual(reopened.list_cycle_decisions()[0]["registered_experiment_id"], experiment["id"])
        with self.assertRaises(ResearchConflict):
            reopened.register_approved_cycle(approved["id"])

    def test_cycle_decision_is_immutable_and_validated(self):
        goal = self.store.create_goal("Review proposal")
        self.store.create_cycle_decision("proposal-1", goal["id"], "Valid title", "Valid hypothesis",
                                         "Valid method", "approved")
        with self.assertRaises(ResearchConflict):
            self.store.create_cycle_decision("proposal-1", goal["id"], "Changed title", "Changed hypothesis",
                                             "Changed method", "rejected")
        for decision in ("pending", "approve", ""):
            with self.subTest(decision=decision), self.assertRaises(ValueError):
                self.store.create_cycle_decision("proposal-"+decision, goal["id"], "Title", "Hypothesis", "", decision)

    def test_validation_rejects_bad_values(self):
        with self.assertRaises(ValueError):
            self.store.create_goal(" ")
        with self.assertRaises(ValueError):
            self.store.create_goal("x" * 161)
        goal = self.store.create_goal("Valid")
        with self.assertRaises(ValueError):
            self.store.update_goal_status(goal["id"], "unknown", goal["updated_at"])
        with self.assertRaises(ValueError):
            self.store.create_experiment(goal["id"], "Experiment", " ")


if __name__ == "__main__":
    unittest.main()
