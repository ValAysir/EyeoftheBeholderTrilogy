"""(our addition) The Sega CD cutscenes: the disc's VISUAL scripts, run by our own player.

A port of ScummVM's SegaSequencePlayer (engines/kyra/sequence/seqplayer_eob_segacd.cpp, GPLv3 like this project).
This file is the part that needs no display: reading a scene out of VISUAL, decoding its timed commands, and
the interpreter that runs them against a `backend` (segavdp.py draws; tests record). The disc is US only.

A scene is 4 resources in a container (big-endian offsets): 0 palettes, 1 tile-set directory, 2 tile data,
3 the frames. A frame is {u16 size, u16 time (1/60 s), u16 opcode, arguments}; frames of one time run together;
size 0 ends the scene. Scene 53 (the intro) is followed by 54.
"""
from __future__ import annotations

import random
import struct

import segaseq_tables as T

SCENES = 56
INTRO = 53

OPCODES = (
    "init_draw_object", "draw_tile_set", "load_tile_data_single", "draw_tile_set_custom",
    "draw_tile_set_custom_top_to_bottom", "fill_rect", "void", "init_sprite", "remove_sprite",
    "display_text_jp", "fade_to_neutral", "fade_to_black", "fade_to_neutral2", "fade_to_white",
    "set_palette", "v_scroll", "h_scroll", "palette_ops", "init_sprite_custom_coords",
    "fill_rect_with_pattern", "load_tile_data_series", "draw_tile_set_series", "init_sprite_series",
    "init_sprite_custom", "draw_tile_set_custom_coords", "wait_for_palette_fade", "clear_sprites",
    "move_sprites2", "move_sprites", "move_morph_sprite", "unpause_cd", "toggle_waterdeep_animations",
    "assign_speech_anim_graphics", "toggle_speech_animation", "orb_zoom_effect", "stop_cd", "play_cd",
    "display_text_en", "load_custom_palettes", "play_sound_effect",
)
TEXT_OPS = {OPCODES.index("display_text_jp"), OPCODES.index("display_text_en")}


class SceneError(Exception):
    pass


def scene_range(n: int) -> tuple[int, int]:
    """(offset, size) of scene `n` (1-56) in VISUAL."""
    if not 1 <= n <= SCENES:
        raise SceneError(f"no scene {n}")
    off = (n - 1) * 0x3C000
    if n >= 54:
        off -= 0x8000
    if n >= 55:
        off -= 0x18000
    return off, (0x34000 if n == INTRO else 0x24000 if n == 54 else 0x3C000)


def chain(n: int) -> list[int]:
    """The scenes played for `n`: the intro (53) runs on into 54."""
    return [n, 54] if n == INTRO else [n]


def _container(data: bytes, offset: int, size: int) -> list[bytes]:
    """ScummVM's SegaCDResource::loadContainer: the resources of the table at `offset`."""
    end = offset + size
    if end > len(data):
        raise SceneError("the scene runs past the end of VISUAL")
    first = struct.unpack_from(">I", data, offset)[0]
    count = first >> 2
    if count & 0xFFFF0000:
        raise SceneError("not a scene container")
    for i in range(1, count):
        nxt = struct.unpack_from(">I", data, offset + 4 * i)[0]
        if nxt == 0:
            count = i
        elif nxt < first:
            first = nxt
            count = first >> 2
    offs = [offset + struct.unpack_from(">I", data, offset + 4 * i)[0] for i in range(count)]
    out = []
    for o in offs:
        nxt = min([e for e in offs if e > o] + [end])
        out.append(bytes(data[o:nxt]))
    return out


class Frame:
    __slots__ = ("time", "op", "args")

    def __init__(self, time: int, op: int, args: bytes):
        self.time, self.op, self.args = time, op, args

    def arg(self, i: int) -> int:
        return struct.unpack_from(">H", self.args, i * 2)[0]

    def sarg(self, i: int) -> int:
        return struct.unpack_from(">h", self.args, i * 2)[0]

    def raw_text(self) -> bytes:
        return self.args.split(b"\0", 1)[0]

    def text(self) -> str:
        return self.args.split(b"\0", 1)[0].decode("cp932", "replace")      # (Shift-JIS: the US disc's text is full-width)


class Scene:
    def __init__(self, number: int, palettes: bytes, tilesets: list, tile_data: bytes, frames: list[Frame]):
        self.number, self.palettes, self.tilesets, self.tile_data, self.frames = number, palettes, tilesets, tile_data, frames


def decode_frames(data: bytes) -> list[Frame]:
    out, p = [], 0
    while p + 2 <= len(data):
        size = struct.unpack_from(">H", data, p)[0]
        if not size:
            return out
        if p + 6 > len(data):
            break
        time, op = struct.unpack_from(">HH", data, p + 2)
        if op >= len(OPCODES):
            raise SceneError(f"unknown command {op} at {p}")
        # (the original reads arguments straight from the stream: a command that reads past its own size
        # sees the next frame's bytes - so keep some)
        out.append(Frame(time, op, bytes(data[p + 6:p + 6 + max(size - 6, 24)])))
        p += size & ~1
    raise SceneError("the frames don't end")


def load_scene(visual: bytes, n: int) -> Scene:
    off, size = scene_range(n)
    res = _container(visual, off, size)
    if len(res) < 4:
        raise SceneError(f"scene {n}: {len(res)} resources")
    tilesets, d, pos = [], res[1], 0
    while pos + 8 <= len(d):
        o = struct.unpack_from(">I", d, pos)[0]
        if o & 0xFFFF == 0xFFFF:
            break
        w, h = struct.unpack_from(">HH", d, pos + 4)
        tilesets.append((o, w, h))
        pos += 8
    return Scene(n, res[0], tilesets, res[2], decode_frames(res[3]))


class DrawObject:
    __slots__ = ("agg", "tiles", "width", "height", "name", "x", "y", "addr")

    def __init__(self):
        self.agg = self.width = self.height = self.name = self.x = self.y = self.addr = 0
        self.tiles = b""


class Interpreter:
    """Runs one scene against `backend` (see segavdp.Backend for the calls). `tick(now_ms)` is one pass of
    the original's loop (a 60 Hz frame): the commands that are due, then the waterdeep / speech animations.
    Returns False when the scene is over. `fast` runs commands without waiting (a skip: the scene's end
    state - palettes, scrolls - is reached as if it had been played)."""

    def __init__(self, scene: Scene, backend, rng: random.Random | None = None, chained: bool = False):
        self.scene, self.b, self.chained = scene, backend, chained
        self.rng = rng or random.Random()
        self.objs = [DrawObject() for _ in range(100)]
        self.pos = 0
        self.start_ms = None
        self.waterdeep = 0
        self.waterdeep_timer = 0
        self.speech = 0
        self.speech_type = 0
        self.speech_ops = [0] * 14
        self.speech_timer = 0
        self.speech_no = 0
        self.speech_frame = 0
        self.new_track = -1
        self.done = False
        self.opcode_log: list = []

    # ---- the loop ----
    def begin(self, now_ms: int) -> None:
        # (the intro waits 2 s first; a scene run on from the one before it - 54 after 53 - doesn't set the screen up again)
        self.start_ms = now_ms + (2000 if self.scene.number == INTRO else 0)
        self.b.begin_scene(self.scene, self.chained)
        if self.scene.number in (55, 56):
            self.b.play_track(2)

    def tick(self, now_ms: int, fast: bool = False) -> bool:
        if self.done:
            return False
        if self.start_ms is None:
            self.begin(now_ms)
        frames = self.scene.frames
        if self.pos >= len(frames):
            self.done = True
            return False
        self.b.fast = fast
        # (a fade or the orb zoom blocks in the original: the commands wait for it, the timeline doesn't)
        due = not self.b.busy() and (fast or now_ms >= self.start_ms + frames[self.pos].time * 16667 // 1000)
        if due:
            t = frames[self.pos].time
            while self.pos < len(frames) and frames[self.pos].time == t:
                self.run(frames[self.pos], fast)
                self.pos += 1
                if self.b.busy():
                    break
        if self.waterdeep:
            self._waterdeep()
        if self.speech:
            self._speech()
        self.b.frame(fast)
        if self.pos >= len(frames):
            self.done = True
        return not self.done

    # ---- commands ----
    def run(self, f: Frame, fast: bool = False) -> None:
        name, b, o = OPCODES[f.op], self.b, self.objs
        self.opcode_log.append(name)
        a, s = f.arg, f.sarg
        if name == "init_draw_object":
            i = a(0)
            w = o[i]
            ts = self.scene.tilesets[i] if i < len(self.scene.tilesets) else (0, 0, 0)
            w.agg, w.width, w.height = a(1), ts[1], ts[2]
            w.tiles = self.scene.tile_data[ts[0]:ts[0] + ((ts[1] * ts[2]) << 5)]
            prev = o[i - 1] if i else DrawObject()
            n = a(2)
            w.name = ((prev.width * prev.height + prev.name) & 0xFFFF if n == 0xFFFF
                      else prev.name if n == 0xFFFE else n)
            w.x, w.y, w.addr = a(3), a(4), a(5)
        elif name == "draw_tile_set":
            w = o[a(0)]
            b.fill_rect(w.addr, w.x, w.y, w.width, w.height, w.name, True)
        elif name == "load_tile_data_single":
            w = o[a(0)]
            b.load_vram(w.tiles, (w.width * w.height) << 5, (w.name & 0x7FF) << 5)
        elif name == "draw_tile_set_custom":
            b.fill_rect(a(4), a(0), a(1), a(2), a(3), a(5), True)
        elif name == "draw_tile_set_custom_top_to_bottom":
            b.fill_rect(a(4), a(0), a(1), a(2), a(3), a(5), True, True)
        elif name == "fill_rect":
            b.fill_rect(a(4), a(0), a(1), a(2), a(3), a(5))
        elif name == "init_sprite":
            d = o[a(1)]
            b.init_sprite(a(0), d.x << 3, d.y << 3, d.name, d.addr)
        elif name == "remove_sprite":
            b.init_sprite(a(0), 0x4000, 0, 0, 0)
        elif name == "display_text_jp":
            pass                                              # (the Japanese disc only)
        elif name in ("fade_to_neutral", "fade_to_neutral2"):
            b.fade_to_neutral(a(0))
        elif name == "fade_to_black":
            b.fade_to_black(a(0))
        elif name == "fade_to_white":
            b.fade_to_white(a(0))
        elif name == "set_palette":
            b.select_palette(a(1) + 31, a(0))
        elif name == "v_scroll":
            b.v_scroll(a(0), s(1), a(2), a(3), s(4), a(5))
        elif name == "h_scroll":
            b.h_scroll(a(0), s(1), a(2), a(3), s(4), a(5))
        elif name == "palette_ops":
            b.palette_ops(s(0), s(1), s(2))
        elif name == "init_sprite_custom_coords":
            d = o[a(1)]
            b.init_sprite(a(0), s(2), s(3), d.name, d.addr)
        elif name == "fill_rect_with_pattern":
            b.fill_rect(a(4), a(0), a(1), a(2), a(3), a(5), False, False, T_PATTERNS[a(6)])
        elif name == "load_tile_data_series":
            for d in o[a(0):a(0) + a(1)]:
                b.load_vram(d.tiles, (d.width * d.height) << 5, (d.name & 0x7FF) << 5)
        elif name == "draw_tile_set_series":
            for d in o[a(0):a(0) + a(1)]:
                b.fill_rect(d.addr, d.x, d.y, d.width, d.height, d.name, True)
        elif name == "init_sprite_series":
            sid = a(0)
            for d in o[a(1):a(1) + a(2)]:
                b.init_sprite(sid, d.x << 3, d.y << 3, d.name, d.addr)
                sid += 1
        elif name == "init_sprite_custom":
            b.init_sprite(a(0), s(2), s(3), a(1), a(4))
        elif name == "draw_tile_set_custom_coords":
            w = o[a(0)]
            b.fill_rect(w.addr, a(1), a(2), w.width, w.height, w.name, True)
        elif name == "wait_for_palette_fade":
            b.wait_for_palette_fade()
        elif name == "clear_sprites":
            b.clear_sprites()
        elif name == "move_sprites2":
            b.move_sprites2(a(0), a(1), s(2), s(3))
        elif name == "move_sprites":
            b.move_sprites(a(0), a(1), s(2), s(3))
        elif name == "move_morph_sprite":
            b.move_morph_sprite(a(0), a(1), s(2), s(3))
        elif name == "unpause_cd":
            if self.new_track != -1:
                b.play_track(self.new_track)
            self.new_track = -1
        elif name == "toggle_waterdeep_animations":
            self.waterdeep, self.waterdeep_timer = a(0), 0
        elif name == "assign_speech_anim_graphics":
            if a(0) == 100:
                self.speech_type = a(1)
            else:
                self.speech_ops[a(0) * 2], self.speech_ops[a(0) * 2 + 1] = a(1), a(2)
        elif name == "toggle_speech_animation":
            self.speech, self.speech_timer = a(0), 0
            if self.speech:
                self._speech_graphics(0)
        elif name == "orb_zoom_effect":
            b.orb_zoom(o[16], fast)
        elif name == "stop_cd":
            b.stop_track()
        elif name == "play_cd":
            track = T.SEQUENCE_TRACK_MAP[a(0)] if a(0) < len(T.SEQUENCE_TRACK_MAP) else 0
            if track:
                self.new_track = track
            b.stop_track()
        elif name == "display_text_en":
            b.text(f.raw_text(), self.scene.number)
        elif name == "load_custom_palettes":
            b.load_palettes(self.scene.palettes[a(0) << 5:])
        # void, play_sound_effect (no Sega sound effects): nothing

    # ---- the two animations the original runs every frame ----
    def _waterdeep(self) -> None:
        self.waterdeep_timer -= 1
        if self.waterdeep_timer > 0:
            return
        self.waterdeep_timer = 5
        for _ in range(5):
            r = self.rng.randint(0, 30)
            d = self.objs[10 + r]
            k = T.WD_ANIM_SPRITES[r]
            self.b.init_sprite(k + 3, T.WD_DS_X[k] - 80, T.WD_DS_Y[k] + 32, d.name, d.addr)

    def _speech(self) -> None:
        self.speech_timer -= 1
        if self.speech_timer > 0:
            return
        op = -1
        run = True
        while run:
            if self.speech_timer == 0:
                i = self.speech_no * 12 + self.speech_frame
                a, t = T.SPEECH_ANIM_DATA[i], T.SPEECH_ANIM_DATA[i + 1]
                self.speech_timer = t
                if a != 0xFF:
                    op, run = a, False
                self.speech_frame += 2
            else:
                self.speech_timer = 0
            if op == -1:
                self.speech_no = self.rng.randint(4, 6) if self.speech_type == 2 else self.rng.randint(0, 3)
                self.speech_frame = 0
        self._speech_graphics(op)

    def _speech_graphics(self, op: int) -> None:
        d = self.objs[self.speech_ops[op * 2]]
        if self.speech_ops[op * 2 + 1]:
            self.b.load_vram(d.tiles, (d.width * d.height) << 5, (d.name & 0x7FF) << 5)
        else:
            self.b.fill_rect(d.addr, d.x, d.y, d.width, d.height, d.name, True)


T_PATTERNS = (T.PATTERN_TABLE0, T.PATTERN_TABLE1, T.PATTERN_TABLE2, T.PATTERN_TABLE3, T.PATTERN_TABLE4, T.PATTERN_TABLE5)
