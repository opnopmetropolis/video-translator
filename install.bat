@echo off
setlocal
cd /d "%~dp0"

title Video Subtitle Generator - Installation

set "UV_UNMANAGED_INSTALL=%CD%\.tools"

if not exist ".tools\uv.exe" (
    echo Installing environment manager...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    if errorlevel 1 goto fail
)

echo Installing Python...
".tools\uv.exe" python install 3.10
if errorlevel 1 goto fail

if not exist ".venv\Scripts\python.exe" (
    ".tools\uv.exe" venv --python 3.10 --managed-python .venv
    if errorlevel 1 goto fail
)

echo Installing dependencies...
".tools\uv.exe" pip install --python ".venv\Scripts\python.exe" --only-binary :all: -r requirements.txt
if errorlevel 1 goto fail

echo.
choice /C YN /M "Install NVIDIA GPU support (approximately 1.3 GB)"
if errorlevel 2 goto verify

".tools\uv.exe" pip install --python ".venv\Scripts\python.exe" --only-binary :all: -r requirements-gpu.txt
if errorlevel 1 goto fail

:verify
".venv\Scripts\python.exe" -c "import tkinter; import translate; print('Dependency check passed')"
if errorlevel 1 goto fail

echo.
echo Installation complete.
echo Double-click launch.bat to open the application.
pause
exit /b 0

:fail
echo.
echo Installation failed. See the errors above.
pause
exit /b 1
