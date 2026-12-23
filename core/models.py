from typing import TypedDict


class FileContent(TypedDict):
    path: str
    content: str


class ScanStatistics(TypedDict):
    files_total: int
    files_dumped: int
    files_skipped: int
    files_skipped_binary: int
    files_skipped_large: int
    files_skipped_encoding: int
    folders_total: int
