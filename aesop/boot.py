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
aesop.boot - starts an AESOP game the way the original does: the "start"
object at slot 0, sent "create". start reads its boot mode from DOS memory
cell 1264 (peekmem): "INTR" shows the title menu (EOB3 step E3-1).

    r = boot(res)                      # with stand-in built-ins (aesop.stub)
    r.calls, r.ops, r.stopped_by
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from aesop.objects import ObjectSystem
from aesop.stub import StubRuntime
from aesop.vm import Interpreter, OpBudget

MODE_INTR = 0x494E5452        # 'I' 'N' 'T' 'R' read as a little-endian long: the title menu
MODE_CINE = 0x43494E45        # straight into the game from the save
MODE_CHGN = 0x4348474E        # the party from CHARGEN/CREATE.SAV
BOOT_MODE_CELL = 1264


@dataclass
class BootResult:
    ops: int
    seconds: float
    calls: list
    objects: int
    stopped_by: str                     # "end", "budget" or "error: ..."
    unknown: set = field(default_factory=set)
    menu_class: str | None = None       # the class of object 1 (the first one start makes)


def boot(res, mode: int = MODE_INTR, max_ops: int | None = 2_000_000, runtime=None,
         runtime_factory=None) -> BootResult:
    """runtime_factory(objects, vm) -> runtime: for a runtime that needs the object system
    (aesop.runtime.Runtime); its peekmem cell 1264 is given the boot mode."""
    if runtime is None and runtime_factory is None:
        runtime = StubRuntime({BOOT_MODE_CELL: mode})
    vm = Interpreter(None, runtime, max_ops=max_ops)
    objects = ObjectSystem(res, vm)
    if runtime_factory is not None:
        runtime = vm.runtime = runtime_factory(objects, vm)
        if hasattr(runtime, "mem"):
            runtime.mem[BOOT_MODE_CELL] = mode
    t0 = time.perf_counter()
    try:
        objects.create_program(0, "start")
        stopped = "end"
    except OpBudget:
        stopped = "budget"
    except Exception as err:                    # noqa: BLE001 (reported, not hidden)
        stopped = f"error: {type(err).__name__}: {err}"
    seconds = time.perf_counter() - t0
    return BootResult(vm.ops, seconds, list(getattr(runtime, "calls", [])), objects.live(), stopped,
                      set(getattr(runtime, "unknown", set())), objects.class_of(1))
