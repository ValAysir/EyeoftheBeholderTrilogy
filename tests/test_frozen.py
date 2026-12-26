from _env import SRC, DATA, OUT, STUBS  # (paths: see _env.py)
import sys, os, tempfile, stat
from pathlib import Path
case = sys.argv[1]
exe_dir = Path(tempfile.mkdtemp()) / "EOB"
exe_dir.mkdir()
if case == "readonly":
    os.chmod(exe_dir, stat.S_IRUSR | stat.S_IXUSR)
    os.environ["APPDATA"] = str(Path(tempfile.mkdtemp()) / "AppData")
sys.frozen = True
sys.executable = str(exe_dir / "EOB.exe")
sys._MEIPASS = SRC             # (where PyInstaller would unpack eob_icon.png)
sys.path.insert(0, (STUBS + '/fakepg'))
sys.path.insert(0, SRC)
import pygame, renderer
renderer.Renderer._draw_minimap = lambda *a, **k: None
pygame.QUIT_AFTER[0] = 25
sys.argv = ["EOB.exe", "--data-dir", DATA, "--menu"]
import eob
real_stdout = sys.__stdout__
try:
    eob.run()
except SystemExit as e:
    pass
import paths, saveload, settings
print("case", case, "| app_dir", paths.app_dir() == exe_dir, "| saves:", paths.save_dir(), file=real_stdout)
print("  saveload uses it:", saveload.SAVE_DIR == paths.save_dir() / "eob1", " settings file:", settings.FILE.parent == paths.save_dir(), file=real_stdout)
log = paths.save_dir() / "eob.log"
print("  log exists:", log.exists(), "| icon set:", ("icon",) in pygame.LOG, "| flips:", pygame.FLIPS[0], file=real_stdout)
print("  log says:", log.read_text().strip().splitlines()[-1:] if log.exists() else None, file=real_stdout)
