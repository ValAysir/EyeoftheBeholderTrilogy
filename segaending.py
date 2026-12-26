"""(our addition) The Sega CD ending's extras: the credits that roll after the ending scene (55/56), then the search
statistics (ScummVM's EoBEngine::seq_segaFinalCredits / seq_segaShowStats), in the disc's own font (FONTK12).

Not ported: the credits' decorative tile frame, the closing picture, the Beholder-bonus password, and the statistics
the game doesn't keep (arrows, special searches) - the rest is the disc's text and layout.
"""
from __future__ import annotations

import time

import segatext

SIZE = (640, 448)
W, H = 320, 224
LINE = 16                                  # one credits line (the disc scrolls 2 tiles per 32 frames: ~31 px/s)
SPEED = 31.0
SKIP_LOCKOUT = 0.5

CREDITS = (
    ';Eye of the Beholder',
    '',
    'for SEGA-CD',
    '/1',
    'STAFF',
    '/8',
    'PRODUCER',
    '',
    'Yasutaka Ukai',
    '/8',
    'CHIEF PROGRAMMER',
    '',
    'Makoto Ichinoseki',
    '/9',
    'TECHNICAL SUPPORT',
    '',
    'Hiroyuki Fujiwara',
    'Satoru Miki',
    '/8',
    'GRAPHICS',
    '',
    'Atsuhiro Gunji',
    'Hiroshi Akagi',
    'Ken Takagi',
    'Yasuaki Mizutani',
    'Saeko Satou',
    'Kiyoto Yoshimura',
    '/8',
    'GAME DESIGN',
    '',
    'Atsuhiro Gunji',
    'Masaaki Furuya',
    '/8',
    'MUSIC',
    '',
    'Yuzo Koshiro',
    'Motohiro Kawashima',
    '/9',
    'SOUND EFFECTS',
    '',
    'YmoH.S',
    '/9',
    'VISUAL',
    '',
    '',
    '',
    'PROGRAM',
    '',
    'Makoto Ichinoseki',
    'Kiyoto Yoshimura',
    'Yoko Ogasawara',
    '/9',
    'GRAPHICS',
    '',
    'Atsuhiro Gunji',
    'Ken Takagi',
    '/7',
    'SOUND EDIT',
    '',
    'Hidefumi Ohara',
    'Keiichi Yoshida',
    'Kiyoto Yoshimura',
    '/9',
    'VOICES',
    '',
    'Martha Carlucci',
    'Teacey Steinmetz',
    'Margot Blattmann',
    'Charlens Landrum',
    'Tim Brown',
    'Harold Johnson',
    'James Ward',
    'Nicholas Beliacff',
    '/9',
    'TRASLATION SUPERVISE',
    '',
    'GROUP SNE',
    'Hitoshi Yasuda',
    'Miyuki Kiyomatsu',
    'Megumi Tsuge',
    '/8',
    'PROMOTION',
    '',
    'Yoshiaki Matsumoto',
    'Masayoshi Kanagawa',
    '/8',
    'Testing',
    '',
    'Jeff Gregg',
    '/8',
    'THANKS TO',
    '',
    'Darren',
    'Ross',
    'Eric',
    'Erik',
    'Rich',
    'Charlene',
    'Robert',
    'Albert',
    'Michael',
    'Mr. Fukuda',
    'Elaine',
    'Cynthia',
    'Po',
    'Kuniaki Ikariya(SEGA)',
    'Yuji Ikeuchi(SEGA)',
    '/9',
    '',
    'SPECIAL THANKS TO',
    '',
    'James Ward(TSR)',
    'Nicholas Beliaeff',
    'Kaz Saito(FCI-NY)',
    'Doreen Do(FCI-NY)',
    'Eiko Nagata(FCI-NY)',
    'James MacLean(FCI-NY)',
    '/9',
    '/4',
    '/E',
)


def put(font, pix: bytearray, x: int, y: int, s: str, color: int = 1) -> int:
    """Draws `s` from (x, y) in the font (full width Latin, proportional); returns its width."""
    b = s.encode("ascii", "replace")
    x0 = x
    i = 0
    while i < len(b):
        c, i = font.fetch(b, i)
        font.draw(pix, W, c, x, y, color)
        x += font.glyph(c)[0]
    return x - x0


def width(font, s: str) -> int:
    b = s.encode("ascii", "replace")
    return font.width(b)


def lines():
    """The credits as (text) lines, blank for gaps: '/N' skips N lines, '/E' ends, ';' and '<' are style marks."""
    out = []
    skip = 0
    for s in CREDITS:
        if s.startswith("/"):
            if s[1:2] == "E":
                break
            out.extend([""] * int(s[1:2] or 0))
            continue
        out.append(s.lstrip(";<"))
    return out


def stats(game):
    """The statistics screen's (label, value) rows from what the game kept."""
    ms = int(getattr(game, "play_ms", 0))
    secs = ms // 1000
    maps = sum(1 for v in getattr(game, "visited", {}).values() if any(v))
    return [("Search time", f"{secs // 3600}:{(secs % 3600) // 60:02d}:{secs % 60:02d}"),
            ("Enemies", str(getattr(game, "total_kills", 0))),
            ("Steps", str(getattr(game, "total_steps", 0))),
            ("Maps", f"{maps}({maps * 100 // 12}%)")]


def _surface(pygame, pix: bytearray):
    img = pygame.image.frombuffer(bytes(pix), (W, H), "P")
    img.set_palette([(0, 0, 0), (255, 255, 255)] + [(0, 0, 0)] * 254)
    return img


def credits_frame(font, rows, t: float) -> bytearray:
    """The credits' picture `t` seconds in: the lines scroll up from the bottom edge."""
    pix = bytearray(W * H)
    top = int(H - t * SPEED)
    for n, s in enumerate(rows):
        y = top + n * LINE
        if s and -LINE < y < H:
            put(font, pix, 160 - width(font, s) // 2, y, s)
    return pix


def stats_frame(font, game) -> bytearray:
    pix = bytearray(W * H)
    title = "Search results"
    put(font, pix, 199 - width(font, title), 32, title)
    y = 52
    for label, value in stats(game):
        put(font, pix, 48, y, label)
        put(font, pix, 148, y, value)
        y += 16
    return pix


def play(clock, source, game=None, muted=False, now=time.perf_counter, events=None, show=True, screen=None,
         lockout=SKIP_LOCKOUT):
    """The credits, then the statistics. True when done or skipped, False when the window was closed, None when the
    disc can't be read."""
    import pygame
    import segaplayer
    try:
        data = segaplayer.load(source)
    except Exception as e:
        print(f"[segaending] can't read the disc: {e}")
        return None
    if data is None:
        return None
    disc, visual, words, font = data
    font.full_width = True
    font.rows = H
    events = events or pygame.event.get
    disp = saved = None
    try:
        if show and screen is None:
            disp = getattr(pygame.display.set_mode, "__self__", None)
            saved = getattr(disp, "canvas", None)
            screen = pygame.display.set_mode(SIZE)
        mixer = pygame.mixer.get_init() is not None
        music = segaplayer.Music(pygame, disc, muted or not mixer)
        music.play_track(2)
        rows = lines()
        total = (len(rows) * LINE + H) / SPEED
        for stage in range(2):
            start = now()
            while True:
                t = now() - start
                for ev in events():
                    if ev.type == pygame.QUIT:
                        return False
                    if segaplayer._skip_event(ev, pygame) and t >= lockout:
                        t = 1e9
                if stage == 0 and t >= total:
                    break
                if stage == 1 and t >= 1e9:
                    break
                pix = credits_frame(font, rows, t) if stage == 0 else stats_frame(font, game)
                if screen is not None:
                    pygame.transform.scale(_surface(pygame, pix).convert(screen), SIZE, screen)
                    pygame.display.flip()
                if stage == 0 and t >= 1e9:
                    break
                if not show:
                    t0 = 0
                    start -= 5.0                  # (a test run: time passes quickly)
                    if stage == 1:
                        return True
                elif hasattr(clock, "tick"):
                    clock.tick(60)
                else:
                    time.sleep(1 / 60)
        return True
    except Exception as e:
        print(f"[segaending] stopped: {e}")
        return None
    finally:
        try:
            pygame.mixer.music.fadeout(300)
        except Exception:
            pass
        if disp is not None and saved is not None:
            disp.canvas = saved
            disp._place()
