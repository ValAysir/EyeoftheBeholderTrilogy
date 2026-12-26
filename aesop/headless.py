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
aesop.headless - a host with no window (EOB3 step E3-3): the heartbeat advances
on simulated time (one 32 ms beat per frame), frames are "presented" by
counting them, input comes from a script as in aesop.host. For tests and for
measuring the scripts without pygame.

    h = HeadlessHost(input_script=[(frame, ("key", 0x4800)), ...])
    rt = EyeRuntime(res, save_dir, host=h); ... h.bind(rt, vm)
"""
from __future__ import annotations

BEAT_MS = 32
PUMPS_PER_FRAME = 4          # dispatch_event calls per simulated frame while idle


class HeadlessHost:
    def __init__(self, input_script=None, max_frames: int | None = None) -> None:
        self.script = sorted(input_script or [], key=lambda e: e[0])
        self.max_frames = max_frames
        self.runtime = None
        self.vm = None
        self.frames = 0
        self.presents = 0
        self.ops_per_frame: list[int] = []
        self.relaunches: list[str] = []
        self._pumps = 0
        self._mark = 0
        self._release_at = None
        self.on_frame = None          # optional callback(host) each frame
        self.effects: list[tuple[int, int]] = []     # (E3-5) (frame, index) of each sound effect
        self.cues: list[tuple[int, int]] = []        # (E3-5) (frame, resource) of each music cue
        self.music_stops = 0
        self.transfer_files: dict[str, bytes] = {}   # (E3-6) by the upper-case base name
        self.films: list[str] = []                   # (E3-7) films asked for

    def bind(self, runtime, vm) -> None:
        self.runtime, self.vm = runtime, vm
        self._mark = vm.ops

    def _frame(self) -> None:
        self.frames += 1
        self.ops_per_frame.append(self.vm.ops - self._mark)
        self._mark = self.vm.ops
        ev = self.runtime.events
        if self._release_at is not None and self.frames >= self._release_at:
            ev.mouse_button(False, False)
            self._release_at = None
        while self.script and self.script[0][0] <= self.frames:
            _, action = self.script.pop(0)
            kind = action[0]
            if kind == "move":
                ev.mouse_move(action[1], action[2])
            elif kind == "rclick":                   # (E3-5) the right button: attack
                ev.mouse_move(action[1], action[2])
                ev.mouse_button(False, True)
                self._release_at = self.frames + 2
            elif kind == "click":
                ev.mouse_move(action[1], action[2])
                ev.mouse_button(True, False)
                self._release_at = self.frames + 2
            elif kind == "key":
                ev.key_down(action[1])
            elif kind == "text":                     # (E3-4) typed characters, as given
                for ch in action[1]:
                    ev.key_down(ord(ch))
            elif kind == "close":
                from aesop.runtime import Quit
                raise Quit("closed (script)")
        ev.timer_tick(self.frames)
        if self.on_frame:
            self.on_frame(self)
        if self.max_frames is not None and self.frames >= self.max_frames:
            from aesop.runtime import Quit
            raise Quit("frame limit")

    def pump(self) -> None:
        self._pumps += 1
        if self._pumps >= PUMPS_PER_FRAME or not self.runtime.events.busy():
            self._pumps = 0
            self._frame()

    def play_film(self, name: str) -> None:
        """(E3-7) A film the scripts asked for: recorded, not played."""
        self.films.append(name)

    def transfer_file(self, name: str) -> bytes | None:
        """(E3-6) The party transfer file the scripts open ("CREATE.SAV", "TRANSFER.SAV")."""
        return self.transfer_files.get(name)

    def play_effect(self, clip: bytes, index: int = -1) -> None:
        self.effects.append((self.frames, index))

    def play_music(self, data: bytes, num: int = -1) -> None:
        self.cues.append((self.frames, num))

    def stop_music(self) -> None:
        self.music_stops += 1

    def present(self) -> None:
        self.presents += 1
        self.runtime.screen.dirty = False

    def pixel_fade(self, rect, intervals: int) -> None:
        self.present()
