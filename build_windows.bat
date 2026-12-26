@echo off
rem Builds dist\EOB.exe: the game as one program that runs on its own.
rem Needs Python 3.10 or later installed (python.org). Run from this folder.
setlocal
cd /d "%~dp0"

set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY (
    where python >nul 2>nul && set PY=python
)
if not defined PY (
    echo Python wasn't found. Install it from https://www.python.org/downloads/
    echo ^(tick "Add python.exe to PATH"^), then run this again.
    pause
    exit /b 1
)

echo === Making a private Python environment for the build (.build-venv)
if not exist .build-venv\Scripts\python.exe (
    %PY% -m venv .build-venv || goto :failed
)
set VPY=.build-venv\Scripts\python.exe

echo === Installing pygame, PyInstaller and PyAV into it
%VPY% -m pip install --upgrade pip >nul
%VPY% -m pip install pygame || %VPY% -m pip install pygame-ce || goto :failed
%VPY% -m pip install pyinstaller || goto :failed
rem (the enhanced movies: PyAV, FFmpeg's decoders - without it Movies: Enhanced shows the original)
%VPY% -m pip install --only-binary=:all: av || echo (PyAV wouldn't install - the build won't play the enhanced movies)

echo === Building EOB.exe
%VPY% -m PyInstaller --noconfirm --clean EOB.spec || goto :failed

echo.
echo Done: dist\EOB.exe
echo Copy it wherever you like and run it. The first time, it asks where the
echo original game's files are (the folder with EOBDATA1.PAK) and remembers.
echo Its saves and settings go in a "saves" folder next to it.
pause
exit /b 0

:failed
echo.
echo The build failed - see the messages above.
pause
exit /b 1
