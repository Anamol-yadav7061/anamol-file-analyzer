# ANAMOL FILE ANALYZER — Windows PowerShell Installer
# Run: powershell -ExecutionPolicy Bypass -File install.ps1
param([switch]$InstallPython, [switch]$Minimal)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

Write-Host "============================================================"
Write-Host " ANAMOL FILE ANALYZER - Windows PowerShell Installer"
Write-Host "============================================================"

$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command py -ErrorAction SilentlyContinue }

if (-not $py -and ($InstallPython -or (Get-Command winget -ErrorAction SilentlyContinue))) {
    Write-Host "[*] Installing Python via winget..."
    winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'User') + ';' +
                [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $py = Get-Command python -ErrorAction SilentlyContinue
}

if (-not $py) {
    Write-Host "[X] Python 3.9+ not found. Run: winget install -e --id Python.Python.3.12"
    exit 1
}

# Optional tools (winget), skipped with -Minimal
if (-not $Minimal -and (Get-Command winget -ErrorAction SilentlyContinue)) {
    foreach ($id in @('OliverM.SexiGear.ExifTool', 'Gyan.FFmpeg')) {
        winget list --id $id 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[*] Optional: installing $id (can be skipped)..."
            winget install -e --id $id --accept-package-agreements --accept-source-agreements
        }
    }
}

$root = $PSScriptRoot
if (-not $root -or -not (Test-Path (Join-Path $root 'bootstrap.py'))) {
    $base = if ($env:ANAMOL_BASE_URL) { $env:ANAMOL_BASE_URL } else {
        'https://raw.githubusercontent.com/Anamol-yadav7061/anamol-file-analyzer/main'
    }
    $root = Join-Path $env:TEMP ('anamol-file-analyzer-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    $files = @('bootstrap.py', 'pyproject.toml', 'README.md', 'LICENSE',
               'anamol_analyzer/__init__.py', 'anamol_analyzer/__main__.py',
               'anamol_analyzer/cli.py', 'anamol_analyzer/core.py',
               'anamol_analyzer/media.py', 'anamol_analyzer/archive.py',
               'anamol_analyzer/platform_utils.py', 'anamol_analyzer/theme.py')
    foreach ($f in $files) {
        $dest = Join-Path $root $f
        New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
        Invoke-WebRequest -Uri "$base/$f" -OutFile $dest -UseBasicParsing
    }
}

$bootstrapArgs = @()
if ($Minimal) { $bootstrapArgs += '--no-path' }
Write-Host "[*] Python: $($py.Source)"
& $py.Source (Join-Path $root 'bootstrap.py') @bootstrapArgs
exit $LASTEXITCODE
