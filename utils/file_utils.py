import os

BINARY_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".bmp",
    ".webp",
    ".ico",
    ".mp4",
    ".mp3",
    ".zip",
    ".exe",
    ".pdf",
}

MAX_TEXT_FILE_SIZE = 1 * 1024 * 1024


def is_binary_file(path: str) -> bool:
    return os.path.splitext(path.lower())[1] in BINARY_EXTENSIONS


def is_large_file(path: str) -> bool:
    return os.path.getsize(path) > MAX_TEXT_FILE_SIZE


def looks_binary_by_content(path: str) -> bool:
    with open(path, "rb") as source_file:
        sample = source_file.read(1024)

    byte_order_marks = (
        b"\xff\xfe",
        b"\xfe\xff",
        b"\xff\xfe\x00\x00",
        b"\x00\x00\xfe\xff",
    )
    if sample.startswith(byte_order_marks):
        return False
    return b"\0" in sample
