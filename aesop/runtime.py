# Eye of the Beholder clone in Python
# Copyright (C) 2026 The EOB Python clone authors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.


"""
aesop.runtime - EOB3's built-in functions (EOB3 step E3-2): the screen and its
windows, text, events and input, strings, maths, objects, memory, and quiet
stand-ins for sound until E3-5. Ported from Thirdeye runtime/graphics.cpp,
event.cpp, rtcode.cpp, rtobject.cpp and sound.cpp (github.com/psi29a/thirdeye,
GPLv3).

    rt = Runtime(res, host=None)       # host: aesop.host.Host, or None (no window)
    rt.attach(objects, vm)             # the object system and interpreter it serves
    vm.runtime = rt                    # the interpreter calls rt.call(name, args, vm)

Every built-in checks its argument count: too few answers 0 and is noted in
.unknown as "<name>/argc", as is any name not ported yet ("<name>").
"""
from __future__ import annotations

import os
import random

from aesop.events import EventSystem, SYS_KEYDOWN
from aesop.screen import Screen, format_sop
from aesop import story3
from aesop.vm import decode_addr

# what a wrong or damaged resource raises in the loaders (bitmap, palette, font, res)
BAD_RESOURCE = Exception

BOOT_MODE_CELL = 1264


class Relaunch(Exception):
    """launch(): DOS ran another program (cine.exe, chgen.exe) which booted EOB3 again in
    the mode the scripts poked into cell 1264 first."""

    def __init__(self, program: str, extras: list[str], mode: int) -> None:
        super().__init__(f"launch {program} {' '.join(extras)} (then mode {mode:#x})")
        self.program, self.extras, self.mode = program, extras, mode


class Quit(Exception):
    """The player closed the window."""


# name -> fewest arguments it needs
ARITY = {
    "open_transfer_file": 1, "player_attrib": 3, "item_attrib": 3, "arrow_count": 1,     # (E3-6)
    "assign_subwindow": 6, "assign_window": 5, "release_window": 1,
    "set_x1": 2, "set_x2": 2, "set_y1": 2, "set_y2": 2,
    "get_x1": 1, "get_y1": 1, "get_x2": 1, "get_y2": 1, "mouse_in_window": 1,
    "set_palette": 2, "draw_bitmap": 5, "fill_rectangle": 6, "set_mouse_pointer": 2,
    "text_window": 2, "wipe_window": 2, "text_style": 2, "text_color": 3, "text_xy": 3,
    "get_text_x": 1, "get_text_y": 1, "char_width": 2, "font_height": 1, "crout": 1, "dprint": 1,
    "draw_line": 6, "draw_rectangle": 6, "hash_rectangle": 6, "solid_bar_graph": 14,
    "pixel_fade": 3, "visible_bitmap_rect": 6, "sprint": 2, "print": 2,
    "notify": 4, "cancel": 4, "post_event": 3, "send_event": 3, "flush_event_queue": 3,
    "peekmem": 1, "pokemem": 2, "absv": 1, "minv": 2, "maxv": 2, "dice": 2, "rnd": 2,
    "string_len": 1, "strval": 1, "envval": 1, "copy_string": 2, "load_string": 2,
    "create_program": 2, "create_object": 1, "destroy_object": 1,
    "load_sound_block": 3, "play_sequence": 3, "sound_effect": 1,
    # EOB3's own (aesop.eye)
    "change_level": 2, "load_resource": 2, "string_compare": 2, "step_FDIR": 2, "distance": 4,
    "seek_direction": 4, "step_X": 4, "step_Y": 4, "step_square_X": 3, "step_square_Y": 3,
    "step_region": 2, "spell_request": 4, "spell_list": 5, "magic_field": 4, "savegame_title": 1,
    "restore_items": 1, "restore_level_objects": 2, "suspend_game": 1, "save_game": 2,
}
QUIET = {"show_mouse", "hide_mouse", "lock_mouse", "unlock_mouse", "standby_cursor", "resume_cursor",
         "set_wait_pointer", "wait_vertical_retrace", "init_graphics", "shutdown_graphics",
         "init_interface", "shutdown_interface", "flush_cache", "thrash_cache", "text_refresh_window",
         "beep", "diagnose",
         }


def ascnum(s: str) -> int:
    """RTCODE.C ascnum: decimal, 0x hex, 0b binary, 'c' a character; -1 if none."""
    s = s.lstrip()
    neg = False
    if s[:1] in "+-" and s:
        neg, s = s[0] == "-", s[1:]
    if s.startswith("'"):
        return ord(s[1]) if len(s) > 1 else -1
    base = 10
    if s.startswith("0x"):
        base, s = 16, s[2:]
    elif s.startswith("0b"):
        base, s = 2, s[2:]
    digits = ""
    for ch in s:
        if ch.isdigit() or (base == 16 and ch.lower() in "abcdef"):
            if base == 2 and ch not in "01":
                break
            digits += ch
        else:
            break
    if not digits:
        return -1
    v = int(digits, base)
    return -v if neg else v


class Runtime:
    def __init__(self, res, host=None, record: bool = False, seed: int = 0x9E3779B9) -> None:
        self.res = res
        self.host = host
        self.screen = Screen(res)
        self.events: EventSystem | None = None
        self.objects = None
        self.vm = None
        self.mem: dict[int, int] = {}
        self.on_string = None                        # told each string's number as it's read (aesop.journal3)
        self.extra_strings: dict[int, str] = {}      # string numbers of our own (aesop.rest3)
        self.record = record
        self.calls: list[tuple[str, tuple[int, ...]]] = []
        self.unknown: set[str] = set()
        self._rnd = random.Random(seed)
        self._dice = random.Random()
        from aesop.sound import SoundBank
        self.sounds = SoundBank(res)           # (E3-5) the scripts' clips
        self.sound_on = True                   # set_sound_status: the game's own switch
        self.music_resident = False            # between load_music and unload_music
        self._table = {name[3:]: getattr(self, name) for name in dir(self) if name.startswith("rt_")}

    def attach(self, objects, vm) -> None:
        self.objects = objects
        self.vm = vm
        self.events = EventSystem(objects)

    # ---- the interpreter's entry point ----
    def call(self, name: str, args, vm) -> int:
        if self.record:
            self.calls.append((name, tuple(args)))
        need = ARITY.get(name, 0)
        if len(args) < need:
            self.unknown.add(f"{name}/argc")
            return 0
        fn = self._table.get(name)
        if fn is None:
            if name not in QUIET:
                self.unknown.add(name)
            return 0
        r = fn(args)
        return 0 if r is None else int(r)

    # ---- helpers ----
    def _string(self, addr: int) -> str:
        return self.vm.read_string(addr) if self.vm is not None and decode_addr(addr)[0] else ""

    def _string_resource(self, num: int) -> str:
        if self.on_string is not None:             # (our addition: aesop.journal3)
            self.on_string(num)
        if num in self.extra_strings:              # (our own lines in EOB3's menus: aesop.rest3)
            return self.extra_strings[num]
        try:
            data = self.res.entry(num).data
        except (KeyError, IndexError):
            return ""
        if data[:2] == b"S:":
            data = data[2:]
        return story3.string(num, data.split(b"\0", 1)[0].decode("latin-1"))   # (our addition: the story's changes)

    def _format(self, fmt: str, args) -> str:
        return format_sop(fmt, list(args), self._string, self._string_resource)

    def _present(self) -> None:
        if self.host is not None:
            self.host.present()

    def _pump(self) -> None:
        if self.host is not None:
            self.host.pump()

    # ---- windows ----
    def rt_assign_subwindow(self, a):
        return self.events.assign_window(a[0], a[2], a[3], a[4], a[5])

    def rt_assign_window(self, a):
        return self.events.assign_window(a[0], a[1], a[2], a[3], a[4])

    def rt_release_window(self, a):
        self.events.release_window(a[0])

    def _edge(self, a, which):
        self.events.set_edge(a[0], which, a[1])
        rect = self.events.window(a[0])
        if rect:
            self.screen.window_moved(a[0], rect)

    def rt_set_x1(self, a):
        self._edge(a, "l")

    def rt_set_x2(self, a):
        self._edge(a, "r")

    def rt_set_y1(self, a):
        self._edge(a, "t")

    def rt_set_y2(self, a):
        self._edge(a, "b")

    def _get(self, a, i):
        rect = self.events.window(a[0])
        return rect[i] if rect else 0

    def rt_get_x1(self, a):
        return self._get(a, 0)

    def rt_get_y1(self, a):
        return self._get(a, 1)

    def rt_get_x2(self, a):
        return self._get(a, 2)

    def rt_get_y2(self, a):
        return self._get(a, 3)

    def rt_mouse_in_window(self, a):
        return 1 if self.events.mouse_in_window(a[0]) else 0

    # ---- drawing ----
    def rt_set_palette(self, a):
        try:
            self.screen.set_palette(a[0], a[1] & 0xFFFF)
        except BAD_RESOURCE:
            self.unknown.add("set_palette/resource")

    def rt_draw_bitmap(self, a):
        page, table, number, x, y = a[0], a[1], a[2], a[3], a[4]
        scale = a[5] if len(a) > 5 else 0
        mirror = a[6] if len(a) > 6 else 0
        try:
            flash = getattr(self.host, "flash", None)          # (our fix: a monster just hit, aesop.flash3)
            flat = flash.colour(a[8]) if flash is not None and len(a) > 8 else None
            extra = {} if flat is None else {"flat": flat}
            hits = getattr(self.host, "hits", None)            # (our addition: where a monster's seen, aesop.hits3)
            if hits is not None and hits.drawing is not None:
                hits.seen(table & 0xFFFF, number & 0xFFFF, x, y, mirror, scale)
            self.screen.draw_bitmap(table & 0xFFFF, number & 0xFFFF, x, y, mirror, scale,
                                    self.events.window(page), **extra)
        except BAD_RESOURCE:
            self.unknown.add("draw_bitmap/resource")

    def rt_fill_rectangle(self, a):
        self.screen.fill_rect(a[1], a[2], a[3], a[4], a[5])

    def rt_draw_line(self, a):
        self.screen.draw_line(a[1], a[2], a[3], a[4], a[5])

    def rt_draw_rectangle(self, a):
        self.screen.draw_rect(a[1], a[2], a[3], a[4], a[5])

    def rt_hash_rectangle(self, a):
        self.screen.hash_rect(a[1], a[2], a[3], a[4], a[5])

    def rt_wipe_window(self, a):
        rect = self.events.window(a[0])
        if rect:
            self.screen.fill_rect(*rect, a[1] & 0xFF)

    def rt_solid_bar_graph(self, a):
        x0, y0, x1, y1, lb, tr, bkgnd, grn, yel, red, val, mn, crit, mx = a[:14]
        s = self.screen
        s.draw_line(x0, y0, x0, y1, lb)
        s.draw_line(x0, y1, x1, y1, lb)
        s.draw_line(x1, y1 - 1, x1, y0, tr)
        s.draw_line(x1, y0, x0 + 1, y0, tr)
        btop, bbtm, blft, brgt = y0 + 1, y1 - 1, x0 + 1, x1 - 1
        width = brgt - blft
        val = max(mn, min(mx, val))
        rng = (mx - mn) or 1
        grayx = blft + int((val - mn) * width / rng)
        if grayx != brgt:
            s.fill_rect(grayx, btop, brgt, bbtm, bkgnd)
        colour = red if val <= crit else (grn if val * 3 >= mx else yel)
        if val != mn and grayx == blft:
            grayx = blft + 1
        if grayx != blft:
            s.fill_rect(blft, btop, grayx, bbtm, colour)

    def rt_visible_bitmap_rect(self, a):
        x, y, flip, table, number, array = a[:6]
        try:
            box = self.screen.bitmap_rect(table & 0xFFFF, number & 0xFFFF, x, y, flip)
        except BAD_RESOURCE:
            self.unknown.add("visible_bitmap_rect/resource")
            box = None
        out = box or (0, 0, 0, 0)
        if self.vm is not None:
            self.vm.write_bytes(array, b"".join((v & 0xFFFF).to_bytes(2, "little") for v in out))
        return 1 if box else 0

    def rt_set_mouse_pointer(self, a):
        self.screen.pointer = (a[0] & 0xFFFF, a[1] & 0xFFFF)
        self.screen.dirty = True

    def rt_refresh_window(self, a):
        self._present()

    def rt_color_fade(self, a):
        self._present()

    def rt_light_fade(self, a):
        self._present()

    def rt_pixel_fade(self, a):
        rect = self.events.window(a[1]) or self.events.window(a[0]) or (0, 0, 319, 199)
        if self.host is not None:
            self.host.pixel_fade(rect, a[2])

    # ---- text ----
    def rt_text_window(self, a):
        rect = self.events.window(a[1])
        if rect:
            self.screen.text_window(a[0], rect, a[1])

    def rt_text_style(self, a):
        try:
            self.screen.text_style(a[0], a[1] & 0xFFFF, None)
        except BAD_RESOURCE:
            self.unknown.add("text_style/resource")
        if len(a) > 2:
            self.screen._tw(a[0]).justify = a[2]

    def rt_text_color(self, a):
        self.screen.text_color(a[0], a[2])

    def rt_text_xy(self, a):
        self.screen.text_xy(a[0], a[1], a[2])

    def rt_get_text_x(self, a):
        return self.screen.text_pos(a[0])[0]

    def rt_get_text_y(self, a):
        return self.screen.text_pos(a[0])[1]

    def rt_char_width(self, a):
        return self.screen.char_width(a[0], a[1] & 0xFF)

    def rt_font_height(self, a):
        return self.screen.font_height(a[0])

    def rt_crout(self, a):
        self.screen.print_text(a[0], "\n")

    def rt_dprint(self, a):
        self.screen.print_text(0, self._format(self._string(a[0]), a[1:]))

    def rt_sprint(self, a):
        self.screen.print_text(a[0], self._format(self._string(a[1]), a[2:]))

    def rt_print(self, a):
        fmt = self._string(a[1]) if decode_addr(a[1])[0] else self._string_resource(a[1] & 0xFFFF)
        self.screen.print_text(a[0], self._format(fmt, a[2:]))

    # ---- events ----
    def rt_notify(self, a):
        self.events.notify(a[0], a[1], a[2], a[3])

    def rt_cancel(self, a):
        self.events.cancel(a[0], a[1], a[2], a[3])

    def rt_post_event(self, a):
        self.events.post_event(a[0], a[1], a[2])

    def rt_send_event(self, a):
        self.events.send_event(a[0], a[1], a[2])

    def rt_dispatch_event(self, a):
        self._pump()
        self.events.dispatch_event()

    def rt_drain_event_queue(self, a):
        self.events.drain_event_queue()

    def rt_peek_event(self, a):
        self._pump()
        return 1 if self.events.peek_event() else 0

    def rt_getkey(self, a):
        if self.host is not None:
            while self.events.find_event(SYS_KEYDOWN, -1) < 0:
                self.host.pump()
        self.events.remove_event(SYS_KEYDOWN, -1, -1)

    def rt_flush_event_queue(self, a):
        self.events.flush_event_queue(a[0], a[1], a[2])

    def rt_flush_input_events(self, a):
        self.events.flush_input_events()

    def rt_mouse_XY(self, a):
        x, y = self.events.pointer()
        v = (y & 0xFFFF) << 16 | (x & 0xFFFF)
        return v - (1 << 32) if v & 0x80000000 else v

    # ---- memory, maths, strings ----
    def rt_peekmem(self, a):
        return self.mem.get(a[0], 0)

    def rt_pokemem(self, a):
        self.mem[a[0]] = a[1]

    def rt_absv(self, a):
        return -a[0] if a[0] < 0 else a[0]

    def rt_minv(self, a):
        return min(a[0], a[1])

    def rt_maxv(self, a):
        return max(a[0], a[1])

    def rt_dice(self, a):
        count, sides = a[0], a[1]
        total = a[2] if len(a) > 2 else 0
        for _ in range(max(0, count)):
            if sides > 0:
                total += self._dice.randint(1, sides)
        return total

    def rt_rnd(self, a):
        lo, hi = a[0], a[1]
        if hi < lo:
            lo, hi = hi, lo
        return lo + self._rnd.randrange(hi - lo + 1)

    def rt_string_len(self, a):
        return len(self._string(a[0]))

    def rt_strval(self, a):
        return ascnum(self._string(a[0]))

    def rt_envval(self, a):
        v = os.environ.get(self._string(a[0]))
        return ascnum(v) if v is not None else -1

    def rt_copy_string(self, a):
        src = self._string(a[0]).encode("latin-1", "replace") + b"\0"
        self.vm.write_bytes(a[1], src)

    def rt_load_string(self, a):
        try:
            data = self.res.entry(a[1] & 0xFFFF).data
        except KeyError:
            return 0
        if data[:2] == b"S:":
            old = data[2:].split(b"\0", 1)[0].decode("latin-1")
            new = story3.string(a[1] & 0xFFFF, old)
            self.vm.write_bytes(a[0], data[2:] if new == old else new.encode("latin-1", "replace") + b"\0")
        return 0

    # ---- sound (E3-5) ----
    def rt_init_sound(self, a):
        self.sound_on = True                   # (Thirdeye: init_sound arms the sound again)
        return 0

    def _silence_music(self) -> None:
        if self.host is not None and hasattr(self.host, "stop_music"):
            self.host.stop_music()

    def rt_shutdown_sound(self, a):
        self.sound_on = False
        self._silence_music()

    def rt_set_sound_status(self, a):
        self.sound_on = bool(a[0]) if a else True
        if not self.sound_on:                  # "Turn Sounds Off" stops a cue already playing
            self._silence_music()

    def rt_load_music(self, a):
        self.music_resident = True

    def rt_unload_music(self, a):
        if self.music_resident and self.host is not None and hasattr(self.host, "stop_music"):
            self.host.stop_music()
        self.music_resident = False

    def rt_play_sequence(self, a):
        """play_sequence(MT-32, AdLib, PC speaker): we play the AdLib one."""
        num = a[1] & 0xFFFF
        if not (self.sound_on and self.music_resident and num) or self.host is None:
            return
        if not hasattr(self.host, "play_music"):
            return
        try:
            data = self.res.entry(num).data
        except KeyError:
            self.unknown.add("play_sequence/resource")
            return
        self.host.play_music(data, num)

    def rt_load_sound_block(self, a):
        """The table at a[2] (32-bit resource numbers, 0 ends it) into the bank."""
        numbers = []
        for i in range(256):
            raw = self.vm.read_bytes(a[2] + 4 * i, 4) if self.vm is not None else None
            num = int.from_bytes(raw, "little", signed=True) if raw else 0
            if num <= 0:
                break
            numbers.append(num)
        self.sounds.load_block(a[0], numbers)

    def rt_sound_effect(self, a):
        clip = self.sounds.clip(a[0])
        if clip and self.sound_on and self.host is not None and hasattr(self.host, "play_effect"):
            self.host.play_effect(clip, a[0])

    # ---- objects and programs ----
    def rt_do_dots(self, a):
        """An explosion's particles (page, view, x, y, scale, radius, count, step, aspect, colours): shown over the
        view as time passes (Host.dots) - the original stops the game while they fly."""
        if self.host is not None and hasattr(self.host, "dots") and len(a) >= 10:
            self.host.dots(*a[2:9], tuple(self.vm.read_string(a[9]).encode("latin-1")) + (0,))

    def rt_do_ice(self, a):
        """A cone's vortex (page, view, count, radius, step, disorder, colours): Host.vortex."""
        if self.host is not None and hasattr(self.host, "vortex") and len(a) >= 7:
            self.host.vortex(*a[2:6], tuple(self.vm.read_string(a[6]).encode("latin-1")) + (0,))

    def rt_create_program(self, a):
        return self.objects.create_program(a[0], a[1] & 0xFFFF)

    def rt_create_object(self, a):
        return self.objects.create(a[0] & 0xFFFF)

    def rt_destroy_object(self, a):
        r = self.objects.destroy(a[0])
        self.events.cancel_entity_requests(a[0])
        return r

    def rt_launch(self, a):
        names = [self._string(v) for v in a]
        names = [n for n in names if n]
        program = names[0] if names else ""
        raise Relaunch(program, names[1:], self.mem.get(BOOT_MODE_CELL, 0))
