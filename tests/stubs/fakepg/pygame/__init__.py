import types
FULLSCREEN, RESIZABLE = 1, 2
MOUSEBUTTONDOWN, MOUSEBUTTONUP, MOUSEMOTION, KEYDOWN, VIDEORESIZE, QUIT = 5, 6, 4, 2, 16, 12
K_F11, K_RETURN, K_KP_ENTER, KMOD_ALT = 300, 13, 271, 768
class Surface:
    def __init__(self, size, *a): self.size = tuple(size); self.blits = []; self._clip = None
    def get_size(self): return self.size
    def fill(self, c, rect=None, special_flags=0):
        if rect is None and not special_flags: self.blits = []
    def blit(self, s, pos, area=None, special_flags=0): self.blits.append((s.size, pos))
    # (enough for the enhanced graphics' hires_pygame backend)
    def set_clip(self, r): self._clip = r
    def get_clip(self): return self._clip
    def get_rect(self): return Rect(0, 0, *self.size)
    def subsurface(self, r): return Surface((r.w, r.h))
class Event:
    def __init__(self, type, d=None, **kw):
        self.type = type; self.dict = dict(d or {}, **kw)
        for k, v in self.dict.items(): setattr(self, k, v)
LOG = []
_win = None
QUEUE = []
_mouse = (0, 0)
def _set_mode(size=(0, 0), flags=0):
    global _win
    if size == (0, 0): size = (2560, 1440)
    _win = Surface(size); LOG.append(("set_mode", size, flags)); return _win
display = types.SimpleNamespace(
    set_mode=_set_mode, flip=lambda: LOG.append(("flip",)), update=lambda *a: None,
    get_surface=lambda: _win, set_caption=lambda c: None, get_desktop_sizes=lambda: [(2560, 1440)],
    Info=lambda: types.SimpleNamespace(current_w=2560, current_h=1440))
def _get(*a, **k):
    out = list(QUEUE); QUEUE.clear(); return out
event = types.SimpleNamespace(get=_get, poll=lambda: Event(0), wait=lambda *a: Event(0), Event=Event)
mouse = types.SimpleNamespace(get_pos=lambda: _mouse)
transform = types.SimpleNamespace(scale=lambda s, size: Surface(size), smoothscale=lambda s, size: Surface(size),
                                  scale2x=lambda s: Surface((s.size[0] * 2, s.size[1] * 2)),
                                  flip=lambda s, x, y: Surface(s.size))

# --- enough of the rest of pygame to run game.main() headless ---
import itertools as _it
_ids = _it.count(1000)
_consts = {}
def __getattr__(name):
    if name.isupper() or name.startswith("K_") or name.startswith("KMOD"):
        return _consts.setdefault(name, next(_ids))
    raise AttributeError(name)
def init(): pass
def quit(): LOG.append(("quit",))
from . import mixer
class _Clock:
    def tick(self, *a): return 33
time = types.SimpleNamespace(Clock=_Clock, get_ticks=lambda: 0)
class _Font:
    def __init__(self, *a): pass
    def render(self, text, *a): return Surface((len(text) * 8, 16))
    def size(self, t): return (len(t) * 8, 16)
    def get_height(self): return 16
font = types.SimpleNamespace(Font=_Font, SysFont=lambda *a, **k: _Font(), init=lambda: None, get_init=lambda: True)
def _frombytes(data, size, fmt): return Surface(size)
image = types.SimpleNamespace(frombytes=_frombytes, fromstring=_frombytes,
                              frombuffer=_frombytes, tobytes=lambda s, fmt: bytes(3 * s.size[0] * s.size[1]))
Surface.set_palette = lambda self, p: None
Surface.set_colorkey = lambda self, *a: None
Surface.set_alpha = lambda self, *a: None
Surface.convert = lambda self, *a: self
Surface.convert_alpha = lambda self, *a: self
Surface.get_width = lambda self: self.size[0]
Surface.get_height = lambda self: self.size[1]
Surface.copy = lambda self: Surface(self.size)
draw = types.SimpleNamespace(rect=lambda *a, **k: None, polygon=lambda *a, **k: None, line=lambda *a, **k: None,
                             circle=lambda *a, **k: None, lines=lambda *a, **k: None)
mouse.set_visible = lambda v: None
class Rect:
    def __init__(self, x, y=None, w=None, h=None):
        if y is None: x, y, w, h = x
        self.x, self.y, self.w, self.h = x, y, w, h
    def clip(self, o):
        x1, y1 = max(self.x, o.x), max(self.y, o.y)
        x2, y2 = min(self.x + self.w, o.x + o.w), min(self.y + self.h, o.y + o.h)
        return Rect(x1, y1, max(0, x2 - x1), max(0, y2 - y1))
    def collidepoint(self, p): return self.x <= p[0] < self.x + self.w and self.y <= p[1] < self.y + self.h
class Vector2:
    def __init__(self, *a): self.v = a
    def __add__(self, o): return self
    __sub__ = __mul__ = __rmul__ = __radd__ = __add__
display.list_modes = lambda *a: [(2560, 1440), (1920, 1080)]
FLIPS = [0]
QUIT_AFTER = [40]
def _flip():
    FLIPS[0] += 1
    LOG.append(("flip",))
    if FLIPS[0] == QUIT_AFTER[0]:
        QUEUE.append(Event(QUIT))
display.flip = _flip
Rect.topleft = property(lambda r: (r.x, r.y)); Rect.topright = property(lambda r: (r.x + r.w, r.y))
Rect.bottomleft = property(lambda r: (r.x, r.y + r.h)); Rect.bottomright = property(lambda r: (r.x + r.w, r.y + r.h))
DRAWN = []
draw.rect = lambda surf, colour, rect, *a, **k: DRAWN.append(rect)
image.load = lambda path: Surface((64, 64))
display.set_icon = lambda s: LOG.append(("icon",))
