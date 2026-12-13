@echo off
setlocal
cd /d "%~dp0"

title Video Subtitle Generator - Installation

echo Downloading verified environment manager...

powershell -NoProfile -NonInteractive -Command "$ErrorActionPreference = 'Stop'; $tmp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()); New-Item -ItemType Directory -Path $tmp | Out-Null; try { $zip = Join-Path $tmp 'uv.zip'; Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/astral-sh/uv/releases/download/0.13.14/uv-x86_64-pc-windows-msvc.zip' -OutFile $zip; if ((Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash -ne '6590eab7ee7abf178b34ac8213e3b9ecff61c79c04a4f84cc381481cd0269113') { throw 'uv checksum mismatch' }; Expand-Archive -LiteralPath $zip -DestinationPath (Join-Path $tmp 'extracted'); $uv = @(Get-ChildItem -Path (Join-Path $tmp 'extracted') -Filter 'uv.exe' -File -Recurse); if ($uv.Count -ne 1) { throw 'Unexpected archive contents' }; New-Item -ItemType Directory -Path '.tools' -Force | Out-Null; Copy-Item -LiteralPath $uv[0].FullName -Destination '.tools\uv.exe' -Force } finally { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }"
if errorlevel 1 goto fail

echo Installing Python...
".tools\uv.exe" python install 3.12.16
if errorlevel 1 goto fail

".tools\uv.exe" venv --python 3.12.16 --managed-python --clear .venv
if errorlevel 1 goto fail

echo Installing dependencies...
".tools\uv.exe" pip sync --python ".venv\Scripts\python.exe" --require-hashes --only-binary :all: locks/windows-x64.txt
if errorlevel 1 goto fail

echo.
choice /C YN /M "Install NVIDIA GPU support (approximately 1.3 GB)"
if errorlevel 2 goto verify

".venv\Scripts\python.exe" translate.py --install-gpu
if errorlevel 1 echo NVIDIA setup failed. CPU processing remains available.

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
