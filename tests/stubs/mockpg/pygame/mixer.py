import time
LOG = []
_init = None
def pre_init(*a): pass
def init(freq=44100, size=-16, ch=2, buf=1024):
    global _init
    _init = (freq, size, ch)
def get_init(): return _init
def set_num_channels(n): pass
def set_reserved(n): pass
class Sound:
    def __init__(self, buffer=None, file=None):
        if file is not None or isinstance(buffer, str):    # (a sound file: 2 seconds long here)
            self.path, self.buf, self.secs = str(file or buffer), b"", 2.0
            return
        self.buf = buffer
        self.secs = len(buffer) / (2 * _init[2]) / _init[0]
    def get_length(self): return self.secs
class Channel:
    def __init__(self, i): self.i = i; self.cur = None; self.end = 0; self.q = None; self.vol = 1
    def _tick(self):
        now = time.monotonic()
        if self.cur and now >= self.end:
            if self.q: self.cur, self.q = self.q, None; self.end = self.end + self.cur.secs
            else: self.cur = None
    def play(self, s): LOG.append(('play', self.i, round(s.secs, 2), self.vol if isinstance(self.vol, tuple) else round(self.vol, 3))); self.cur = s; self.end = time.monotonic() + s.secs; self.q = None
    def queue(self, s): LOG.append(('queue', self.i, round(s.secs, 2))); self.q = s
    def get_queue(self): self._tick(); return self.q
    def get_busy(self): self._tick(); return self.cur is not None
    def set_volume(self, v, r=None): self.vol = v if r is None else (round(v, 3), round(r, 3))
    def stop(self): self.cur = None; self.q = None
    def pause(self): LOG.append(('pause', self.i))
    def unpause(self): LOG.append(('unpause', self.i))
    def fadeout(self, ms): self.cur = None; self.q = None


class _Music:
    """pygame.mixer.music: the streamed music (logs what's done to it)."""
    def __init__(self): self.path = None; self.busy = False; self.paused = False
    def load(self, p): self.path = str(p)
    def play(self, loops=0, start=0.0, fade_ms=0): self.busy, self.paused = True, False; LOG.append(('music.play', self.path))
    def pause(self): self.paused = True; LOG.append(('music.pause',))
    def unpause(self): self.paused = False; LOG.append(('music.unpause',))
    def stop(self): self.busy = False
    def get_busy(self): return self.busy and not self.paused
    def set_volume(self, v): pass


music = _Music()
