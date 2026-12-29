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

    def test_list_pagination_and_newest_order(self):
        first = self.store.save("first entry")
        second = self.store.save("second entry")
        page = self.store.list_entries(limit=1, offset=0)
        self.assertEqual(page[0].id, second.id)
        next_page = self.store.list_entries(limit=1, offset=1)
        self.assertEqual(next_page[0].id, first.id)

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
