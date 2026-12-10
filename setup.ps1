# One-step setup for resume-tailor on Windows (PowerShell).
#
#   powershell -ExecutionPolicy Bypass -File setup.ps1          ask before each install
#   powershell -ExecutionPolicy Bypass -File setup.ps1 -Yes     install without asking
#   powershell -ExecutionPolicy Bypass -File setup.ps1 -DryRun  print what it would do
#
# Installs what the checks need with winget: Python 3 if missing, MiKTeX (pdflatex,
# set to fetch missing LaTeX packages on its own) and Poppler (pdfinfo, pdftotext).
# Then runs the skill's own setup check.
param([switch]$Yes, [switch]$DryRun)
$ErrorActionPreference = "Stop"
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path

function Have($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }
function Ask($question) {
    if ($Yes -or $DryRun) { return $true }
    $reply = Read-Host "$question [y/N]"
    return $reply -match '^(y|yes)$'
}
function Run($cmd) {
    Write-Host "  > $cmd"
    if (-not $DryRun) { Invoke-Expression $cmd }
}
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
                [Environment]::GetEnvironmentVariable("Path", "User")
    foreach ($d in @("$env:LOCALAPPDATA\Programs\MiKTeX\miktex\bin\x64", "$env:ProgramFiles\MiKTeX\miktex\bin\x64")) {
        if ((Test-Path $d) -and ($env:Path -notlike "*$d*")) { $env:Path = "$d;$env:Path" }
    }
}

Write-Host "== resume-tailor setup =="
if (-not (Have "winget")) {
    Write-Host "winget (the Windows package manager) isn't available. Install 'App Installer' from the"
    Write-Host "Microsoft Store, or follow the README's Prerequisites to install the tools by hand."
    exit 1
}
Refresh-Path

# 1. Python
function Find-Python {
    foreach ($p in @("py -3", "python", "python3")) {
        $exe = $p.Split(" ")[0]
        if (Have $exe) {
            $ok = & cmd /c "$p -c ""import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)"" 2>nul"
            if ($LASTEXITCODE -eq 0) { return $p }
        }
    }
    return $null
}
$Py = Find-Python
if (-not $Py) {
    Write-Host "Python 3.10 or newer isn't installed."
    if (Ask "Install Python 3.12 with winget?") {
        Run "winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements"
        Refresh-Path
        $Py = Find-Python
    }
    if (-not $Py -and -not $DryRun) { Write-Host "Install Python from https://www.python.org/downloads/ and rerun."; exit 1 }
    if (-not $Py) { $Py = "py -3" }
}
Write-Host "Python: $Py"

# 2. LaTeX (MiKTeX)
if (Have "pdflatex") {
    Write-Host "LaTeX: $((Get-Command pdflatex).Source)"
} else {
    Write-Host "LaTeX (pdflatex) isn't installed."
    if (Ask "Install MiKTeX with winget?") {
        Run "winget install --id MiKTeX.MiKTeX -e --accept-package-agreements --accept-source-agreements"
        Refresh-Path
    }
}
if ((Have "initexmf") -or $DryRun) {
    # let pdflatex fetch a missing LaTeX package itself instead of stopping to ask
    Run "initexmf --set-config-value [MPM]AutoInstall=1"
}

# 3. Poppler
if ((Have "pdftotext") -and (Have "pdfinfo")) {
    Write-Host "Poppler: $((Get-Command pdftotext).Source)"
} else {
    Write-Host "Poppler (pdfinfo, pdftotext) isn't installed. The checks read the finished PDF with it."
    if (Ask "Install Poppler with winget?") {
        Run "winget install --id oschwartz10612.Poppler -e --accept-package-agreements --accept-source-agreements"
        Refresh-Path
    }
    if (-not $DryRun -and -not (Have "pdftotext")) {
        Write-Host "If pdftotext still isn't found, open a new PowerShell window and rerun this script."
    }
}

# 4. The skill's own check
Write-Host ""
Write-Host "== setup check =="
$check = Join-Path $Here "resume-tailor\scripts\check_variant.py"
if ($DryRun) { Write-Host "  > $Py `"$check`" --check-setup"; exit 0 }
& cmd /c "$Py ""$check"" --check-setup"
Write-Host ""
Write-Host "Tools are ready when pdflatex, pdfinfo and pdftotext show PASS above."
Write-Host "A missing config.json or base resume is expected on a first run: open your agent in this"
Write-Host "folder and say `"Set up resume-tailor for me. My resume is at <path>.`""
