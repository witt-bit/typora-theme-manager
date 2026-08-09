@echo off
:: ttm.cmd — Typora Theme Manager wrapper for Windows (CMD)
::
:: Auto-detects Python 3 and runs typora-theme-manager.py from the same directory.
::
:: Usage:  ttm list | ttm install <id> | ttm validate  ...

setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
set "MAIN=%SCRIPT_DIR%typora-theme-manager.py"
set "PYTHON="

:: ---- find python3 ----
for %%p in (python3 python) do (
    where %%p >nul 2>&1
    if not errorlevel 1 (
        for /f "tokens=2 delims= " %%v in ('%%p --version 2^>^&1') do (
            set "VER=%%v"
            for /f "tokens=1 delims=." %%a in ("!VER!") do set "MAJOR=%%a"
            if !MAJOR! geq 3 (
                set "PYTHON=%%p"
                goto :found
            )
        )
    )
)

:found
if "%PYTHON%"=="" (
    echo Error: Python 3.9+ is required but was not found in PATH.
    echo Install it from https://www.python.org/downloads/
    exit /b 1
)

"%PYTHON%" "%MAIN%" %*
