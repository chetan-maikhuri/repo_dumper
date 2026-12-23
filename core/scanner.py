import os
import threading
from concurrent.futures import CancelledError
from typing import Callable, List, Optional, Tuple

import pathspec

from core.models import FileContent, ScanStatistics
from utils.file_utils import (
    MAX_TEXT_FILE_SIZE,
    is_binary_file,
    is_large_file,
    looks_binary_by_content,
)

ALWAYS_IGNORE_DIRS = {".git", ".idea", ".venv", "__pycache__"}
ALWAYS_IGNORE_FILES = {".gitignore"}

IgnoreRule = Tuple[str, pathspec.PathSpec]
ProgressCallback = Callable[[str], None]


def load_gitignore(path: str) -> Optional[pathspec.PathSpec]:
    """Load one directory's .gitignore patterns, if present."""
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8-sig") as gitignore_file:
        return pathspec.GitIgnoreSpec.from_lines(gitignore_file.read().splitlines())


def _is_ignored(
    relative_path: str,
    is_directory: bool,
    ignore_rules: List[IgnoreRule],
) -> bool:
    """Evaluate applicable ignore files from the repository root downward."""
    ignored = False
    for base_path, spec in ignore_rules:
        if base_path:
            prefix = f"{base_path}/"
            if not relative_path.startswith(prefix):
                continue
            candidate = relative_path[len(prefix):]
        else:
            candidate = relative_path

        if not candidate:
            continue
        if is_directory:
            candidate += "/"

        result = spec.check_file(candidate)
        if result.include is not None:
            ignored = bool(result.include)
    return ignored


def _check_cancelled(cancel_event: Optional[threading.Event]) -> None:
    if cancel_event is not None and cancel_event.is_set():
        raise CancelledError("Repository scan was cancelled")


def _decode_text(data: bytes) -> str:
    if data.startswith((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff")):
        return data.decode("utf-32")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    return data.decode("utf-8-sig")


def scan_repository(
    repo_root: str,
    progress_callback: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
    exclude_paths: Tuple[str, ...] = (),
) -> Tuple[List[str], List[FileContent], ScanStatistics]:
    """Collect a repository tree and readable file contents.

    Symlinks are intentionally skipped. Files larger than
    ``MAX_TEXT_FILE_SIZE`` are listed but not read.
    """
    repo_root = os.path.abspath(repo_root)
    if not os.path.isdir(repo_root):
        raise NotADirectoryError(repo_root)

    structure: List[str] = []
    contents: List[FileContent] = []
    stats: ScanStatistics = {
        "files_total": 0,
        "files_dumped": 0,
        "files_skipped": 0,
        "files_skipped_binary": 0,
        "files_skipped_large": 0,
        "files_skipped_encoding": 0,
        "folders_total": 0,
    }
    excluded = {os.path.normcase(os.path.abspath(path)) for path in exclude_paths}

    def add_skipped_file(relative_path: str, reason: str) -> None:
        stats["files_skipped"] += 1
        contents.append({"path": relative_path, "content": reason})

    def add_file(entry: os.DirEntry, relative_path: str, depth: int) -> None:
        entry_path = entry.path
        stats["files_total"] += 1
        structure.append(f"{'│   ' * depth}📄 {entry.name}")
        if progress_callback is not None:
            progress_callback(relative_path)

        if is_binary_file(entry_path):
            stats["files_skipped_binary"] += 1
            add_skipped_file(relative_path, "[BINARY FILE SKIPPED]")
            return

        if is_large_file(entry_path):
            stats["files_skipped_large"] += 1
            add_skipped_file(
                relative_path,
                f"[FILE SKIPPED: exceeds {MAX_TEXT_FILE_SIZE} byte limit]",
            )
            return

        if looks_binary_by_content(entry_path):
            stats["files_skipped_binary"] += 1
            add_skipped_file(relative_path, "[BINARY FILE SKIPPED]")
            return

        with open(entry_path, "rb") as source_file:
            data = source_file.read(MAX_TEXT_FILE_SIZE + 1)

        if len(data) > MAX_TEXT_FILE_SIZE:
            stats["files_skipped_large"] += 1
            add_skipped_file(
                relative_path,
                f"[FILE SKIPPED: exceeds {MAX_TEXT_FILE_SIZE} byte limit]",
            )
            return

        try:
            text = _decode_text(data)
        except UnicodeDecodeError:
            stats["files_skipped_encoding"] += 1
            add_skipped_file(
                relative_path,
                "[TEXT FILE SKIPPED: unsupported text encoding]",
            )
            return

        contents.append({"path": relative_path, "content": text})
        stats["files_dumped"] += 1

    def walk(
        path: str,
        relative_path: str,
        depth: int,
        ignore_rules: List[IgnoreRule],
        is_root: bool = False,
    ) -> None:
        _check_cancelled(cancel_event)

        name = os.path.basename(path) or path
        if not is_root and name in ALWAYS_IGNORE_DIRS:
            return

        local_spec = load_gitignore(os.path.join(path, ".gitignore"))
        active_rules = ignore_rules
        if local_spec is not None:
            active_rules = [*ignore_rules, (relative_path, local_spec)]

        structure.append(f"{'│   ' * depth}📁 {name}/")
        stats["folders_total"] += 1

        with os.scandir(path) as iterator:
            entries = sorted(iterator, key=lambda entry: entry.name.casefold())

        for entry in entries:
            _check_cancelled(cancel_event)
            entry_path = os.path.abspath(entry.path)
            entry_relative_path = os.path.relpath(entry_path, repo_root).replace(
                os.sep, "/"
            )

            if os.path.normcase(entry_path) in excluded:
                continue
            if entry.name in ALWAYS_IGNORE_FILES or entry.name in ALWAYS_IGNORE_DIRS:
                continue

            is_directory = entry.is_dir(follow_symlinks=False)
            if _is_ignored(entry_relative_path, is_directory, active_rules):
                continue

            if is_directory:
                walk(entry_path, entry_relative_path, depth + 1, active_rules)
            elif entry.is_file(follow_symlinks=False):
                add_file(entry, entry_relative_path, depth + 1)

    walk(repo_root, "", 0, [], is_root=True)
    return structure, contents, stats
