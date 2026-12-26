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
controllers.py - Game controllers through Pygame (SDL's GameController:
XInput pads and anything SDL has a mapping for, with the same button names
whatever the driver). Turns their events into gamepad.Pad calls.
(our addition)

Pads plugged in while the game runs are picked up; one unplugged lets go
of anything it held. Without SDL's controller support it does nothing.
"""

from __future__ import annotations

import pygame

try:
    from pygame._sdl2 import controller as _sdl_controller
except Exception:                                   # (old Pygame, or the tests' stand-in)
    _sdl_controller = None


def _const(name, default=None):
    return getattr(pygame, name, default)


AXES = {"CONTROLLER_AXIS_LEFTX": "leftx", "CONTROLLER_AXIS_LEFTY": "lefty",
        "CONTROLLER_AXIS_RIGHTX": "rightx", "CONTROLLER_AXIS_RIGHTY": "righty",
        "CONTROLLER_AXIS_TRIGGERLEFT": "lefttrigger", "CONTROLLER_AXIS_TRIGGERRIGHT": "righttrigger"}
BUTTONS = {"CONTROLLER_BUTTON_A": "a", "CONTROLLER_BUTTON_B": "b", "CONTROLLER_BUTTON_X": "x",
           "CONTROLLER_BUTTON_Y": "y", "CONTROLLER_BUTTON_BACK": "back", "CONTROLLER_BUTTON_START": "start",
           "CONTROLLER_BUTTON_GUIDE": "guide", "CONTROLLER_BUTTON_LEFTSHOULDER": "lb",
           "CONTROLLER_BUTTON_RIGHTSHOULDER": "rb", "CONTROLLER_BUTTON_LEFTSTICK": "ls",
           "CONTROLLER_BUTTON_RIGHTSTICK": "rs", "CONTROLLER_BUTTON_DPAD_UP": "dpad_up",
           "CONTROLLER_BUTTON_DPAD_DOWN": "dpad_down", "CONTROLLER_BUTTON_DPAD_LEFT": "dpad_left",
           "CONTROLLER_BUTTON_DPAD_RIGHT": "dpad_right"}


class Controllers:
    def __init__(self):
        self.pads = {}                  # SDL instance id -> Controller
        self.axes = {_const(k): v for k, v in AXES.items() if _const(k) is not None}
        self.buttons = {_const(k): v for k, v in BUTTONS.items() if _const(k) is not None}
        self.ok = False
        if _sdl_controller is None:
            return
        try:
            _sdl_controller.init()
            self.ok = True
            for i in range(_sdl_controller.get_count()):
                self._open(i)
        except Exception as exc:
            print(f"[controllers] not available: {exc}")

    def _open(self, index: int) -> None:
        try:
            if not _sdl_controller.is_controller(index):
                return
            pad = _sdl_controller.Controller(index)
            iid = pad.as_joystick().get_instance_id()
            if iid in self.pads:
                return
            self.pads[iid] = pad
            print(f"[controllers] using {pad.name}")
        except Exception as exc:
            print(f"[controllers] can't open controller {index}: {exc}")

    def rumble(self, strength: float, ms: int) -> None:
        """(our addition) Shake every controller that can (0-1, for `ms`)."""
        for pad in self.pads.values():
            try:
                pad.rumble(strength * 0.6, strength, int(ms))
            except Exception:
                pass

    def handle(self, event, pad) -> bool:
        """Pass a Pygame event on to `pad` (a gamepad.Pad) if it's a
        controller's; True if it was."""
        t = event.type
        if t == _const("CONTROLLERAXISMOTION"):
            name = self.axes.get(event.axis)
            if name:
                pad.axis(name, max(-1.0, min(1.0, event.value / 32767)))
            return True
        if t == _const("CONTROLLERBUTTONDOWN"):
            name = self.buttons.get(event.button)
            if name:
                pad.button(name)
            return True
        if t == _const("CONTROLLERBUTTONUP"):
            name = self.buttons.get(event.button)
            if name:
                pad.button_up(name)
            return True
        if t == _const("CONTROLLERDEVICEADDED"):
            if self.ok:
                self._open(event.device_index)
            return True
        if t == _const("CONTROLLERDEVICEREMOVED"):
            self.pads.pop(getattr(event, "instance_id", None), None)
            pad.release_all()
            return True
        return False


_shared = None


def shared() -> Controllers:
    """The one set of controllers every screen uses (opened once, and again after a
    pygame.quit() shut SDL's controller subsystem: the launcher's, before a game)."""
    global _shared
    stale = (_shared is not None and _shared.ok and _sdl_controller is not None
             and not _sdl_controller.get_init())
    if _shared is None or stale:
        _shared = Controllers()
    return _shared


class MenuPad:
    """For screens that take keys (main menu, character creation, title):
    the pad's events in, key names out (see gamepad.menu_keys)."""

    def __init__(self):
        import gamepad
        self.controllers = shared()
        self.pad = gamepad.Pad()

    def handle(self, event) -> bool:
        return self.controllers.handle(event, self.pad)

    def keys(self, dt: int) -> list[str]:
        import gamepad
        return gamepad.menu_keys(self.pad.tick(dt))

