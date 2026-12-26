Eye of the Beholder clone - running it, and packaging it as EOB.exe
====================================================================

The original game's files are NOT part of this program. You need your own
copy of Eye of the Beholder (PC). The game asks where its folder is (the one
with EOBDATA1.PAK, EYE.PAK etc.) the first time, and remembers.


Making EOB.exe (Windows)
------------------------
1. Install Python 3.10 or later from https://www.python.org/downloads/
   (tick "Add python.exe to PATH" in the installer; leave "tcl/tk" ticked -
   the launcher uses it for its folder picker).
2. Double-click build_windows.bat in this folder. It makes a private Python
   environment (.build-venv), installs pygame and PyInstaller into it, and
   builds the program. It takes a minute or two.
3. The result is dist\EOB.exe - one file. Copy it wherever you like.

Running EOB.exe
---------------
- Double-click it: the launcher opens (the three games, start options, sound,
  music, movies, display).
  The first time it looks for the game's files near EOB.exe; if it can't
  find them it asks (type the folder or click Browse). Change it later by
  clicking the "Files" box in the launcher.
- Its saves, settings and a log (eob.log) go in a "saves" folder next to
  EOB.exe. If that folder can't be written to (e.g. Program Files), they go
  to %APPDATA%\EOB Clone\saves instead.
- To keep the saves you made running from the source, copy the source
  folder's "saves" folder next to EOB.exe.
- Command-line options work as with game.py, e.g.
      EOB.exe --data-dir "F:\Games\EOB" --last --fullscreen
  (EOB.exe --help won't show anything, as it has no console window.)
- If the game ever stops with an error, a message box says so, and the
  details are in saves\eob.log.
- The Amiga sound needs the Amiga sound files in the game folder (or a
  folder inside it), as before.

Running from the source instead
-------------------------------
    pip install pygame
    python eob.py          (or python game.py - the same)

Making the Linux version (e.g. for a Steam Deck)
------------------------------------------------
On Windows, double-click build_linux.bat. Windows can't make Linux programs
itself, so it runs build_linux.sh inside Linux:
  - in Docker, if Docker Desktop is installed and running (recommended:
    it builds on Debian 12, whose programs run on any up-to-date Steam
    Deck). The first time it downloads a Python image (a few hundred MB).
  - otherwise in WSL (Windows' own Linux). A program built on a newer Linux
    than the Deck's may not start there; the build says which glibc it
    used (2.36 or older is safe for the Deck).
On Linux (or on the Deck itself, in Desktop Mode, in Konsole) run
    bash build_linux.sh

The result: dist/EOB-linux/ and dist/EOB-linux.tar.gz - the program, a start
script (EOB.sh), add_to_menu.sh, the "hires" folder if there is one (set
NO_HIRES=1 to leave it out) and README_STEAM_DECK.txt, which says how to set
it up on the Deck and add it to Steam for Game Mode. Copy the .tar.gz over
and extract it on the Deck (that keeps the files marked as programs).

The launcher works with a controller too: D-pad to move, A to pick,
B to go back, START to play, BACK/VIEW to quit.

Notes
-----
- Some virus scanners are wary of new, unsigned programs made with
  PyInstaller. If yours blocks EOB.exe, allow it, or run from the source.
- The .exe is for Windows only; for Linux see above. For macOS, run
  "python -m PyInstaller EOB.spec" there (with pygame and pyinstaller
  installed).
