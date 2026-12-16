@echo off
setlocal
cd /d "%~dp0"
title sa7bi - Windows Desktop Assistant
echo ==================================================
echo          sa7bi - Starting Setup & Launch
echo ==================================================

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.10+ from https://python.org
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

echo [2/3] Installing required libraries (first run may take 1-2 minutes)...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install core libraries. Check your internet connection.
    pause
    exit /b 1
)

echo [Optional] Installing microphone support (pyaudio)...
".venv\Scripts\python.exe" -m pip install pyaudio >nul 2>nul

echo [3/3] Launching sa7bi...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo [ERROR] sa7bi exited with an error.
    pause
)
