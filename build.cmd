
@echo off
setlocal
cd /d "%~dp0"

echo ==================================================
echo Pokemon Lightning Yellow - Build System
echo ==================================================
echo.

if not exist "rom.nds" (
    echo ERROR: Original HeartGold rom.nds not found.
    exit /b 1
)

docker info >nul 2>&1
if errorlevel 1 (
    echo ERROR: Docker Desktop is not running.
    exit /b 1
)

docker image inspect hg-engine >nul 2>&1
if errorlevel 1 (
    echo Building HG-Engine Docker image...
    docker build --tag hg-engine .
    if errorlevel 1 goto failed
)

echo [1/3] Preparing HG-Engine dependencies...
echo.

docker run --rm --mount "type=bind,source=%CD%,destination=/hg-engine" hg-engine make venv tools/msgenc

if errorlevel 1 goto failed

echo.
echo [2/3] Applying Lightning Yellow patches...
echo.

docker run --rm --mount "type=bind,source=%CD%,destination=/hg-engine" hg-engine .venv/bin/python lightning_yellow/tools/apply_dialogue.py

if errorlevel 1 goto failed

echo.
echo [3/3] Compiling Pokemon Lightning Yellow...
echo.

call docker-makerom.cmd

if errorlevel 1 goto failed

if not exist "test.nds" goto failed

echo.
echo ==================================================
echo Build completed successfully!
echo Output: test.nds
echo ==================================================

exit /b 0

:failed
echo.
echo ==================================================
echo ERROR: Lightning Yellow build failed.
echo Review the error messages above.
echo ==================================================

exit /b 1
