@echo off
rem Builds the Linux version (e.g. for a Steam Deck) on Windows:
rem dist\EOB-linux\ and dist\EOB-linux.tar.gz.
rem
rem Windows can't make Linux programs itself, so this runs build_linux.sh
rem in Linux - in Docker if it's there (best: its Debian 12 build runs on
rem any Steam Deck), otherwise in WSL. Run from this folder.
setlocal
cd /d "%~dp0"

rem (build_linux.sh with Windows line endings taken out, whatever the editor did)
set PREP=tr -d '\r' ^< build_linux.sh ^> /tmp/eob_build_linux.sh

where docker >nul 2>nul
if errorlevel 1 goto :wsl
docker info >nul 2>nul
if errorlevel 1 (
    echo Docker is installed but not running - start Docker Desktop and run this again,
    echo or close this window to stop. Trying WSL instead...
    goto :wsl
)

echo === Building in Docker (Debian 12, Python 3.12)
echo (The first time it downloads the Python image - a few hundred MB.)
docker run --rm -v "%CD%:/src" -w /src python:3.12-bookworm bash -c "%PREP% && BUILD_VENV=/tmp/venv BUILD_WORK=/tmp/work bash /tmp/eob_build_linux.sh" || goto :failed
goto :done

:wsl
where wsl >nul 2>nul
if errorlevel 1 goto :neither
echo === Building in WSL
echo (Note: a program built on a newer Linux than the Deck's may not start there -
echo  if so, build with Docker instead. The build says which glibc it used.)
wsl bash -c "%PREP% && BUILD_VENV=$HOME/.eob-build-venv-linux BUILD_WORK=$HOME/.eob-build-linux bash /tmp/eob_build_linux.sh" || goto :failed
goto :done

:neither
echo Neither Docker nor WSL was found. Either:
echo   - install Docker Desktop (https://www.docker.com/products/docker-desktop/), start it,
echo     and run this again (recommended), or
echo   - install WSL: open PowerShell as administrator, run   wsl --install -d Debian
echo     restart, then in the Debian window run
echo         sudo apt update ^&^& sudo apt install -y python3 python3-venv python3-tk
echo     and run this again.
echo Or copy this folder to the Steam Deck and run   bash build_linux.sh   there
echo (in Desktop Mode, in Konsole).
pause
exit /b 1

:done
echo.
echo Done: dist\EOB-linux.tar.gz - copy it to the Deck and extract it there.
echo See dist\EOB-linux\README_STEAM_DECK.txt for the rest.
pause
exit /b 0

:failed
echo.
echo The build failed - see the messages above.
pause
exit /b 1
