# ttm.ps1 — Typora Theme Manager wrapper for Windows (PowerShell)
#
# Auto-detects Python 3 and runs typora-theme-manager.py from the same directory.
#
# Usage:  ttm list | ttm install <id> | ttm validate  ...

$ErrorActionPreference = "Stop"

$scriptDir  = Split-Path -Parent $MyInvocation.MyCommand.Path
$main       = Join-Path $scriptDir "typora-theme-manager.py"
$python     = $null

# ---- find python3 ----
foreach ($candidate in @("python3", "python")) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($cmd) {
        $verStr = & $candidate --version 2>&1
        if ($verStr -match '.*?(\d+)\.(\d+)') {
            if ([int]$Matches[1] -ge 3) {
                $python = $candidate
                break
            }
        }
    }
}

if (-not $python) {
    Write-Host "Error: Python 3.9+ is required but was not found in PATH." -ForegroundColor Red
    Write-Host "Install it from https://www.python.org/downloads/"
    exit 1
}

& $python $main @args
exit $LASTEXITCODE
