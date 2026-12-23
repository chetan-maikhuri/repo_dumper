import logging
import os
import tempfile
import threading
from concurrent.futures import CancelledError
from typing import Callable, Dict, List, Optional

logger = logging.getLogger(__name__)

WriteProgressCallback = Callable[[int, int], None]


def write_output_file(
    output: str,
    structure: List[str],
    contents: List[Dict[str, str]],
    stats: Dict[str, int],
    progress_callback: Optional[WriteProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
) -> None:
    """Write a repository dump atomically so a failed export preserves old output."""
    output = os.path.abspath(output)
    output_directory = os.path.dirname(output)
    temporary_path = None

    def check_cancelled() -> None:
        if cancel_event is not None and cancel_event.is_set():
            raise CancelledError("Repository export was cancelled")

    try:
        descriptor, temporary_path = tempfile.mkstemp(
            prefix=f".{os.path.basename(output)}.",
            suffix=".tmp",
            dir=output_directory,
        )
        total_files = len(contents)
        if progress_callback is not None:
            progress_callback(0, total_files)

        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output_file:
            check_cancelled()
            output_file.write("=" * 80 + "\n")
            output_file.write("GIT REPOSITORY STRUCTURE\n")
            output_file.write("=" * 80 + "\n\n")
            output_file.write("\n".join(structure))

            output_file.write("\n\n" + "=" * 80 + "\n")
            output_file.write("FILE CONTENTS\n")
            output_file.write("=" * 80 + "\n")

            for index, item in enumerate(contents, start=1):
                check_cancelled()
                output_file.write("\n" + "-" * 80 + "\n")
                output_file.write(f"FILE: {item['path']}\n")
                output_file.write("-" * 80 + "\n")
                output_file.write(item["content"] + "\n")
                if progress_callback is not None:
                    progress_callback(index, total_files)

            check_cancelled()
            output_file.write("\n" + "=" * 80 + "\n")
            output_file.write("SUMMARY\n")
            output_file.write("=" * 80 + "\n")
            for key, value in stats.items():
                output_file.write(f"{key.replace('_', ' ').title():25}: {value}\n")

        check_cancelled()
        os.replace(temporary_path, output)
        temporary_path = None
    finally:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except FileNotFoundError:
                pass
            except OSError as error:
                logger.warning(
                    "Could not remove temporary output file %s: %s",
                    temporary_path,
                    error,
                )
