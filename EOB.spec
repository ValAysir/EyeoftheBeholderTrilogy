# -*- mode: python ; coding: utf-8 -*-
# PyInstaller recipe: one file, no console window - EOB.exe on Windows, EOB
# on Linux (e.g. a Steam Deck).
#   Build with build_windows.bat, or build_linux.bat / build_linux.sh
#   (or: python -m PyInstaller --noconfirm --clean EOB.spec)
import sys

WINDOWS = sys.platform.startswith("win")

# Every module of the game, since many are imported inside functions.
MODULES = [
    "actions", "adlib", "amiga", "assets", "audio", "camp", "chargen", "combat", "controllers", "display", "drawlist",
    "formats", "gambits", "game", "gamepad", "reflect", "music", "widescreen", "hires", "wallview", "hires_pygame", "hud", "inventory", "items",
    "iteminfo", "journal", "speech", "games.eob1.speech_data", "launcher", "launcher_options", "launcher_layout", "launcher_ui", "segacd", "segaseq", "segaseq_tables", "segavdp", "segaplayer", "segaviewer", "segacut", "segaending", "statusicons", "segatext", "movies", "transitions",
    "magic", "menus",
    "faces", "monsters", "npc", "npc_eob2", "opl", "transfer", "pak", "party", "paths", "renderer", "rules", "saveload", "scene",
    "script", "scriptdialog", "sequences", "sequences_eob2", "settings", "spells",
    "games", "games.eob1", "games.eob1.tables", "games.eob2", "games.eob2.tables", "games.eob2.levels", "games.eob2.sequence_data", "games.layout", "games.amiga_tables", "games.eob1.amiga_data", "games.eob2.amiga_data", "games.eob2.substitutes", "games.eob1.journal_data", "games.eob2.journal_data", "games.eob3", "games.eob3.tables", "games.eob3.journal_data", "eob3_faces",
    # (EOB3 step E3-1) the AESOP engine
    "aesop", "aesop.res", "aesop.opcodes", "aesop.code", "aesop.dasm", "aesop.bitmap", "aesop.palette", "aesop.vm",
    "aesop.objects", "aesop.spells3", "aesop.stub", "aesop.boot", "aesop.bench",
    "aesop.font", "aesop.screen", "aesop.events", "aesop.runtime", "aesop.host",       # (E3-2)
    "aesop.savefiles", "aesop.eye", "aesop.headless",                                  # (E3-3)
    "aesop.sound", "aesop.xmidi", "aesop.miles_adlib", "aesop.music", "aesop.transfer", "eob3_party", "aesop.gff", "aesop.acf", "aesop.cine", "eob3_pad", "aesop.wide",                  # (E3-5)
    "aesop.god", "aesop.saves3", "aesop.thrown3", "aesop.rest3", "aesop.camp3", "aesop.log3", "aesop.iteminfo3", "aesop.status3", "aesop.rules3", "aesop.todo3", "aesop.faces3", "aesop.hits3", "aesop.organise3", "hitfx", "games.eob3.map_todo", "aesop.journal3", "aesop.tracks3", "aesop.flash3", "aesop.story3", "aesop.story3_text", "aesop.hires", "export_eob3",                                         # (E3-8c)
    "aesop.party3", "aesop.acts3", "aesop.gambits3", "aesop.gambits_page",            # (E3-8d)
    "aesop.reach3",                                                                    # (step 105)
    "aesop.chat3",                                                                     # (step 106)
    "aesop.slides3",                                                                   # (step 107)
    "aesop.automap3",                                                                  # (step 109)
    "aesop.icons3",                                                                    # (step 111)
]

# (our addition) the enhanced movies: all of PyAV - its compiled modules and FFmpeg's libraries
# (imported inside a function, so PyInstaller wouldn't find it on its own); none if it isn't here.
try:
    from PyInstaller.utils.hooks import collect_all
    AV_DATAS, AV_BINARIES, AV_HIDDEN = collect_all("av")
except Exception:
    AV_DATAS, AV_BINARIES, AV_HIDDEN = [], [], []

a = Analysis(
    ["eob.py"],
    pathex=["."],
    binaries=AV_BINARIES,
    datas=[("eob_icon.png", "."), ("launcher_art", "launcher_art")] + AV_DATAS,
    hiddenimports=MODULES + ["tkinter", "tkinter.filedialog"] + AV_HIDDEN,
    hookspath=[],
    runtime_hooks=[],
    excludes=["numpy", "PIL", "matplotlib", "scipy", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="EOB",
    icon="eob.ico" if WINDOWS else None,
    console=False,          # (errors go to saves/eob.log, and a message box)
    debug=False,
    strip=False,
    upx=False,              # (UPX-packed programs upset some virus scanners)
    runtime_tmpdir=None,
)
