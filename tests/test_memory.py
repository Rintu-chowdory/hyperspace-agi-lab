import json
import os
import tempfile
import unittest
from pathlib import Path

from hyperspace_lab.memory import MemoryStore


class MemoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "memory.sqlite3"
        self.store = MemoryStore(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_save_and_read_survives_reopening(self):
        entry = self.store.save("Remember that the research goal is local-first.", ["research", "Local"])
        reopened = MemoryStore(self.db_path)
        loaded = reopened.get(entry.id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.content, entry.content)
        self.assertEqual(loaded.tags, ("research", "Local"))

    def test_search_is_case_insensitive_and_searches_tags(self):
        self.store.save("SQLite stores data in a local database.", ["Persistence"])
        content_results = self.store.search("SQLITE")
        tag_results = self.store.search("persistence")
        self.assertEqual(len(content_results), 1)
        self.assertEqual(len(tag_results), 1)

    def test_search_treats_wildcards_as_literal_characters(self):
        self.store.save("A 100% local setup uses no cloud fallback.")
        self.assertEqual(len(self.store.search("100%")), 1)
        self.assertEqual(self.store.search("100_"), [])

    def test_search_diagnostics_ranks_exact_content_phrase_above_tag_only(self):
        tag_only = self.store.save("A note about experiments.", ["local-first"])
        exact = self.store.save("The local-first research project uses SQLite.")
        results = self.store.search_diagnostics("local-first")
        self.assertEqual(results[0]["memory"]["id"], exact.id)
        self.assertGreater(results[0]["relevance_score"], results[1]["relevance_score"])
        self.assertIn("content", results[0]["matched_fields"])
        self.assertIn("tags", results[1]["matched_fields"])
        self.assertEqual(results[0]["score_components"]["exact_phrase_content"], 100)
        self.assertEqual(results[1]["memory"]["id"], tag_only.id)

    def test_search_diagnostics_is_casefolded_and_reports_term_coverage(self):
        self.store.save("Kubernetes deployment with local monitoring.", ["DevOps"])
        result = self.store.search_diagnostics("KUBERNETES monitoring")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["matched_terms"], ["kubernetes", "monitoring"])
        self.assertEqual(result[0]["content_coverage"], 1.0)

    def test_search_diagnostics_rejects_empty_or_punctuation_only_query(self):
        with self.assertRaises(ValueError):
            self.store.search_diagnostics("   ")
        with self.assertRaises(ValueError):
            self.store.search_diagnostics("!!!")

    def test_list_pagination_and_newest_order(self):
        first = self.store.save("first entry")
        second = self.store.save("second entry")
        page = self.store.list_entries(limit=1, offset=0)
        self.assertEqual(page[0].id, second.id)
        next_page = self.store.list_entries(limit=1, offset=1)
        self.assertEqual(next_page[0].id, first.id)

    def test_update_preserves_previous_revision_and_updates_current_entry(self):
        entry = self.store.save("original content", ["first"])
        updated = self.store.update(entry.id, "revised content", ["second"], expected_updated_at=entry.updated_at)
        self.assertEqual(updated.content, "revised content")
        self.assertEqual(updated.tags, ("second",))
        history = self.store.history(entry.id)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["content"], "original content")
        self.assertEqual(history[0]["tags"], ["first"])
        self.assertEqual(history[0]["updated_at"], entry.updated_at)

    def test_update_rejects_stale_snapshot_without_overwriting(self):
        entry = self.store.save("original")
        self.store.update(entry.id, "first edit", expected_updated_at=entry.updated_at)
        with self.assertRaisesRegex(Exception, "changed since it was opened"):
            self.store.update(entry.id, "stale edit", expected_updated_at=entry.updated_at)
        self.assertEqual(self.store.get(entry.id).content, "first edit")

    def test_restore_revision_preserves_current_state_and_appends_history(self):
        entry = self.store.save("original", ["one"])
        edited = self.store.update(entry.id, "edited", ["two"], expected_updated_at=entry.updated_at)
        revision = self.store.history(entry.id)[0]
        restored = self.store.restore(entry.id, revision["revision_id"], expected_updated_at=edited.updated_at)
        self.assertEqual(restored.content, "original")
        self.assertEqual(restored.tags, ("one",))
        history = self.store.history(entry.id)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["content"], "edited")

    def test_restore_rejects_stale_snapshot(self):
        entry = self.store.save("original")
        edited = self.store.update(entry.id, "edited", expected_updated_at=entry.updated_at)
        revision = self.store.history(entry.id)[0]
        with self.assertRaisesRegex(Exception, "changed since it was opened"):
            self.store.restore(entry.id, revision["revision_id"], expected_updated_at=entry.updated_at)
        self.assertEqual(self.store.get(entry.id).content, "edited")

    def test_update_same_content_does_not_create_revision(self):
        entry = self.store.save("unchanged", ["tag"])
        self.store.update(entry.id, "unchanged", ["tag"], expected_updated_at=entry.updated_at)
        self.assertEqual(self.store.history(entry.id), [])

    def test_delete_removes_only_selected_entry(self):
        keep = self.store.save("keep this")
        remove = self.store.save("remove this")
        self.assertTrue(self.store.delete(remove.id))
        self.assertFalse(self.store.delete(remove.id))
        self.assertIsNotNone(self.store.get(keep.id))
        self.assertIsNone(self.store.get(remove.id))

    def test_separate_database_files_are_isolated(self):
        entry = self.store.save("only belongs to database one")
        second_store = MemoryStore(Path(self.temp_dir.name) / "other.sqlite3")
        self.assertIsNone(second_store.get(entry.id))
        self.assertEqual(second_store.list_entries(), [])

    def test_symlink_database_is_refused(self):
        target = Path(self.temp_dir.name) / "target.sqlite3"
        target_store = MemoryStore(target)
        target_store.save("original database")
        link = Path(self.temp_dir.name) / "linked.sqlite3"
        link.symlink_to(target)
        with self.assertRaises(ValueError):
            MemoryStore(link)

    def test_broken_symlink_database_is_refused(self):
        link = Path(self.temp_dir.name) / "broken.sqlite3"
        link.symlink_to(Path(self.temp_dir.name) / "missing-target.sqlite3")
        with self.assertRaises(ValueError):
            MemoryStore(link)

    def test_export_is_versioned_json(self):
        self.store.save("export me", ["demo"])
        payload = json.loads(self.store.export_json())
        self.assertEqual(payload["format"], "hyperspace-agi-lab-memory")
        self.assertEqual(payload["format_version"], 1)
        self.assertEqual(payload["entries"][0]["content"], "export me")
        self.assertEqual(payload["entries"][0]["tags"], ["demo"])

    def test_input_validation(self):
        with self.assertRaises(ValueError):
            self.store.save("  ")
        with self.assertRaises(ValueError):
            self.store.save("valid", "not-a-list")
        with self.assertRaises(ValueError):
            self.store.search(" ")
        with self.assertRaises(ValueError):
            self.store.list_entries(limit=501)
        with self.assertRaises(ValueError):
            self.store.get(0)

    @unittest.skipUnless(os.name == "posix", "POSIX file permissions required")
    def test_database_file_permissions_are_private(self):
        mode = self.db_path.stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)


if __name__ == "__main__":
    unittest.main()
