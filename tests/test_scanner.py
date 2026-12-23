import os
import tempfile
import threading
import unittest
from concurrent.futures import CancelledError
from pathlib import Path

from core.scanner import scan_repository


class ScanRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.repo_root = Path(self.temporary_directory.name)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def write_file(self, relative_path, content):
        path = self.repo_root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())
        return path

    def dumped_paths(self, **scan_options):
        _, contents, _ = scan_repository(str(self.repo_root), **scan_options)
        return {item["path"] for item in contents}

    def test_nested_root_anchored_pattern_is_scoped_to_its_directory(self):
        self.write_file("nested/.gitignore", "/drop.log\n")
        self.write_file("nested/drop.log", "ignored")
        self.write_file("nested/deep/drop.log", "included")

        self.assertEqual(
            self.dumped_paths(),
            {"nested/deep/drop.log"},
        )

    def test_nested_negation_overrides_parent_ignore(self):
        self.write_file(".gitignore", "*.log\n")
        self.write_file("nested/.gitignore", "!keep.log\n")
        self.write_file("nested/drop.log", "ignored")
        self.write_file("nested/keep.log", "included")

        self.assertEqual(self.dumped_paths(), {"nested/keep.log"})

    def test_root_anchored_directory_rule_does_not_match_nested_directory(self):
        self.write_file(".gitignore", "/build/\n")
        self.write_file("build/ignored.txt", "ignored")
        self.write_file("nested/build/included.txt", "included")

        self.assertEqual(self.dumped_paths(), {"nested/build/included.txt"})

    def test_text_metadata_files_are_included_but_gitignore_is_not(self):
        self.write_file("README.md", "Project documentation")
        self.write_file("package-lock.json", "{}")
        self.write_file(".gitignore", "*.tmp\n")

        self.assertEqual(
            self.dumped_paths(),
            {"README.md", "package-lock.json"},
        )

    def test_binary_large_and_unsupported_files_are_reported(self):
        self.write_file("image.dat", b"\x00\x01binary")
        self.write_file("large.txt", b"x" * (1024 * 1024 + 1))
        self.write_file("encoded.txt", b"\xff")
        _, contents, stats = scan_repository(str(self.repo_root))

        self.assertEqual(stats["files_total"], 3)
        self.assertEqual(stats["files_skipped"], 3)
        self.assertEqual(stats["files_skipped_binary"], 1)
        self.assertEqual(stats["files_skipped_large"], 1)
        self.assertEqual(stats["files_skipped_encoding"], 1)
        self.assertTrue(all(item["content"].startswith("[") for item in contents))

    def test_utf16_bom_text_is_decoded(self):
        self.write_file("unicode.txt", "hello".encode("utf-16"))

        _, contents, stats = scan_repository(str(self.repo_root))

        self.assertEqual(contents[0]["content"], "hello")
        self.assertEqual(stats["files_dumped"], 1)

    def test_output_path_can_be_excluded_from_scan(self):
        output = self.write_file("dump.txt", "previous dump")

        self.assertNotIn(
            "dump.txt",
            self.dumped_paths(exclude_paths=(str(output),)),
        )

    def test_cancellation_stops_scan(self):
        self.write_file("file.txt", "content")
        cancel_event = threading.Event()
        cancel_event.set()

        with self.assertRaises(CancelledError):
            scan_repository(str(self.repo_root), cancel_event=cancel_event)

    def test_invalid_repository_path_is_reported(self):
        with self.assertRaises(NotADirectoryError):
            scan_repository(str(self.repo_root / "missing"))

    @unittest.skipUnless(os.name == "nt" or hasattr(os, "symlink"), "Symlinks unavailable")
    def test_symlinked_files_are_not_followed(self):
        target = self.write_file("target.txt", "target")
        link = self.repo_root / "linked.txt"
        try:
            link.symlink_to(target)
        except OSError as error:
            self.skipTest(f"Creating symlinks is not permitted: {error}")

        self.assertEqual(self.dumped_paths(), {"target.txt"})


if __name__ == "__main__":
    unittest.main()
