@echo off
chcp 65001 >nul
title Pepper Console
cd /d "%~dp0"

set "PYTHONPATH=D://pynaoqi-python2.7-2.5.5.5-win32-vs2013//lib"
set "PYTHONIOENCODING=utf-8"

if not exist "C://Python27//python.exe" (
    echo [ERROR] C://Python27//python.exe not found. Need 32-bit Python 2.7.
    pause
    exit /b 1
)

if not exist "%PYTHONPATH%\naoqi.py" (
    echo [ERROR] pynaoqi not found: %PYTHONPATH%
    pause
    exit /b 1
)

echo Starting Pepper console, browser will open ...
echo Close this window to stop the server.
echo.

"C://Python27//python.exe" server.py

if errorlevel 1 (
    echo.
    echo [server exited] see the error above.
    pause
)
