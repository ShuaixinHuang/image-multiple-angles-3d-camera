@echo off
setlocal EnableExtensions DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
set "PYTHONUTF8=1"
set "GRADIO_SERVER_NAME=127.0.0.1"
set "GRADIO_ANALYTICS_ENABLED=False"
set "UV_PYTHON_INSTALL_DIR=%CD%\.camera-windows\python"
set "UV_PYTHON_BIN_DIR=%CD%\.camera-windows\bin"
set "VENV=.camera-windows\venv"
set "PYTHON_EXE=%VENV%\Scripts\python.exe"
set "UV=.camera-windows\bin\uv.exe"
if exist "%UV%" goto setup
where.exe /q uv.exe
if not errorlevel 1 (
    set "UV=uv.exe"
    goto setup
)
call :download_uv
if errorlevel 1 goto failed

:setup
echo Preparing Python and dependencies for the %~1 edition...
if not exist "%PYTHON_EXE%" (
    "%UV%" venv --python 3.11 "%VENV%"
    if errorlevel 1 goto failed
)
"%UV%" pip install --python "%PYTHON_EXE%" -r requirements.txt
if errorlevel 1 goto failed
if /i "%~2"=="--install-only" goto done
if not defined DASHSCOPE_API_KEY echo Preview only. Set DASHSCOPE_API_KEY before launching to generate images.
set "BROWSER_FLAG=--open-browser"
if /i "%~2"=="--no-browser" set "BROWSER_FLAG="
"%PYTHON_EXE%" app.py "%~1" %BROWSER_FLAG%
if errorlevel 1 goto failed

:done
popd
exit /b 0

:failed
echo Setup or launch failed. Check the messages above and see DEPLOYMENT.md.
if "%~2"=="" pause
popd
exit /b 1

:download_uv
setlocal
echo Downloading uv from the official Astral release...
set "ARCH=%PROCESSOR_ARCHITECTURE%"
if defined PROCESSOR_ARCHITEW6432 set "ARCH=%PROCESSOR_ARCHITEW6432%"
if /i "%ARCH%"=="AMD64" (
    set "TARGET=x86_64"
    set "SHA256=6dbb02d79e419522f1c500f0adb1cddcff0cda7d59b0d66ea7f5e3b4a1b2f5f0"
) else if /i "%ARCH%"=="ARM64" (
    set "TARGET=aarch64"
    set "SHA256=115b54cb823bc48260670f5782001add6067ac8d98d18c8263a833704e287de9"
) else (
    echo A 64-bit version of Windows is required.
    exit /b 1
)
set "URL=https://github.com/astral-sh/uv/releases/download/0.12.19/uv-%TARGET%-pc-windows-msvc.zip"
rem A parent PowerShell 7 session can shadow the Windows PowerShell 5.1 modules.
set "PSModulePath=%SystemRoot%\System32\WindowsPowerShell\v1.0\Modules"
powershell.exe -NoProfile -NonInteractive -Command ^
    "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue';" ^
    "$dir = New-Item -ItemType Directory -Force '.camera-windows\bin';" ^
    "$zip = Join-Path $dir.FullName 'uv.zip';" ^
    "try {" ^
    "  Invoke-WebRequest -UseBasicParsing -Uri $env:URL -OutFile $zip -TimeoutSec 180;" ^
    "  if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $env:SHA256) { throw 'uv checksum mismatch' };" ^
    "  Expand-Archive -LiteralPath $zip -DestinationPath $dir.FullName -Force" ^
    "} finally { Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue }"
exit /b %errorlevel%
