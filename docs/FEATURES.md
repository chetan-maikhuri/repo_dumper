# Feature Guide

Repo Dumper creates one readable text file from a repository's directory tree and
eligible text files. This guide describes the app from a user's perspective.

## Typical workflow

```mermaid
flowchart TD
    A[Open Repo Dumper] --> B[Choose a recent repository or browse]
    B --> C[Choose a recent output path or browse]
    C --> D[Generate Repository Dump]
    D --> E{Inputs valid?}
    E -- No --> F[Correct the folder or output path]
    F --> D
    E -- Yes --> G[Scan folders and apply ignore rules]
    G --> H[Review file eligibility and collect text]
    H --> I[Write a temporary dump]
    I --> J{Export completed?}
    J -- Yes --> K[Replace destination and show success]
    J -- Cancelled or failed --> L[Keep existing destination unchanged]
```

1. Enter a repository folder or choose it from the editable dropdown. Use **Browse**
   to select a different folder.
2. Enter an output filename or choose a recent output from its dropdown. **Save As**
   opens a file picker.
3. Select **Generate Repository Dump**. The app scans in the background so the window
   remains responsive.
4. Use **Cancel** to stop an active scan or export. A completed export replaces the
   destination; an interrupted export leaves any previous destination intact.

## Recent locations

The dropdowns remember up to 10 repository folders and 10 output paths, most recent
first. Entries are recorded when an export is started, after the folder and output
path pass basic validation. The fields remain editable, so users can type or browse
to a new location at any time.

History contains paths only; it does not contain repository contents and is not
uploaded. On Windows, it is stored at:

```text
%LOCALAPPDATA%\RepoDumper\recent_paths.json
```

To clear the history, close the app and delete that file. If history cannot be read,
the app logs a warning and remains usable with manually entered or browsed paths. If
it cannot be saved, it warns the user and continues the export.

## Window controls

On Windows, Repo Dumper uses a compact branded title bar instead of the standard
system caption. Drag the title area to move the window, or double-click it to
maximize or restore. The controls on the right minimize, maximize/restore, and close
the app. Window resizing and normal taskbar behavior are retained.

On other platforms, the native title bar remains in use.

## What goes into a dump

### Repository structure

- The selected folder and traversed child folders are listed in sorted order.
- Files filtered by `.gitignore` or hard exclusions are not listed.
- The `.gitignore` files are read to apply rules but are not included in the output.
- An output file located inside the selected repository is excluded from that scan.

### File contents

- Text files are included, including documentation and dependency lockfiles.
- Root and nested `.gitignore` rules are applied, including anchored patterns and
  negations.
- `.git`, `.idea`, `.venv`, and `__pycache__` directories are always excluded.
- Binary files and files larger than 1 MiB are listed with a skip marker rather than
  having their contents exported.
- UTF-8, UTF-8 BOM, UTF-16 BOM, and UTF-32 BOM text files are decoded.
- A file that is not valid in a supported encoding is listed with an unsupported
  encoding marker.
- Symbolic links are skipped; their targets are not traversed.

### Output layout

The text output has three sections:

1. **Repository Structure**
2. **File Contents** — each entry is headed by its repository-relative path
3. **Summary** — counts for total, dumped, and skipped files, plus folders

Skipped files are represented explicitly. For example:

```text
FILE: assets/logo.png
[BINARY FILE SKIPPED]
```

## Progress and cancellation

- During scanning, the status line shows the current file when updates are available;
  the progress bar is indeterminate because the total work is not known in advance.
- During output writing, the progress bar tracks the files being written.
- Cancellation is checked between files and while writing output. The writer uses a
  temporary file in the destination directory and replaces the destination only when
  the export completes.

## Sharing and privacy

Repo Dumper does **not** scan for or redact secrets. `.gitignore` is not a guarantee
that credentials or private data are excluded. Review the generated dump before
sharing it publicly or with an external service.

## Run from source

```bash
python app.py
```

The scanner, writer, and recent-path behavior can be tested with:

```bash
python -m unittest discover -s tests -v
```
