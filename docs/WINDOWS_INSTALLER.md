# Building the Windows Installer

This guide describes how to build Repo Dumper locally on Windows and create a
user-installable setup `.exe`. The `build_windows.ps1` script uses PyInstaller for the
application executable and Inno Setup for the installer. It does not use GitHub
Actions.

Run the commands from the repository root in PowerShell.

## What the build produces

The two executables serve different purposes:

1. `dist\RepoDumper.exe` is the packaged application.
2. `installer\RepoDumper_Setup.exe` is the installer users run to install the app.

The Inno Setup definition in `installer.iss` installs the app under Program Files,
creates a Start Menu shortcut, offers an optional desktop shortcut, and offers to
launch the app after installation. Because the target is Program Files, setup requests
administrator permission by default.

## Prerequisites

- Windows 64-bit
- Python 3.9 or newer available on `PATH` (the script does not install Python itself)
- PowerShell

The repository includes the original, signed Inno Setup 7.1.1 installer at
`tools\innosetup-7.1.1-x64.exe`. The script first checks `PATH`, registered install
locations, and standard install folders for `ISCC.exe`. If it cannot find the compiler,
it verifies the bundled installer's signature and version, opens its setup wizard, and
continues after installation completes.

The bundled Inno Setup installer is unmodified third-party software. See the
[Inno Setup license](https://jrsoftware.org/files/is/license.txt) and
[official downloads page](https://jrsoftware.org/isdl.php). Inno Setup 7 reports
non-commercial use in its compiler; check the current licensing requirements if your
use is commercial. Keep the upstream license notices with the bundled installer.

## Create the installer

From the repository root, run:

```powershell
.\build_windows.ps1
```

The script creates `.venv` if it does not exist. It reuses an existing `.venv` (even
when that environment is active), installs the project requirements and PyInstaller,
builds `dist\RepoDumper.exe`, then compiles `installer\RepoDumper_Setup.exe`. If it
needs to install Inno Setup, complete the setup wizard when it opens; the build
continues automatically after the installer exits.

Python itself must already be installed. If no suitable Python is available, the
script stops with an error rather than installing a system-wide Python runtime.

## Build only the application executable manually

PyInstaller is a build-time tool and is not required to run the project from source.
If you only need the standalone app executable, install PyInstaller into `.venv` if
needed:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
```

Then build from the repository root:

```powershell
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean --onefile --windowed --name RepoDumper --icon=assets\repo_dumper.ico --add-data "assets;assets" app.py
```

This packages the Python application and its runtime dependencies into a single
windowed executable. The `assets` directory is included so the application logo and
icon are available when running the packaged app.

The output is:

```text
dist\RepoDumper.exe
```

Run this executable once before creating the installer:

```powershell
.\dist\RepoDumper.exe
```

Check that the GUI opens, branding is present, and an export completes successfully.

## Build the installer manually

Before each release, update `MyAppVersion` near the top of `installer.iss` to the
version being released. The current installer script uses a fixed output filename.

If Inno Setup's compiler is available on `PATH`, compile the installer with:

```powershell
iscc .\installer.iss
```

If Inno Setup 7.1.1 is installed for the current user, the compiler is commonly at:

```powershell
& "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe" .\installer.iss
```

Check whether the compiler exists at that path with:

```powershell
Test-Path "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe"
```

If the result is `False`, use the compiler path reported by your Inno Setup
installation. The `build_windows.ps1` script performs this lookup automatically.

The installer script expects these files to exist:

- `dist\RepoDumper.exe`
- `assets\repo_dumper.ico`
- `LICENSE`

The resulting installer is:

```text
installer\RepoDumper_Setup.exe
```

## Release checks

Before sharing the installer:

1. Install it on a Windows machine, preferably one that does not have the development
   environment.
2. Launch Repo Dumper from the Start Menu shortcut and verify its icon and export
   workflow.
3. If selected during setup, verify the desktop shortcut.
4. Uninstall the app and confirm the uninstaller completes.
5. Upload `installer\RepoDumper_Setup.exe` to the release manually. The `dist` and
   `installer` output directories are ignored by Git and should not be committed.

`AppPublisher` in `installer.iss` sets the publisher metadata displayed in Windows'
installed-app listing. It does not sign the installer. This build does not use a
Repo Dumper code-signing certificate, so Windows may still show “Unknown publisher”
in the UAC prompt or a reputation warning when users download and run it. Showing a
verified publisher in that prompt requires signing the installer with a trusted
Authenticode code-signing certificate issued to the publisher; changing this text
alone cannot do that.

## User data and uninstall

Recent repository and output paths are stored per user under
`%LOCALAPPDATA%\RepoDumper\recent_paths.json`. They are outside the installation
directory, and the current Inno Setup script does not remove them during uninstall.

## Troubleshooting

### PyInstaller is not found

Install it into the same virtual environment used for the build:

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
```

### Inno Setup's compiler is not found

Run `.\build_windows.ps1`; it will start the bundled Inno Setup installer when no
compiler is detected. If you have already installed Inno Setup in a custom location,
add `ISCC.exe` to `PATH` or rerun the script after registering the installation.

### The packaged app is missing its logo or icon

Build from the repository root and keep both `--icon=assets\repo_dumper.ico` and
`--add-data "assets;assets"` in the PyInstaller command.
