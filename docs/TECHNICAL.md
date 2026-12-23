# Technical Documentation

This document describes the current implementation and its boundaries. It is intended
for contributors maintaining or extending Repo Dumper.

For end-user steps and feature behavior, see the [feature guide](FEATURES.md).

## Architecture

```mermaid
flowchart LR
    Entry[app.py] --> UI[RepoDumperApp<br/>ui/main_window.py]
    UI --> History[RecentPathsStore<br/>utils/recent_paths.py]
    UI --> Theme[ttk theme<br/>ui/theme.py]
    UI --> TitleBar[Custom title bar<br/>ui/title_bar.py]
    UI --> Chrome[Windows chrome<br/>ui/window_chrome.py]
    UI --> Worker[Background worker]
    Worker --> Scanner[scan_repository<br/>core/scanner.py]
    Scanner --> Models[Scan data contracts<br/>core/models.py]
    Scanner --> Ignore[pathspec GitIgnoreSpec]
    Scanner --> FileUtils[utils/file_utils.py]
    Worker --> Writer[write_output_file<br/>core/writer.py]
    Writer --> Models
    Worker --> Events[Thread-safe message queue]
    Events --> UI
```

### Component responsibilities

| Component | Responsibility |
| --- | --- |
| [`app.py`](../app.py) | Creates the Tk root window and starts the event loop. |
| [`ui/main_window.py`](../ui/main_window.py) | Composes the desktop UI, validates inputs, launches work, and handles worker messages on the Tk thread. |
| [`ui/theme.py`](../ui/theme.py) | Defines the shared color palette and reusable `ttk` styles. |
| [`ui/title_bar.py`](../ui/title_bar.py) | Owns the reusable custom title-bar widget and its window-control callbacks. |
| [`ui/window_chrome.py`](../ui/window_chrome.py) | Isolates Windows-only frame styling, native caption dragging, and failure handling. |
| [`core/scanner.py`](../core/scanner.py) | Traverses the repository, applies ignore rules, checks files, and returns structure, content, and counters. |
| [`core/writer.py`](../core/writer.py) | Formats the dump and atomically installs the completed output file. |
| [`core/models.py`](../core/models.py) | Defines the shared typed content-entry and scan-statistics contracts. |
| [`utils/file_utils.py`](../utils/file_utils.py) | Provides file size, extension, and byte-sample checks. |
| [`utils/recent_paths.py`](../utils/recent_paths.py) | Loads and saves bounded recent repository/output path lists locally. |

The GUI, scanner, writer, and history store have separate responsibilities. The scanner
does not depend on Tkinter, and the writer does not own UI state. This keeps the core
behavior testable independently of the desktop window.

## Project layout and coding conventions

- `core/` contains reusable, UI-independent scan and output behavior plus shared
  data contracts.
- `utils/` contains small reusable helpers for filesystem checks and local history.
- `ui/` contains Tk widgets, styling, and platform-specific window integration.
- `tests/` mirrors the production module names with `test_<module>.py` files.
- Dependencies flow inward: `ui/` may use `core/` and `utils/`; `core/` must not
  import `ui/`.

Use `snake_case` for modules, functions, methods, and variables; `PascalCase` for
classes and type aliases; and `UPPER_SNAKE_CASE` for constants. Prefix implementation
details that are not public API with `_`. Use descriptive names at module boundaries
and type shared data shapes in `core/models.py`. Keep UI callbacks on Tk's thread and
move reusable work into `core/` or `utils/`. `.editorconfig` records the shared
indentation, encoding, and whitespace defaults.

## Windows window chrome

On Windows, `ui/main_window.py` builds the custom title bar and
`ui/window_chrome.py` removes the native caption. It uses
`GetWindowLongW`/`SetWindowLongW` to remove `WS_CAPTION` while retaining the
resizable frame, system menu, and minimize/maximize styles. `SetWindowPos` applies
the updated frame. Title-bar dragging posts `WM_NCLBUTTONDOWN` with
`HTCAPTION` to use Windows' native move/snap loop after the Tk callback returns.
Posting the message avoids synchronously entering the native move loop from a Python
callback. Minimize and maximize/restore use Tk's window-state methods. If the style
update fails, the custom bar is hidden and the native title bar remains available.
Other platforms keep their native title bars.

## Export sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Tk main thread
    participant Worker as Worker thread
    participant Scanner
    participant Writer
    participant FS as File system

    User->>UI: Start export
    UI->>FS: Save recent paths
    UI->>Worker: Start with validated paths and cancellation event
    Worker->>Scanner: Scan repository
    loop Files
        Scanner-->>Worker: Progress callback
        Worker-->>UI: Queue progress event
    end
    Scanner-->>Worker: Structure, content entries, statistics
    Worker->>Writer: Write with progress callback
    Writer->>FS: Create temporary output beside destination
    loop Content entries
        Writer-->>Worker: Completed/total
        Worker-->>UI: Queue write progress
    end
    Writer->>FS: Replace destination after successful write
    Worker-->>UI: Queue success, cancellation, or error
    UI->>User: Update status and controls
```

### Threading contract

- All Tk widgets and Tk variables are read or changed on the main thread.
- The worker thread calls scanner/writer APIs and places events in a thread-safe queue.
- `root.after` drains that queue on the Tk event loop.
- Progress callbacks are rate-limited in the UI worker to avoid flooding the event
  queue on large repositories.
- A `threading.Event` is shared with the scanner and writer. They raise
  `concurrent.futures.CancelledError` when cancellation is requested.

## Scanner behavior

The public scanner function is `scan_repository(repo_root, progress_callback=None,
cancel_event=None, exclude_paths=())` in [`core/scanner.py`](../core/scanner.py).
It returns:

- `structure`: rendered tree lines.
- `contents`: `FileContent` entries containing `path` (repository-relative,
  slash-separated) and `content` (text or an explicit skip marker).
- `stats`: `ScanStatistics`, with counts for total/dumped/skipped files, skip reasons,
  and folders.

### Traversal and ignore rules

1. Validate that the selected root is a directory.
2. Read the root `.gitignore`, then read each visited directory's local `.gitignore`.
3. Evaluate each ignore file relative to the directory that contains it, from parent
   rules to more specific nested rules. Within a file, `GitIgnoreSpec` preserves
   pattern ordering and negation behavior.
4. Do not descend into ignored directories. This also follows Git's rule that a child
   cannot be re-included when an ignored parent directory is not traversed.
5. Apply hard exclusions for `.git`, `.idea`, `.venv`, `__pycache__`, and `.gitignore`
   files. The output path is also excluded when passed in `exclude_paths`.
6. Sort directory entries case-insensitively.
7. Skip symlinks by checking `DirEntry` with `follow_symlinks=False`.

The implementation depends on `pathspec.GitIgnoreSpec`; `requirements.txt` therefore
requires `pathspec >= 1.0.0, < 2.0.0`.

### File eligibility

- Files with a known binary extension are skipped.
- Files larger than `MAX_TEXT_FILE_SIZE` (1 MiB) are skipped before decoding.
- A byte sample detects common binary content. UTF-16/UTF-32 BOMs are treated as text
  rather than being rejected for their zero bytes.
- UTF-8 (including BOM), UTF-16 BOM, and UTF-32 BOM are decoded. Unsupported text is
  represented by a skip marker rather than silently dropping invalid characters.
- File-system errors other than unsupported text decoding are propagated to the GUI as
  export errors; the scanner does not convert read errors into successful dumps.

`files_skipped` includes binary, oversized, and unsupported-encoding files. The
corresponding category counters are `files_skipped_binary`,
`files_skipped_large`, and `files_skipped_encoding`.

## Output writer

`write_output_file(output, structure, contents, stats, progress_callback=None,
cancel_event=None)` is implemented in [`core/writer.py`](../core/writer.py).

- It writes to a uniquely named temporary file in the destination directory.
- It checks cancellation between content entries and before committing the output.
- It calls the progress callback with `(completed, total)` content-entry counts.
- It replaces the destination using `os.replace` only after a complete write.
- Temporary output is cleaned up on cancellation or failure. Existing output remains
  unchanged unless the replacement succeeds.

Because output is staged on the same filesystem as the destination, the final replace
is atomic on filesystems that provide atomic rename semantics. The scanner currently
holds collected file contents in memory before writing; the per-file 1 MiB limit does
not impose a total repository-size limit.

## Recent-path history

`RecentPathsStore` in [`utils/recent_paths.py`](../utils/recent_paths.py) persists two
independent most-recent-first lists, each capped at 10 entries. Paths are normalized
to absolute paths and duplicates move to the front. History is recorded when the user
starts a valid export.

The JSON document has a version field to allow future migrations:

```json
{
  "version": 1,
  "repositories": ["C:\\path\\to\\repo"],
  "outputs": ["C:\\path\\to\\dump.txt"]
}
```

On Windows it is stored under `%LOCALAPPDATA%\RepoDumper\recent_paths.json`. macOS and
Linux use their standard user application/state directories. Only path strings are
stored; no source files or dump contents are written to the history file. Writes use a
temporary sibling file followed by replacement. Malformed or inaccessible history is
reported in logs/UI while keeping manual path entry available.

## Dependencies and development

- Python 3.9 or newer.
- `pathspec` is the only third-party runtime dependency.
- Tkinter and `unittest` come from the Python standard library.
- [`assets/repo_dumper.svg`](../assets/repo_dumper.svg) is the vector logo source;
  its PNG is used in the header and its ICO is used for Windows window/taskbar and
  installer branding. The app sets its Windows AppUserModelID before creating Tk.
- Windows installer configuration is in [`installer.iss`](../installer.iss); it expects
  a built `dist\RepoDumper.exe` and includes the MIT license.

Run the test suite:

```bash
python -m unittest discover -s tests -v
```

Tests cover ignore scoping and negation, file eligibility and encodings, cancellation,
atomic output behavior, and recent-path history ordering, limits, and validation.
