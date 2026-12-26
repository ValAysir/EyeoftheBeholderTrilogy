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
aesop.events - AESOP's event queue and notify list (EVENT.C), and the window
table with its mouse regions (INTRFACE.C), for EOB3 (step E3-2). Ported from
Thirdeye vm/events.cpp (github.com/psi29a/thirdeye, GPLv3), itself a close port
of John Miles' EVENT.C.

Objects ask for messages with notify(object, message, event type, parameter);
the host's input and the scripts' post_event() queue events; dispatch_event()
takes one and SENDs (parameter, owner) to every object whose request matches
(-1 matches anything, SYS_TIMER matches once the heartbeat reaches it, else
equal). System events (0-31) wait behind pending application events (32-255).
The *_REGION events carry a window handle: they go to requests whose window
holds the pointer.
"""
from __future__ import annotations

SYS_FREE, SYS_TIMER, SYS_MOUSEMOVE, SYS_ENTER_REGION, SYS_LEAVE_REGION = 0, 1, 2, 3, 4
SYS_LEFT_CLICK, SYS_LEFT_RELEASE, SYS_RIGHT_CLICK, SYS_RIGHT_RELEASE = 5, 6, 7, 8
SYS_CLICK, SYS_RELEASE = 9, 10
SYS_LEFT_CLICK_REGION, SYS_LEFT_RELEASE_REGION = 11, 12
SYS_RIGHT_CLICK_REGION, SYS_RIGHT_RELEASE_REGION = 13, 14
SYS_CLICK_REGION, SYS_RELEASE_REGION = 15, 16
SYS_KEYDOWN = 17
FIRST_INPUT_EVENT, LAST_INPUT_EVENT = 2, 17
FIRST_SYS_EVENT, LAST_SYS_EVENT = 0, 31
FIRST_APP_EVENT, LAST_APP_EVENT = 32, 255
NUM_EVTYPES = 256

NR_LSIZE = 768            # notify requests
EV_QSIZE = 128            # the event queue (circular)
NSX_TYPE, NSX_IN_REGION, NSX_OUT_REGION = 0x00FF, 0x100, 0x200
MAX_WINDOWS = 256
NUM_ENTITIES = 2000       # objects below this are entities (cancel_entity_requests(-1))
SCREEN = (0, 0, 319, 199)


def match(event_type: int, event_param: int, test_param: int) -> bool:
    if event_type == SYS_FREE:
        return False
    if test_param == -1:
        return True
    if event_type == SYS_TIMER:
        return event_param >= test_param
    return event_param == test_param


class _Req:
    __slots__ = ("next", "prev", "client", "message", "parameter", "status")

    def __init__(self, i: int) -> None:
        self.next, self.prev = i + 1, i - 1
        self.client, self.message, self.parameter, self.status = -1, 0, 0, 0


class _Win:
    __slots__ = ("x0", "y0", "x1", "y1", "owner")

    def __init__(self, x0, y0, x1, y1, owner) -> None:
        self.x0, self.y0, self.x1, self.y1, self.owner = x0, y0, x1, y1, owner


class EventSystem:
    def __init__(self, objects) -> None:
        self.objects = objects
        self.reset()

    def reset(self) -> None:
        self.q_type = [SYS_FREE] * EV_QSIZE
        self.q_owner = [0] * EV_QSIZE
        self.q_param = [0] * EV_QSIZE
        self.head = self.tail = 0
        self.first = [-1] * NUM_EVTYPES
        self.first[SYS_FREE] = 0
        self.nr = [_Req(i) for i in range(NR_LSIZE)]
        self.nr[-1].next = -1
        self.current_type = SYS_FREE
        self.windows: list[_Win | None] = [None] * MAX_WINDOWS
        self.windows[0] = _Win(*SCREEN, -1)
        self.windows[1] = _Win(*SCREEN, -1)
        self.px = self.py = 0
        self.last_left = self.last_right = False
        self.timer_base = None
        self.last_beat = None
        self.dropped = 0                     # events of a type outside 0-255, refused

    # ---- the notify list ----
    def _append_to(self, event: int, i: int) -> None:
        nxt = self.first[event]
        r = self.nr[i]
        r.next = -1
        if nxt == -1:
            self.first[event] = i
            r.prev = -1
            return
        cur = nxt
        while nxt != -1:
            cur = nxt
            nxt = self.nr[cur].next
        self.nr[cur].next = i
        r.prev = cur

    def _unlink(self, event: int, cur: int) -> None:
        r = self.nr[cur]
        nxt, prev = r.next, r.prev
        r.client = -1
        r.status = (r.status & ~NSX_TYPE) | SYS_FREE
        if nxt != -1:
            self.nr[nxt].prev = prev
        if prev != -1:
            self.nr[prev].next = nxt
        else:
            self.first[event] = nxt
        self._append_to(SYS_FREE, cur)

    def notify(self, client: int, message: int, event: int, parameter: int) -> None:
        if not 0 <= event < NUM_EVTYPES:
            return
        i = self.first[SYS_FREE]
        if i == -1:
            return                                   # full: the original abend()s
        r = self.nr[i]
        self.first[SYS_FREE] = r.next
        if r.next != -1:
            self.nr[r.next].prev = -1
        r.client, r.message, r.parameter = client, message & 0xFFFFFFFF, parameter
        r.status = event
        self._append_to(event, i)

    def cancel(self, client: int, message: int, event: int, parameter: int) -> None:
        events = range(1, NUM_EVTYPES) if event == -1 else (event,)
        any_msg = (message & 0xFFFFFFFF) == 0xFFFFFFFF
        for ev in events:
            if not 0 <= ev < NUM_EVTYPES:
                continue
            nxt = self.first[ev]
            while nxt != -1:
                cur = nxt
                r = self.nr[cur]
                nxt = r.next
                if r.client != client:
                    continue
                if not any_msg and (message & 0xFFFFFFFF) != r.message:
                    continue
                if not match(ev, r.parameter, parameter):
                    continue
                self._unlink(ev, cur)

    def cancel_entity_requests(self, client: int) -> None:
        for ev in range(1, NUM_EVTYPES):
            nxt = self.first[ev]
            while nxt != -1:
                cur = nxt
                r = self.nr[cur]
                nxt = r.next
                if client == -1:
                    if r.client == -1 or r.client >= NUM_ENTITIES:
                        continue
                elif r.client != client:
                    continue
                self._unlink(ev, cur)

    # ---- the queue ----
    def _add(self, typ: int, param: int, owner: int) -> None:
        if not 0 <= typ < NUM_EVTYPES:
            self.dropped += 1                # bad data: EVENT.C would index past its tables
            return
        h = self.head
        self.q_type[h], self.q_param[h], self.q_owner[h] = typ, param, owner
        self.head = (h + 1) % EV_QSIZE
        if self.head == self.tail:
            self.tail = (self.tail + 1) % EV_QSIZE

    def find_event(self, typ: int, parameter: int) -> int:
        t = self.tail
        while t != self.head:
            if self.q_type[t] == typ and match(typ, self.q_param[t], parameter):
                return t
            t = (t + 1) % EV_QSIZE
        return -1

    def remove_event(self, typ: int, parameter: int, owner: int) -> None:
        for t in range(EV_QSIZE):
            if owner != -1 and self.q_owner[t] != owner:
                continue
            if typ != -1 and self.q_type[t] != typ:
                continue
            if not match(self.q_type[t], self.q_param[t], parameter):
                continue
            self.q_type[t] = SYS_FREE

    def _scan(self, first: int, last: int) -> int:
        t = self.tail
        while t != self.head:
            if first <= self.q_type[t] <= last:
                return t
            t = (t + 1) % EV_QSIZE
        return -1

    def peek_event(self) -> bool:
        return self.tail != self.head

    def busy(self) -> bool:
        """Anything queued but the heartbeat? (The host sleeps when not: getkey's wait.)"""
        t = self.tail
        while t != self.head:
            if self.q_type[t] not in (SYS_FREE, SYS_TIMER):
                return True
            t = (t + 1) % EV_QSIZE
        return False

    def pending(self) -> int:
        n, t = 0, self.tail
        while t != self.head:
            n += self.q_type[t] != SYS_FREE
            t = (t + 1) % EV_QSIZE
        return n

    def dispatch_event(self) -> None:
        if self.tail == self.head:
            return
        t = self.tail
        self.tail = (t + 1) % EV_QSIZE
        typ, par, own = self.q_type[t], self.q_param[t], self.q_owner[t]
        if typ == SYS_FREE:
            return
        if FIRST_SYS_EVENT <= typ <= LAST_SYS_EVENT and self._scan(FIRST_APP_EVENT, LAST_APP_EVENT) != -1:
            self._add(typ, par, own)                 # wait behind the application events
            return
        self.current_type = typ
        nxt = self.first[typ]
        while nxt != -1:
            r = self.nr[nxt]
            nxt = r.next
            if (r.status & NSX_TYPE) != typ or r.client == -1 or typ != self.current_type:
                break
            if match(typ, par, r.parameter):
                self.objects.send(r.client, r.message, [par, own])

    def drain_event_queue(self) -> None:
        while self.tail != self.head:
            self.dispatch_event()

    def post_event(self, owner: int, event: int, parameter: int) -> None:
        self._add(event, parameter, owner)

    def send_event(self, owner: int, event: int, parameter: int) -> None:
        self._add(event, parameter, owner)
        self.drain_event_queue()

    def flush_event_queue(self, owner: int, event: int, parameter: int) -> None:
        self.remove_event(event, parameter, owner)

    def flush_input_events(self) -> None:
        for i in range(FIRST_INPUT_EVENT, LAST_INPUT_EVENT + 1):
            self.remove_event(i, -1, -1)
        if FIRST_INPUT_EVENT <= self.current_type <= LAST_INPUT_EVENT:
            self.current_type = SYS_FREE

    # ---- windows ----
    def assign_window(self, owner: int, x1: int, y1: int, x2: int, y2: int) -> int:
        for i in range(2, MAX_WINDOWS):
            if self.windows[i] is None:
                self.windows[i] = _Win(x1, y1, x2, y2, owner)
                return i
        return -1

    def release_window(self, handle: int) -> None:
        if 2 <= handle < MAX_WINDOWS:
            self.windows[handle] = None

    def release_owned_windows(self, owner: int) -> None:
        for i in range(2, MAX_WINDOWS):
            w = self.windows[i]
            if w is not None and w.owner == owner:
                self.windows[i] = None

    def window(self, handle: int):
        if not 0 <= handle < MAX_WINDOWS:
            return None
        w = self.windows[handle]
        return None if w is None else (w.x0, w.y0, w.x1, w.y1)

    def live_regions(self) -> list[tuple[int, int, int, int]]:
        """(E3-8a) The windows some request listens to with a click in them (left, right or
        either: events 11, 13, 15) right now - each rectangle once, top to bottom."""
        out = set()
        for typ in (SYS_LEFT_CLICK_REGION, SYS_RIGHT_CLICK_REGION, SYS_CLICK_REGION):
            i = self.first[typ]
            while i != -1:
                r = self.nr[i]
                w = self.window(r.parameter)
                if w is not None and w[0] >= 0:
                    out.add(w)
                i = r.next
        return sorted(out, key=lambda w: (w[1], w[0], w[3], w[2]))

    def set_edge(self, handle: int, which: str, value: int) -> None:
        w = self.windows[handle] if 0 <= handle < MAX_WINDOWS else None
        if w is None:
            return
        if which == "l":
            w.x0 = value
        elif which == "t":
            w.y0 = value
        elif which == "r":
            w.x1 = value
        elif which == "b":
            w.y1 = value

    def mouse_in_window(self, handle: int) -> bool:
        w = self.windows[handle] if 0 <= handle < MAX_WINDOWS else None
        return w is not None and w.x0 <= self.px <= w.x1 and w.y0 <= self.py <= w.y1

    def live_windows(self) -> int:
        return sum(w is not None for w in self.windows)

    # ---- input from the host ----
    def pointer(self) -> tuple[int, int]:
        return self.px, self.py

    def _region_events(self, typ: int) -> None:
        nxt = self.first[typ]
        while nxt != -1:
            r = self.nr[nxt]
            nxt = r.next
            if self.mouse_in_window(r.parameter):
                self._add(typ, r.parameter, -1)

    def mouse_move(self, x: int, y: int) -> None:
        self.px, self.py = x, y
        param = ((y & 0xFFFF) << 16 | (x & 0xFFFF))
        if param & 0x80000000:
            param -= 1 << 32
        t = self.find_event(SYS_MOUSEMOVE, -1)
        if t == -1:
            self._add(SYS_MOUSEMOVE, param, -1)
        else:
            self.q_param[t] = param
        nxt = self.first[SYS_ENTER_REGION]
        while nxt != -1:
            r = self.nr[nxt]
            nxt = r.next
            if self.mouse_in_window(r.parameter):
                if r.status & NSX_IN_REGION:
                    continue
                r.status |= NSX_IN_REGION
                self._add(SYS_ENTER_REGION, r.parameter, -1)
            else:
                r.status &= ~NSX_IN_REGION
        nxt = self.first[SYS_LEAVE_REGION]
        while nxt != -1:
            r = self.nr[nxt]
            nxt = r.next
            if not self.mouse_in_window(r.parameter):
                if not r.status & NSX_OUT_REGION:
                    continue
                r.status &= ~NSX_OUT_REGION
                self._add(SYS_LEAVE_REGION, r.parameter, -1)
            else:
                r.status |= NSX_OUT_REGION

    def mouse_button(self, left: bool, right: bool) -> None:
        if left != self.last_left:
            self._add(SYS_CLICK if left else SYS_RELEASE, 0, -1)
            self._add(SYS_LEFT_CLICK if left else SYS_LEFT_RELEASE, 0, -1)
            self._region_events(SYS_LEFT_CLICK_REGION if left else SYS_LEFT_RELEASE_REGION)
            self._region_events(SYS_CLICK_REGION if left else SYS_RELEASE_REGION)
            self.last_left = left
        if right != self.last_right:
            self._add(SYS_CLICK if right else SYS_RELEASE, 0, -1)
            self._add(SYS_RIGHT_CLICK if right else SYS_RIGHT_RELEASE, 0, -1)
            self._region_events(SYS_RIGHT_CLICK_REGION if right else SYS_RIGHT_RELEASE_REGION)
            self._region_events(SYS_CLICK_REGION if right else SYS_RELEASE_REGION)
            self.last_right = right

    def key_down(self, code: int) -> None:
        """A key (BIOS-style: ASCII, or scan code << 8 for arrows: up 0x4800, down 0x5000,
        left 0x4B00, right 0x4D00, home 0x4700, pgup 0x4900)."""
        self._add(SYS_KEYDOWN, code, 0)

    def timer_tick(self, heartbeat: int) -> None:
        """The heartbeat (ms >> 5 in Thirdeye): one SYS_TIMER event kept up to date,
        counted from the first beat of this program."""
        if heartbeat == self.last_beat:
            return
        self.last_beat = heartbeat
        if self.timer_base is None:
            self.timer_base = heartbeat
        beat = heartbeat - self.timer_base
        t = self.find_event(SYS_TIMER, -1)
        if t == -1:
            self._add(SYS_TIMER, beat, -1)
        else:
            self.q_param[t] = beat
