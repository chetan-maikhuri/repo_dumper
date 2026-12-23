[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$repositoryRoot = $PSScriptRoot
$virtualEnvironment = Join-Path $repositoryRoot ".venv"
$virtualPython = Join-Path $virtualEnvironment "Scripts\python.exe"
$bundledInnoSetup = Join-Path $repositoryRoot "tools\innosetup-7.1.1-x64.exe"

function Find-InnoSetupCompiler {
    $command = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
    if ($command) {
        return $command.Source
    }

    $uninstallKeys = @(
        "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
        "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
    )
    foreach ($key in $uninstallKeys) {
        $installations = Get-ItemProperty -Path $key -ErrorAction SilentlyContinue
        foreach ($installation in $installations) {
            $displayName = $installation.PSObject.Properties["DisplayName"]
            $installLocation = $installation.PSObject.Properties["InstallLocation"]
            if (
                $displayName -and
                $displayName.Value -like "Inno Setup*" -and
                $installLocation -and
                $installLocation.Value
            ) {
                $candidate = Join-Path $installLocation.Value "ISCC.exe"
                if (Test-Path -LiteralPath $candidate) {
                    return $candidate
                }
            }
        }
    }

    $programDirectories = @($env:ProgramFiles, ${env:ProgramFiles(x86)})
    foreach ($programDirectory in $programDirectories) {
        if (-not $programDirectory) {
            continue
        }
        foreach ($version in @("7", "6")) {
            $candidate = Join-Path $programDirectory "Inno Setup $version\ISCC.exe"
            if (Test-Path -LiteralPath $candidate) {
                return $candidate
            }
        }
    }

    return $null
}

function Get-PythonVersion {
    param([string]$PythonPath)

    $versionText = & $PythonPath -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not query the Python version at '$PythonPath'."
    }

    try {
        return [Version]::Parse($versionText)
    }
    catch {
        throw "Could not parse Python version '$versionText'."
    }
}

Push-Location $repositoryRoot
try {
    if ($env:OS -ne "Windows_NT") {
        throw "This build script can only run on Windows."
    }

    if (-not (Test-Path -LiteralPath $virtualPython)) {
        if (Test-Path -LiteralPath $virtualEnvironment) {
            throw "The .venv folder exists but has no Python executable. Repair it or remove it, then rerun this script."
        }

        $systemPython = Get-Command "python.exe" -ErrorAction SilentlyContinue
        $pythonArguments = @()
        if (-not $systemPython) {
            $pythonLauncher = Get-Command "py.exe" -ErrorAction SilentlyContinue
            if (-not $pythonLauncher) {
                throw "Python 3.9 or newer is required. Install Python, then rerun this script."
            }
            $systemPython = $pythonLauncher
            $pythonArguments = @("-3")
        }

        $systemVersionText = & $systemPython.Source @pythonArguments -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
        if ($LASTEXITCODE -ne 0) {
            throw "Could not run Python using '$($systemPython.Source)'."
        }
        if ([Version]::Parse($systemVersionText) -lt [Version]"3.9") {
            throw "Python 3.9 or newer is required; found Python $systemVersionText."
        }

        Write-Host "Creating the project virtual environment..."
        & $systemPython.Source @pythonArguments -m venv $virtualEnvironment
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $virtualPython)) {
            throw "Could not create the project virtual environment."
        }
    }

    $pythonVersion = Get-PythonVersion -PythonPath $virtualPython
    if ($pythonVersion -lt [Version]"3.9") {
        throw "Python 3.9 or newer is required; found Python $pythonVersion in .venv."
    }

    Write-Host "Installing project and build dependencies..."
    & $virtualPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw "Could not upgrade pip in .venv."
    }
    & $virtualPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install project requirements."
    }
    & $virtualPython -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) {
        throw "Could not install PyInstaller."
    }

    $innoCompiler = Find-InnoSetupCompiler
    if (-not $innoCompiler) {
        if (-not (Test-Path -LiteralPath $bundledInnoSetup)) {
            throw "Inno Setup is not installed and its bundled installer is missing: $bundledInnoSetup"
        }

        $signature = Get-AuthenticodeSignature -LiteralPath $bundledInnoSetup
        if (
            $signature.Status -ne "Valid" -or
            $signature.SignerCertificate.Subject -notmatch "Pyrsys B\.V\."
        ) {
            throw "The bundled Inno Setup installer does not have a valid expected publisher signature."
        }

        $productVersion = (Get-Item -LiteralPath $bundledInnoSetup).VersionInfo.ProductVersion
        if ($productVersion -ne "7.1.1") {
            throw "Expected bundled Inno Setup 7.1.1, found '$productVersion'."
        }

        Write-Host "Inno Setup was not found. Starting the bundled installer."
        Write-Host "Complete its setup wizard; this build will resume afterward."
        $setupProcess = Start-Process `
            -FilePath $bundledInnoSetup `
            -Wait `
            -PassThru
        if ($setupProcess.ExitCode -ne 0) {
            throw "The Inno Setup installer exited with code $($setupProcess.ExitCode)."
        }

        $innoCompiler = Find-InnoSetupCompiler
        if (-not $innoCompiler) {
            throw "Inno Setup did not install ISCC.exe. Rerun the script after completing its setup."
        }
    }

    Write-Host "Building dist\RepoDumper.exe..."
    $pyInstallerArguments = @(
        "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name", "RepoDumper",
        "--icon=assets\repo_dumper.ico",
        "--add-data", "assets;assets",
        "app.py"
    )
    & $virtualPython @pyInstallerArguments
    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed to build dist\RepoDumper.exe."
    }

    if (-not (Test-Path -LiteralPath "dist\RepoDumper.exe")) {
        throw "PyInstaller finished without creating dist\RepoDumper.exe."
    }

    Write-Host "Building installer\RepoDumper_Setup.exe with $innoCompiler..."
    & $innoCompiler ".\installer.iss"
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup failed to build installer\RepoDumper_Setup.exe."
    }

    if (-not (Test-Path -LiteralPath "installer\RepoDumper_Setup.exe")) {
        throw "Inno Setup finished without creating installer\RepoDumper_Setup.exe."
    }

    Write-Host ""
    Write-Host "Windows installer created successfully:" -ForegroundColor Green
    Write-Host (Join-Path $repositoryRoot "installer\RepoDumper_Setup.exe")
}
catch {
    Write-Host "Windows build failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
finally {
    Pop-Location
}
