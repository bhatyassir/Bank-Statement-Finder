@echo off
setlocal
cd /d "%~dp0"
title Building Statement Finder.exe

REM Builds "Statement Finder.exe" (the window) and "Statement Finder Headless.exe" (silent) into this folder,
REM both with the logo in assets\icon.ico.
REM Double-click it, or run:  build.bat
REM Set BUILD_SKIP_TESTS=1 to skip the tests, BUILD_NO_PAUSE=1 to not wait for a key at the end.

REM ---- 1. find Python (ignoring the blank Windows Store shortcut) ----------------------
set "PY="
where python >nul 2>&1 && (python -c "import sys" >nul 2>&1 && set "PY=python")
if not defined PY where py >nul 2>&1 && (py -c "import sys" >nul 2>&1 && set "PY=py")
if not defined PY (
    echo Python was not found on this PC.
    echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run this file again.
    goto :fail
)
if not exist "assets\icon.ico" (
    echo assets\icon.ico is missing. It is the logo the exe is built with.
    goto :fail
)

REM ---- 2. what the build needs (first run only; needs internet) -------------------------
%PY% -c "import pymupdf, docx, PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller and the packages Statement Finder needs ...
    %PY% -m pip install --disable-pip-version-check -r requirements.txt pyinstaller
    if errorlevel 1 (
        echo The packages could not be installed. Check that this PC is online, then run this file again.
        goto :fail
    )
)

REM ---- 3. the tests: a broken build is never made ---------------------------------------
if not defined BUILD_SKIP_TESTS (
    echo Running the tests ...
    %PY% test_statement_finder.py
    if errorlevel 1 (
        echo.
        echo The tests failed, so no exe was built.
        goto :fail
    )
)

REM ---- 4. build in TEMP (outside Google Drive, which can lock files while it syncs) -----
echo.
echo Building the two exes. This takes a few minutes ...
set "WORK=%TEMP%\sf_build"
set "DIST=%TEMP%\sf_dist"
%PY% -m PyInstaller --noconfirm --clean --log-level WARN --workpath "%WORK%" --distpath "%DIST%" "Statement Finder.spec"
if errorlevel 1 (
    echo.
    echo The build failed. The messages above say why.
    goto :fail
)

REM ---- 5. put it in this folder ---------------------------------------------------------
for %%E in ("Statement Finder.exe" "Statement Finder Headless.exe") do (
    copy /y "%DIST%\%%~E" "%%~E" >nul
    if errorlevel 1 (
        echo.
        echo Could not replace "%%~E". Close it if it is running, then run this file again.
        echo The new exe is here meanwhile:  %DIST%\%%~E
        goto :fail
    )
)
REM Explorer remembers the old icon for this path; tell it to refresh its icon cache
if exist "%SystemRoot%\System32\ie4uinit.exe" "%SystemRoot%\System32\ie4uinit.exe" -show >nul 2>&1
rmdir /s /q "%WORK%" >nul 2>&1
rmdir /s /q "%DIST%" >nul 2>&1
echo.
echo Done:  %~dp0Statement Finder.exe
echo        %~dp0Statement Finder Headless.exe
if not defined BUILD_NO_PAUSE pause
exit /b 0

:fail
echo.
if not defined BUILD_NO_PAUSE pause
exit /b 1
