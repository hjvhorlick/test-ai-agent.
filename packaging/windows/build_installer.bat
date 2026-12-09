@echo off
setlocal EnableExtensions
rem Build one self-contained per-user AI Agent installer. The end user does not
rem install Python, pip packages, MediaPipe, OpenCV, or Playwright separately.

set "ROOT=%~dp0..\.."
for %%I in ("%ROOT%") do set "ROOT=%%~fI"
set "BUILD=%ROOT%\build\windows"
set "STAGE=%BUILD%\stage"
set "RUNTIME=%STAGE%\runtime"
set "PY_HOME=%JARVIS_PYTHON_HOME%"

if not defined PY_HOME (
    for /f "delims=" %%I in ('py -3.11 -c "import sys; print(sys.prefix)" 2^>nul') do set "PY_HOME=%%I"
)
if not defined PY_HOME (
    echo ERROR: Install Python 3.11 x64 on the build machine, or set JARVIS_PYTHON_HOME.
    exit /b 1
)
if not exist "%PY_HOME%\python.exe" (
    echo ERROR: JARVIS_PYTHON_HOME must point to a full CPython 3.11 installation.
    exit /b 1
)
if not exist "%PY_HOME%\pythonw.exe" (
    echo ERROR: pythonw.exe is missing from %PY_HOME%.
    exit /b 1
)

"%PY_HOME%\python.exe" -c "import sys,struct; assert sys.version_info[:2] == (3,11) and struct.calcsize('P') == 8" >nul 2>nul
if errorlevel 1 (
    echo ERROR: JARVIS_PYTHON_HOME must be 64-bit Python 3.11.
    exit /b 1
)

where ISCC.exe >nul 2>nul
if errorlevel 1 (
    if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" (
        set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
    ) else if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" (
        set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
    ) else (
        echo ERROR: Install Inno Setup 6 on the build machine. It is used only to create the single installer EXE.
        exit /b 1
    )
) else (
    set "ISCC=ISCC.exe"
)

if exist "%STAGE%" rmdir /s /q "%STAGE%"
mkdir "%RUNTIME%\Lib\site-packages"
if errorlevel 1 exit /b 1

rem Copy a private, relocatable CPython runtime, excluding the build machine's
rem site-packages; all dependencies are then installed into the staged runtime.
copy /y "%PY_HOME%\python.exe" "%RUNTIME%\python.exe" >nul
if errorlevel 1 exit /b 1
copy /y "%PY_HOME%\pythonw.exe" "%RUNTIME%\pythonw.exe" >nul
if errorlevel 1 exit /b 1
for %%F in ("%PY_HOME%\*.dll" "%PY_HOME%\*.zip" "%PY_HOME%\LICENSE.txt") do if exist "%%~fF" copy /y "%%~fF" "%RUNTIME%\" >nul
robocopy "%PY_HOME%\DLLs" "%RUNTIME%\DLLs" /E /XD __pycache__ /XF *.pyc >nul
if errorlevel 8 exit /b 1
robocopy "%PY_HOME%\Lib" "%RUNTIME%\Lib" /E /XD "%PY_HOME%\Lib\site-packages" __pycache__ /XF *.pyc >nul
if errorlevel 8 exit /b 1
(
    echo python311.zip
    echo .
    echo Lib
    echo DLLs
    echo Lib\site-packages
    echo import site
) > "%RUNTIME%\python311._pth"

rem Include pip in the private runtime so optional in-app feature installs keep
rem working without relying on a system Python or external installation.
"%PY_HOME%\python.exe" -m pip install --disable-pip-version-check --target "%RUNTIME%\Lib\site-packages" pip setuptools wheel
if errorlevel 1 goto :failed

rem Install the complete default Jarvis + Eidak dependency set into the private
rem runtime. MediaPipe and the matching contrib OpenCV wheel are in requirements.
"%PY_HOME%\python.exe" -m pip install --disable-pip-version-check --target "%RUNTIME%\Lib\site-packages" -r "%ROOT%\requirements.txt"
if errorlevel 1 goto :failed

rem Include Playwright's browser engines in the same installation so the end
rem user does not have to download browser parts after setup.
set "PLAYWRIGHT_BROWSERS_PATH=%RUNTIME%\ms-playwright"
"%RUNTIME%\python.exe" -m playwright install chromium firefox
if errorlevel 1 goto :failed

rem Copy runtime source and assets. Config secrets and personal data are never
rem staged. The user's installation is per-user and therefore writable.
for %%D in (actions agents core dashboard gui locales memory models plugins providers tools) do (
    call :copy_dir "%%D"
    if errorlevel 1 goto :failed
)
mkdir "%STAGE%\config" 2>nul
for %%F in ("__init__.py" "jarvis.ico") do copy /y "%ROOT%\config\%%~F" "%STAGE%\config\%%~F" >nul
if errorlevel 1 goto :failed
for %%F in ("main.py" "ui.py" "LICENSE" "readme.md") do copy /y "%ROOT%\%%~F" "%STAGE%\%%~F" >nul
if errorlevel 1 goto :failed
copy /y "%ROOT%\packaging\windows\launch_jarvis.py" "%STAGE%\launch_jarvis.py" >nul
if errorlevel 1 goto :failed

rem Sanity-check the actual staged Python and critical native packages before
rem asking Inno Setup to emit the one downloadable installer.
"%RUNTIME%\python.exe" -c "import cv2, mediapipe, numpy, PyQt6, google.genai, playwright; print('staged runtime OK')"
if errorlevel 1 goto :failed

mkdir "%ROOT%\dist" 2>nul
"%ISCC%" "%ROOT%\packaging\windows\JarvisSetup.iss"
if errorlevel 1 goto :failed

echo.
echo SUCCESS: %ROOT%\dist\AIAgentSetup.exe
exit /b 0

:copy_dir
if not exist "%ROOT%\%~1" exit /b 0
robocopy "%ROOT%\%~1" "%STAGE%\%~1" /E /XD __pycache__ .pytest_cache .mypy_cache .ruff_cache /XF *.pyc *.pyo *.log *.db long_term.json token*.json client_secret*.json *credentials*.json
if errorlevel 8 exit /b 1
exit /b 0

:failed
echo.
echo ERROR: Installer build failed. No user-facing installer was produced.
exit /b 1
