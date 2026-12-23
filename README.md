# Repo Dumper 🗂️

A **modern, GUI-based Python desktop tool** that exports an entire Git repository  
— **folder structure + source code** — into a **single, human-readable text file**,  
while respecting repository `.gitignore` rules.

Built for **developers, reviewers, auditors, and LLM workflows**.

---

## 🚀 Why Repo Dumper?

Large Language Models (LLMs) and offline reviewers work best when they receive:
- Full repository structure
- Complete source code
- Clean, predictable formatting
- No binary noise

**Repo Dumper packages repository content into one readable text file.**

---

## ✨ Key Features

### 📁 Repository Awareness
- Accurate recursive folder tree
- Clean, readable hierarchy
- Emoji-enhanced structure output

### 🧠 Git-Smart Ignoring
- Applies root and nested `.gitignore` rules, including anchored patterns and negations
- Hard-excludes:
  - `.git`
  - `.idea`
  - `.venv`
  - `__pycache__`
- `.gitignore` files are used for filtering **but never dumped**

### 📄 Source Code Extraction
- Includes full content of all text-based files
- Includes documentation and dependency lockfiles such as `README.md` and `package-lock.json`
- Skips:
  - Images
  - Media
  - Archives
  - Executables
  - Files larger than 1 MiB
- Skipped binary, oversized, and unsupported-encoding files are identified in the dump
- UTF-8, UTF-8 BOM, UTF-16 BOM, and UTF-32 BOM text files are supported
- Symbolic links are not followed
- Binary detection via:
  - File extension
  - Byte-level content sniffing

### 🖥️ Modern Desktop GUI
- Clean, dark-themed interface
- Built using **Tkinter + ttk**
- Non-blocking background processing
- Progress bar & live status updates

### 🔒 Sharing Safely
- Ignored files are never read
- No `.git` metadata included
- An existing output file inside the repository is excluded from the scan
- Review the generated dump before sharing: this tool does **not** detect or redact secrets
- `.gitignore` is not a guarantee that credentials or private data are excluded

---

## 📸 Screenshots

### Main Application Window
![Main UI](screenshots/main_ui.png)

### Repository Selection
![Browse Repository](screenshots/browsing_repo.png)

### Dump Completed
![Dump Completed](screenshots/completed_dump.png)
---

## 📂 Project Structure

```text
repo_dumper/
│
├── app.py                     # Application entry point
├── build_windows.ps1          # Local one-command Windows installer build
├── core/
│   ├── models.py              # Shared scan result types
│   ├── scanner.py             # Repository traversal & ignore logic
│   └── writer.py              # Atomic output formatting
├── ui/
│   ├── main_window.py         # GUI composition and workflow
│   ├── theme.py               # Colors and ttk styles
│   ├── title_bar.py           # Reusable custom title-bar widget
│   └── window_chrome.py       # Windows frame and title-bar behavior
├── utils/
│   ├── file_utils.py          # Binary & size detection helpers
│   └── recent_paths.py        # Device-local recent path history
├── tests/                     # Core and recent-path tests
├── assets/
│   ├── repo_dumper.ico        # Windows window/taskbar and installer icon
│   ├── repo_dumper.png        # In-app logo
│   └── repo_dumper.svg        # Editable vector logo source
├── tools/
│   └── innosetup-7.1.1-x64.exe # Bundled Inno Setup bootstrapper
├── docs/                      # User guides, commands, and technical documentation
├── installer.iss              # Inno Setup installer definition
├── .editorconfig               # Shared whitespace and indentation rules
├── requirements.txt
├── LICENSE
└── README.md
```

## 📚 Documentation

- [Feature guide](docs/FEATURES.md) — user workflow, recent paths, filtering, progress,
  output format, and sharing guidance.
- [Command reference](docs/COMMANDS.md) — commands for setup, running, testing, and
  optional Windows packaging.
- [Windows installer guide](docs/WINDOWS_INSTALLER.md) — local steps for building the
  app executable and installer with the PowerShell build script.
- [Technical documentation](docs/TECHNICAL.md) — architecture, threading, scanner
  behavior, output writing, local history, module boundaries, and coding conventions.
- [Documentation index](docs/README.md)

---

## 🛠️ Installation

### Clone the repository
```bash
git clone https://github.com/chetan-maikhuri/repo_dumper.git
cd repo_dumper
```

### Install dependencies
```bash
pip install -r requirements.txt
```

> Only one external dependency: **pathspec**
> Python 3.9 or newer is required.

For complete Windows PowerShell setup and build commands, see the
[command reference](docs/COMMANDS.md).

---

## ▶️ Usage

```bash
python app.py
```

### Steps
1. Select the Git repository folder
2. Choose the output `.txt` file
3. Click **Generate Repository Dump**
4. Done 🎉

Both path fields are editable dropdowns: choose one of the recent locations or type
and browse to a new one. The app keeps up to 10 repository folders and 10 output paths
on this device. On Windows, this path-only history is stored at
`%LOCALAPPDATA%\RepoDumper\recent_paths.json`; it is not uploaded. Delete that file to
clear the history.

The export can be cancelled while scanning or writing. The destination file is replaced
only after a complete successful export, so a failed or cancelled run preserves any
previous output file.

---

## 📦 Output Format

The generated text file contains:
1. Repository Structure
2. Full Source Code Contents
3. Execution Summary

---

## 🧠 Ideal Use Cases

- Sharing repositories with LLMs (ChatGPT, Claude, Gemini)
- Code reviews & audits
- Documentation snapshots
- Offline repository analysis
- Repository handovers after reviewing the generated dump

---

## 🔮 Future Enhancements

- Dump preview before export
- Markdown / JSON output formats
- Configurable ignore rules
- Theme switch (Light/Dark)

## 🧪 Tests

Run the automated scanner and writer tests with Python's standard library:

```bash
python -m unittest discover -s tests -v
```

---

## 📜 License

This project is licensed under the **MIT License**.

✔️ Free for personal and commercial use
✔️ Modification and redistribution permitted
✔️ No warranty provided

---

## 👨‍💻 Author

Built with ❤️ by **Chetan** 

Focused on developer tooling, clarity, and productivity.
