import json
import tempfile
import unittest
from pathlib import Path

from utils.recent_paths import RecentPathsStore


class RecentPathsStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.directory = Path(self.temporary_directory.name)
        self.history_file = self.directory / "state" / "recent_paths.json"

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_missing_history_starts_empty(self):
        store = RecentPathsStore(self.history_file)

        self.assertEqual(store.load(), ([], []))

    def test_recent_paths_are_persisted_and_loaded_most_recent_first(self):
        store = RecentPathsStore(self.history_file)
        repo_one = str(self.directory / "repo-one")
        repo_two = str(self.directory / "repo-two")
        output_one = str(self.directory / "dump-one.txt")
        output_two = str(self.directory / "dump-two.txt")

        store.record(repo_one, output_one)
        store.record(repo_two, output_two)

        loaded = RecentPathsStore(self.history_file)
        repositories, outputs = loaded.load()
        self.assertEqual(repositories, [repo_two, repo_one])
        self.assertEqual(outputs, [output_two, output_one])

    def test_duplicate_path_moves_to_front_and_history_is_capped(self):
        store = RecentPathsStore(self.history_file, limit=2)
        repo_one = str(self.directory / "repo-one")
        repo_two = str(self.directory / "repo-two")
        repo_three = str(self.directory / "repo-three")

        store.record(repo_one, "")
        store.record(repo_two, "")
        store.record(repo_three, "")
        store.record(repo_one, "")

        self.assertEqual(store.repositories, [repo_one, repo_three])

    def test_invalid_history_is_reported(self):
        self.history_file.parent.mkdir(parents=True)
        self.history_file.write_text(
            json.dumps(
                {
                    "version": 1,
                    "repositories": "not-a-list",
                    "outputs": [],
                }
            ),
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            RecentPathsStore(self.history_file).load()

    def test_saved_history_uses_atomic_replacement(self):
        store = RecentPathsStore(self.history_file)
        store.record(str(self.directory / "repo"), str(self.directory / "dump.txt"))

        self.assertTrue(self.history_file.is_file())
        self.assertEqual(list(self.history_file.parent.glob("*.tmp")), [])
        self.assertEqual(
            json.loads(self.history_file.read_text(encoding="utf-8"))["version"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
