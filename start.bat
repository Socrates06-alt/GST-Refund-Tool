@echo off
rem Starts the GST refund tool on this computer and opens it in the browser.
rem The first start downloads what the tool needs into %LOCALAPPDATA%\GST-Refund-Tool.
rem Nothing else on the computer is changed, and no one else can open the tool.
setlocal EnableExtensions DisableDelayedExpansion
title GST refund tool
cd /d "%~dp0"
if not exist "backend\app\local.py" goto not_unzipped

set "TOOL=%LOCALAPPDATA%\GST-Refund-Tool\program"
set "UV_VERSION=0.14.0"
set "UV_SHA256=4599e5fcab7f4eb1c1524c2ead0a95f825971b5d32015cdc22477193b4b7e27f"
set "UV=%TOOL%\uv-%UV_VERSION%\uv.exe"
set "UV_CACHE_DIR=%TOOL%\downloads"
set "UV_PYTHON_INSTALL_DIR=%TOOL%\python"
set "UV_PROJECT_ENVIRONMENT=%TOOL%\packages"
set "UV_PYTHON=3.13"
set "UV_PYTHON_PREFERENCE=only-managed"
set "UV_PYTHON_INSTALL_REGISTRY=0"
set "UV_NO_CONFIG=1"
set "PYTHONUTF8=1"
set "PYTHONPATH="
set "PYTHONHOME="

if exist "%UV%" goto packages
echo Getting the tool ready. The first time takes a few minutes and needs the internet.
echo.
if not exist "%TOOL%\uv-%UV_VERSION%" mkdir "%TOOL%\uv-%UV_VERSION%"
set "ZIP=%TOOL%\uv.zip"
"%SystemRoot%\System32\curl.exe" -fL --retry 3 --progress-bar -o "%ZIP%" "https://github.com/astral-sh/uv/releases/download/%UV_VERSION%/uv-x86_64-pc-windows-msvc.zip"
if errorlevel 1 goto no_download
"%SystemRoot%\System32\certutil.exe" -hashfile "%ZIP%" SHA256 | "%SystemRoot%\System32\findstr.exe" /i "%UV_SHA256%" >nul
if errorlevel 1 goto no_download
"%SystemRoot%\System32\tar.exe" -xf "%ZIP%" -C "%TOOL%\uv-%UV_VERSION%"
if errorlevel 1 goto no_download
del "%ZIP%"

:packages
cd backend
"%UV%" sync --quiet --frozen --no-install-project --extra local
if errorlevel 1 goto no_download

echo Starting the tool. It opens in your browser.
"%TOOL%\packages\Scripts\python.exe" -m app.local %*
if errorlevel 1 goto stopped
exit /b 0

:not_unzipped
echo Unzip the whole folder first, then double-click start.bat in it.
goto wait

:no_download
echo.
echo Couldn't download what the tool needs. Check the internet, then start again.
goto wait

:stopped
echo.
echo The tool stopped. Start it again. If it stops again, send a photo of this window.

:wait
echo.
pause
exit /b 1
