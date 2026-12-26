#!/usr/bin/env bash
# Builds the game for Linux (e.g. a Steam Deck): dist/EOB-linux/ and
# dist/EOB-linux.tar.gz. Run it on Linux, or from Windows with
# build_linux.bat (which runs this in Docker or WSL).
#
#   bash build_linux.sh
#
# Environment (optional):
#   BUILD_VENV   where to make the private Python environment
#                (default: .build-venv-linux in this folder)
#   NO_HIRES=1   leave the "hires" folder (pictures, fonts, music) out of the package
set -euo pipefail
cd "$(dirname "$0")"
HERE="$(pwd)"
VENV="${BUILD_VENV:-$HERE/.build-venv-linux}"
OUT="$HERE/dist/EOB-linux"
WORK="${BUILD_WORK:-$HERE/build/linux}"

say() { printf '\n=== %s\n' "$*"; }
fail() { printf '\nThe build failed: %s\n' "$*" >&2; exit 1; }

# --- Python 3.10 or later, with venv and tkinter -------------------------------------------
PY=""
for p in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        PY="$p"; break
    fi
done
[ -n "$PY" ] || fail "Python 3.10 or later wasn't found (on Debian/Ubuntu: sudo apt install python3 python3-venv python3-tk)."
"$PY" -c 'import venv, ensurepip' 2>/dev/null || fail "Python's venv is missing (on Debian/Ubuntu: sudo apt install python3-venv)."
if ! "$PY" -c 'import tkinter' 2>/dev/null; then
    echo "(Note: no tkinter here - the launcher's Browse button won't open a folder picker;"
    echo " you can still type the folder. On Debian/Ubuntu: sudo apt install python3-tk)"
fi

GLIBC="$(ldd --version 2>/dev/null | head -n1 | grep -oE '[0-9]+\.[0-9]+$' || true)"
echo "Building with $("$PY" --version) on glibc ${GLIBC:-?}"
echo "(The program runs on Linux systems with this glibc or newer. A Steam Deck is fine"
echo " with 2.36 or older - build_linux.bat's Docker build uses Debian 12, glibc 2.36.)"

# --- A private environment with pygame and PyInstaller -------------------------------------
say "Making a private Python environment for the build ($VENV)"
[ -x "$VENV/bin/python" ] || "$PY" -m venv "$VENV" || fail "couldn't make $VENV"
VPY="$VENV/bin/python"
say "Installing pygame, PyInstaller and PyAV into it"
"$VPY" -m pip install --quiet --upgrade pip
# (a ready-made pygame if there's one for this Python; otherwise pygame-ce, which
#  has them for newer Pythons - building pygame itself needs a C compiler)
if ! "$VPY" -m pip install --quiet --only-binary=:all: pygame 2>/dev/null; then
    echo "(no ready-made pygame for $("$VPY" --version) - using pygame-ce, its community edition)"
    "$VPY" -m pip install --quiet --only-binary=:all: pygame-ce || fail "pygame wouldn't install"
fi
"$VPY" -m pip install --quiet pyinstaller || fail "PyInstaller wouldn't install"
# (the enhanced movies: PyAV, FFmpeg's decoders - without it Movies: Enhanced shows the original)
"$VPY" -m pip install --quiet --only-binary=:all: av \
    || echo "(PyAV wouldn't install - the build won't play the enhanced movies)"

# --- The program ---------------------------------------------------------------------------
say "Building EOB"
"$VPY" -m PyInstaller --noconfirm --clean --distpath "$WORK/dist" --workpath "$WORK/work" EOB.spec \
    || fail "PyInstaller stopped (see above)"

say "Putting the package together in dist/EOB-linux"
rm -rf "$OUT"
mkdir -p "$OUT"
cp "$WORK/dist/EOB" "$OUT/EOB"
chmod +x "$OUT/EOB"
cp eob_icon.png "$OUT/"
cp README_BUILD.txt LICENSE "$OUT/" 2>/dev/null || true
if [ -d hires ] && [ "${NO_HIRES:-0}" != "1" ]; then
    echo "(with the hires folder: $(du -sh hires | cut -f1))"
    cp -r hires "$OUT/hires"
fi

# A start script (runs the program from its own folder - the Steam Deck's
# "Add a Non-Steam Game" can point at this or at EOB itself).
cat > "$OUT/EOB.sh" <<'SH'
#!/usr/bin/env bash
# Starts the game from this folder (its saves go in "saves" here).
cd "$(dirname "$(readlink -f "$0")")"
exec ./EOB "$@"
SH
chmod +x "$OUT/EOB.sh"

# Adds the game to the desktop's application menu (Steam Deck: Desktop Mode).
cat > "$OUT/add_to_menu.sh" <<'SH'
#!/usr/bin/env bash
# Adds "Eye of the Beholder" to this computer's application menu.
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/eob-clone.desktop" <<DESK
[Desktop Entry]
Type=Application
Name=Eye of the Beholder
Comment=Eye of the Beholder (clone)
Exec="$HERE/EOB.sh"
Path=$HERE
Icon=$HERE/eob_icon.png
Terminal=false
Categories=Game;RolePlaying;
DESK
echo "Added. (It's under Games in the application menu.)"
SH
chmod +x "$OUT/add_to_menu.sh"

cat > "$OUT/README_STEAM_DECK.txt" <<'TXT'
Eye of the Beholder clone - on a Steam Deck (or any Linux PC)
=============================================================

The original game's files are NOT included - you need your own copy of
Eye of the Beholder (PC): the folder with EOBDATA1.PAK, EYE.PAK etc.

Setting it up (in Desktop Mode)
-------------------------------
1. Copy EOB-linux.tar.gz to the Deck (USB stick, network share, ...) and
   extract it (right-click > Extract > Extract archive here) somewhere in
   your home folder, e.g. /home/deck/Games/EOB-linux.
   (Extract it on the Deck: copying the files one by one from Windows can
   lose the "this is a program" mark - then right-click EOB > Properties >
   Permissions > "Is executable".)
2. Copy your original game's folder INTO the EOB-linux folder (e.g.
   EOB-linux/EYE). The game finds it there by itself. (Or put it anywhere
   and type its path the first time - the launcher remembers.)
3. Double-click EOB.sh (or EOB) once to check it starts. In the launcher,
   set Display to full screen.
4. Optional: run add_to_menu.sh to add it to the application menu.

Playing in Game Mode
--------------------
1. In Desktop Mode, open Steam > Games > "Add a Non-Steam Game to My
   Library..." > Browse... > pick EOB.sh in the EOB-linux folder (set the
   file type filter to "All files" if it isn't listed) > Add Selected
   Programs.
2. Back in Game Mode it's in your library under "Non-Steam". The
   controls: Steam's "Gamepad" layout - the game reads the Deck's buttons
   as a controller (the launcher too: D-pad to move, A to pick, START to
   play, VIEW to quit). The touch screen works as a mouse.
3. Launch options (Properties > Launch options) work as on Windows, e.g.
       --last --fullscreen
   to skip the launcher and carry on from the last save.

Where things go
---------------
- Saves, settings and the log (eob.log): the "saves" folder next to EOB.
- Enhanced graphics and music: the "hires" folder next to EOB (included
  if it was there when the package was built).

If something goes wrong, saves/eob.log says what.
TXT

say "Making dist/EOB-linux.tar.gz"
tar -C "$HERE/dist" -czf "$HERE/dist/EOB-linux.tar.gz" EOB-linux
echo
echo "Done: dist/EOB-linux/ (and dist/EOB-linux.tar.gz to copy to the Deck)."
echo "See dist/EOB-linux/README_STEAM_DECK.txt for setting it up."
