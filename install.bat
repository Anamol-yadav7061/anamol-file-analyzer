@echo off
setlocal EnableExtensions
chcp 65001 >nul 2>&1
echo ============================================================
echo  ANAMOL FILE ANALYZER - Windows Installer
echo ============================================================

set "PY="
where python >nul 2>&1
if not errorlevel 1 set "PY=python"
if not defined PY (
    where py >nul 2>&1
    if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
    echo [X] Python 3.9+ not found.
    echo     Install: winget install -e --id Python.Python.3.12
    echo     Or download from https://www.python.org/downloads/
    echo     Remember to tick "Add Python to PATH".
    exit /b 1
)

echo [*] Python: %PY%
%PY% "%~dp0bootstrap.py" %*
exit /b %ERRORLEVEL%
