@echo off
REM TRACK - Hand Gesture Mouse Controller Launcher
REM This script checks Python version and launches the application

echo TRACK - Hand Gesture Mouse Controller
echo =====================================

REM Check Python version
python --version 2>nul
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.10-3.12 from https://www.python.org/downloads/
    pause
    exit /b 1
)

REM Check if we're in the right directory
if not exist "src\main.py" (
    echo ERROR: Cannot find src\main.py
    echo Please run this script from the TRACK directory
    pause
    exit /b 1
)

REM Run the application
echo Starting TRACK...
python src\main.py %*

REM If the application exits with an error, pause to show the message
if errorlevel 1 (
    echo.
    echo Application exited with an error.
    pause
)
