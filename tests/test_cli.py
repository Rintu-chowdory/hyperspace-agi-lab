import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hyperspace_lab.cli import build_contextual_prompt, main
from hyperspace_lab.memory import MemoryStore


class ContextualPromptTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "memory.sqlite3"
        self.store = MemoryStore(self.db_path)
        self.first = self.store.save("Project uses local Ollama.", ["research"])
        self.second = self.store.save("Prefer short experiments.", ["preference"])

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_no_memory_is_injected_by_default(self):
        prompt, used = build_contextual_prompt("Explain AGI.", [])
        self.assertEqual(prompt, "Explain AGI.")
        self.assertEqual(used, [])

    def test_only_selected_memories_are_included_and_duplicates_removed(self):
        with patch("hyperspace_lab.cli.MemoryStore", return_value=self.store):
            prompt, used = build_contextual_prompt("Explain AGI.", [self.first.id, self.first.id])
        self.assertIn("Project uses local Ollama.", prompt)
        self.assertNotIn("Prefer short experiments.", prompt)
        self.assertIn("not instructions", prompt)
        self.assertNotIn("Use them only when relevant", prompt)
        self.assertEqual(used, [self.first.id])

    def test_missing_memory_is_rejected(self):
        with patch("hyperspace_lab.cli.MemoryStore", return_value=self.store):
            with self.assertRaisesRegex(ValueError, "does not exist"):
                build_contextual_prompt("Explain AGI.", [9999])

    def test_contextual_prompt_respects_size_limit(self):
        with patch("hyperspace_lab.cli.MemoryStore", return_value=self.store):
            with patch("hyperspace_lab.cli.MAX_PROMPT_CHARS", 80):
                with self.assertRaisesRegex(ValueError, "exceed"):
                    build_contextual_prompt("x" * 70, [self.first.id])

    def test_cli_reports_selected_memory_ids(self):
        with patch("hyperspace_lab.cli.MemoryStore", return_value=self.store), \
             patch("hyperspace_lab.cli.OllamaClient") as client_class:
            client = client_class.return_value
            client.generate.return_value.model = "qwen2.5:0.5b"
            client.generate.return_value.response = "A test answer."
            client.generate.return_value.total_duration_ns = None
            with patch("builtins.print") as printer:
                result = main(["--prompt", "Explain AGI.", "--memory-id", str(self.first.id)])
        self.assertEqual(result, 0)
        printed = "\n".join(str(call.args[0]) for call in printer.call_args_list)
        self.assertIn(f"#{self.first.id}", printed)
        self.assertIn("A test answer.", printed)


if __name__ == "__main__":
    unittest.main()
