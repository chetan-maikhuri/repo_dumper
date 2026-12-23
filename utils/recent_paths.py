import json
import os
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple, Union

HISTORY_VERSION = 1
DEFAULT_HISTORY_LIMIT = 10
HistoryPath = Union[str, Path]


def _default_history_file() -> Path:
    if os.name == "nt":
        base_directory = os.environ.get("LOCALAPPDATA")
        if base_directory:
            return Path(base_directory) / "RepoDumper" / "recent_paths.json"
        return Path.home() / "AppData" / "Local" / "RepoDumper" / "recent_paths.json"

    if sys.platform == "darwin":
        return (
            Path.home()
            / "Library"
            / "Application Support"
            / "RepoDumper"
            / "recent_paths.json"
        )

    state_directory = os.environ.get("XDG_STATE_HOME")
    if state_directory:
        return Path(state_directory) / "repo-dumper" / "recent_paths.json"
    return Path.home() / ".local" / "state" / "repo-dumper" / "recent_paths.json"


class RecentPathsStore:
    """Persist a bounded list of recent repository and output paths on this device."""

    def __init__(
        self,
        history_file: Optional[HistoryPath] = None,
        limit: int = DEFAULT_HISTORY_LIMIT,
    ) -> None:
        if limit < 1:
            raise ValueError("History limit must be a positive integer")
        self._history_file = Path(history_file) if history_file else _default_history_file()
        self._limit = limit
        self.repositories: List[str] = []
        self.outputs: List[str] = []

    def load(self) -> Tuple[List[str], List[str]]:
        if not self._history_file.exists():
            return self.repositories, self.outputs

        with self._history_file.open(encoding="utf-8") as history_file:
            data = json.load(history_file)

        if not isinstance(data, dict) or data.get("version") != HISTORY_VERSION:
            raise ValueError("Recent path history has an unsupported format")

        self.repositories = self._validate_paths(data.get("repositories"))
        self.outputs = self._validate_paths(data.get("outputs"))
        return self.repositories, self.outputs

    def record(self, repository: str, output: str) -> Tuple[List[str], List[str]]:
        self.repositories = self._prepend(self.repositories, repository)
        self.outputs = self._prepend(self.outputs, output)
        self._save()
        return self.repositories, self.outputs

    def _validate_paths(self, paths: object) -> List[str]:
        if not isinstance(paths, list) or not all(
            isinstance(path, str) for path in paths
        ):
            raise ValueError("Recent path history contains invalid entries")

        normalized = []
        for path in reversed(paths):
            clean_path = path.strip()
            if clean_path:
                normalized = self._prepend(normalized, clean_path)
        return normalized

    def _prepend(self, paths: List[str], path: str) -> List[str]:
        clean_path = path.strip()
        if not clean_path:
            return paths[: self._limit]

        normalized_path = os.path.abspath(os.path.expanduser(clean_path))
        path_key = os.path.normcase(normalized_path)
        updated = [normalized_path]
        updated.extend(
            existing
            for existing in paths
            if os.path.normcase(existing) != path_key
        )
        return updated[: self._limit]

    def _save(self) -> None:
        self._history_file.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{self._history_file.name}.",
            suffix=".tmp",
            dir=str(self._history_file.parent),
        )
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(
                descriptor,
                "w",
                encoding="utf-8",
                newline="\n",
            ) as history_file:
                json.dump(
                    {
                        "version": HISTORY_VERSION,
                        "repositories": self.repositories,
                        "outputs": self.outputs,
                    },
                    history_file,
                    indent=2,
                )
                history_file.write("\n")
            os.replace(str(temporary_path), str(self._history_file))
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
