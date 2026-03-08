@echo off
REM TRACK - Build Script for Windows Executable
REM Creates a standalone .exe using PyInstaller

echo TRACK - Building Windows Executable
echo ====================================

REM Check if PyInstaller is installed
python -c "import PyInstaller" 2>nul
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

REM Define paths
set "SCRIPT_DIR=%~dp0"
set "MAIN_SCRIPT=%SCRIPT_DIR%src\main.py"
set "ASSETS_DIR=%SCRIPT_DIR%assets"
set "OUTPUT_DIR=%SCRIPT_DIR%dist"

REM Create assets directory if it doesn't exist
if not exist "%ASSETS_DIR%" mkdir "%ASSETS_DIR%"

REM Download MediaPipe model if not present
if not exist "%ASSETS_DIR%\hand_landmarker.task" (
    echo Downloading MediaPipe hand landmark model...
    python -c "import urllib.request; urllib.request.urlretrieve('https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task', '%ASSETS_DIR%\hand_landmarker.task')"
)

REM Build the executable
echo Building executable...
pyinstaller --noconfirm --onefile --windowed ^
    --name "TRACK" ^
    --add-data "%ASSETS_DIR%;assets" ^
    --hidden-import "mediapipe" ^
    --hidden-import "cv2" ^
    --hidden-import "PIL" ^
    --hidden-import "pystray" ^
    --hidden-import "keyboard" ^
    --hidden-import "numpy" ^
    --collect-all "mediapipe" ^
    --distpath "%OUTPUT_DIR%" ^
    --workpath "%SCRIPT_DIR%build" ^
    "%MAIN_SCRIPT%"

if errorlevel 1 (
    echo.
    echo Build failed! Check the error messages above.
    pause
    exit /b 1
)

echo.
echo Build complete!
echo Executable created at: %OUTPUT_DIR%\TRACK.exe
echo.
echo Note: The executable may take a few seconds to start on first run.
pause
