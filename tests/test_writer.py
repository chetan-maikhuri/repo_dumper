import tempfile
import threading
import unittest
from concurrent.futures import CancelledError
from pathlib import Path

from core.models import FileContent, ScanStatistics
from core.writer import write_output_file


class WriteOutputFileTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.output = Path(self.temporary_directory.name) / "dump.txt"
        self.stats: ScanStatistics = {
            "files_total": 1,
            "files_dumped": 1,
            "files_skipped": 0,
            "files_skipped_binary": 0,
            "files_skipped_large": 0,
            "files_skipped_encoding": 0,
            "folders_total": 1,
        }

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_writes_dump_and_reports_progress(self):
        progress = []
        contents: list[FileContent] = [
            {"path": "main.py", "content": "print('hello')"}
        ]

        write_output_file(
            str(self.output),
            ["📁 repository/"],
            contents,
            self.stats,
            progress_callback=lambda done, total: progress.append((done, total)),
        )

        result = self.output.read_text(encoding="utf-8")
        self.assertIn("FILE: main.py", result)
        self.assertIn("print('hello')", result)
        self.assertEqual(progress, [(0, 1), (1, 1)])

    def test_cancellation_preserves_existing_output_and_removes_temporary_file(self):
        self.output.write_text("existing output", encoding="utf-8")
        cancel_event = threading.Event()
        cancel_event.set()
        contents: list[FileContent] = [{"path": "main.py", "content": "content"}]

        with self.assertRaises(CancelledError):
            write_output_file(
                str(self.output),
                [],
                contents,
                self.stats,
                cancel_event=cancel_event,
            )

        self.assertEqual(self.output.read_text(encoding="utf-8"), "existing output")
        self.assertEqual(list(self.output.parent.glob(".dump.txt.*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
