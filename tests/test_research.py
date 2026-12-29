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
