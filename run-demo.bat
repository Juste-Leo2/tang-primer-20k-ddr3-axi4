@echo off
setlocal enabledelayedexpansion

echo =====================================================================
echo  Tang Primer 20K DDR3 Demo - Plug-and-Play Runner (Windows)
echo =====================================================================
echo.

set "SCRIPT_DIR=%~dp0"
set "TOOLS_DIR=%SCRIPT_DIR%tools"
set "UV_DIR=%TOOLS_DIR%\uv"
set "UV_EXE=%UV_DIR%\uv.exe"
set "UV_VER=0.13.15"
set "UV_URL=https://github.com/astral-sh/uv/releases/download/%UV_VER%/uv-x86_64-pc-windows-msvc.zip"

set "OSS_DIR=%TOOLS_DIR%\oss-cad-suite"
set "OSS_REL=2026-12-11"
set "OSS_TAG=20261211"
set "OSS_URL=https://github.com/YosysHQ/oss-cad-suite-build/releases/download/%OSS_REL%/oss-cad-suite-windows-x64-%OSS_TAG%.tgz"
set "OSS_MARKER=%OSS_DIR%\.oss-cad-suite-version"
set "OFL_EXE=%OSS_DIR%\bin\openFPGALoader.exe"

if not exist "%TOOLS_DIR%" mkdir "%TOOLS_DIR%"

:: 1. Local uv (no PATH pollution, manages Python 3.11 + pyserial automatically)
echo [1/3] Checking local uv runner...
if exist "%UV_EXE%" (
    echo [OK] uv is ready in tools\uv.
) else (
    echo [INFO] Downloading uv %UV_VER%...
    set "UV_ZIP=%TOOLS_DIR%\uv-windows.zip"
    curl.exe -fLo "!UV_ZIP!" "%UV_URL%"
    if errorlevel 1 goto :error_uv
    if not exist "%UV_DIR%" mkdir "%UV_DIR%"
    powershell -NoProfile -Command "Expand-Archive -Path '!UV_ZIP!' -DestinationPath '%UV_DIR%' -Force"
    del /f /q "!UV_ZIP!"
    if not exist "%UV_EXE%" goto :error_uv
    echo [OK] uv installed in tools\uv.
)
echo.

:: 2. openFPGALoader (local oss-cad-suite or system PATH)
echo [2/3] Checking openFPGALoader...
if exist "%OFL_EXE%" (
    echo [OK] openFPGALoader found in tools\oss-cad-suite.
    goto :run_demo
)
where.exe openFPGALoader.exe >nul 2>&1
if not errorlevel 1 (
    echo [OK] openFPGALoader found in PATH.
    goto :run_demo
)

echo [INFO] openFPGALoader not found. Installing oss-cad-suite (%OSS_REL%) into tools\oss-cad-suite...
echo This one-time download may take a few minutes depending on your network speed.
set "OSS_TGZ=%TOOLS_DIR%\oss-cad-suite-windows-x64-%OSS_TAG%.tgz"
curl.exe -fLo "%OSS_TGZ%" "%OSS_URL%"
if errorlevel 1 goto :error_oss_dl

if exist "%OSS_DIR%" rmdir /s /q "%OSS_DIR%"
echo Unpacking oss-cad-suite...
tar.exe -xzf "%OSS_TGZ%" -C "%TOOLS_DIR%"
if errorlevel 1 goto :error_oss_unpack
> "%OSS_MARKER%" echo %OSS_TAG%
del /f /q "%OSS_TGZ%"
echo [OK] oss-cad-suite installed.

:run_demo
echo.
echo [3/3] Flashing Tang Primer 20K and launching DDR3 demo...
echo.
"%UV_EXE%" run --python 3.11 --with pyserial "%SCRIPT_DIR%demo\demo_ddr3.py" --flash %*
set "EXIT_CODE=%ERRORLEVEL%"
echo.
if not "%EXIT_CODE%"=="0" (
    echo [ERROR] Demo exited with code %EXIT_CODE%.
) else (
    echo [OK] Demo completed.
)
pause
exit /b %EXIT_CODE%

:error_uv
echo.
echo [ERROR] Failed to download or extract uv.
pause
exit /b 1

:error_oss_dl
echo.
echo [ERROR] Failed to download oss-cad-suite.
pause
exit /b 1

:error_oss_unpack
echo.
echo [ERROR] Failed to unpack oss-cad-suite.
pause
exit /b 1
