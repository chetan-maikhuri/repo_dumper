# Project Command Reference

These commands use Windows PowerShell and assume Python 3.9 or newer. Run commands
from the repository root unless noted otherwise.

## Set up the project

Clone the repository and enter its folder:

```powershell
git clone https://github.com/chetan-maikhuri/repo_dumper.git
Set-Location repo_dumper
```

Create a virtual environment and install the project dependencies:

```powershell
python --version
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The virtual environment's Python is invoked directly, so activating it is optional.
To activate it in PowerShell instead:

```powershell
.\.venv\Scripts\Activate.ps1
```

## Run the desktop app

From the repository root:

```powershell
.\.venv\Scripts\python.exe app.py
```

Then choose a repository folder and an output file in the GUI. Previously used paths
are available in the editable dropdowns.

## Run tests and compile-check the source

Run all unit tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Compile the application and test modules to check Python syntax:

```powershell
.\.venv\Scripts\python.exe -m compileall -q app.py core ui utils tests
```

## Build a Windows executable (optional)

PyInstaller is a build-time tool and is not required to run the project from source.
For the complete local Windows installer workflow and release checks, see the
[Windows installer guide](WINDOWS_INSTALLER.md).

Build both the packaged application and installable setup executable with the local
PowerShell script:

```powershell
.\build_windows.ps1
```

The script creates `.venv` if needed, installs Python requirements and PyInstaller,
checks for Inno Setup, and builds both executables. If Inno Setup is not installed,
it starts the signed installer bundled under `tools\`; complete its setup wizard and
the build will continue.

The manual commands below are available when you only need to build an individual
stage.

Install it into the virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
```

Build the single-file, windowed application from the repository root:

```powershell
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean --onefile --windowed --name RepoDumper --icon=assets\repo_dumper.ico --add-data "assets;assets" app.py
```

The executable is created at:

```text
dist\RepoDumper.exe
```

## Build the Inno Setup installer (optional)

Build the executable first, then run the Inno Setup compiler from the repository root:

```powershell
& "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe" .\installer.iss
```

If Inno Setup is installed elsewhere, use its `ISCC.exe` path. The
[Windows installer guide](WINDOWS_INSTALLER.md) documents the bundled installer and
the automatic compiler lookup performed by `build_windows.ps1`.

The installer script expects `dist\RepoDumper.exe`, `assets\repo_dumper.ico`, and
`LICENSE` to be present. Its output is:

```text
installer\RepoDumper_Setup.exe
```

## Common setup issue

If Python reports `ModuleNotFoundError: No module named 'pathspec'`, install the
requirements using the same interpreter used to launch the app:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
