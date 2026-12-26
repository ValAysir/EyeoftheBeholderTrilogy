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


"""(EOB3 step E3-2) aesop.events: AESOP's event queue and notify list (EVENT.C), and the
window table with mouse regions and the host's input (INTRFACE.C), with a recording
stand-in for the object system. Needs no game data."""
from _env import SRC  # (paths: see _env.py)
import sys

sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got if ok or len(repr(got)) < 300 else repr(got)[:300],
          "" if ok else f"(wanted {want!r})"[:400])


from aesop.events import (EventSystem, SYS_TIMER, SYS_MOUSEMOVE, SYS_ENTER_REGION, SYS_LEAVE_REGION,
                          SYS_LEFT_CLICK, SYS_LEFT_CLICK_REGION, SYS_CLICK, SYS_KEYDOWN)


class Objects:
    def __init__(self):
        self.sent = []

    def send(self, obj, msg, args):
        self.sent.append((obj, msg, list(args)))
        return 0


objs = Objects()
ev = EventSystem(objs)
sent = objs.sent

# a key: the message goes to the object with (parameter, owner)
ev.notify(7, 300, SYS_KEYDOWN, -1)
ev.key_down(27)
expect("queued", ev.peek_event(), True)
ev.dispatch_event()
expect("key to object", sent, [(7, 300, [27, 0])])
expect("queue empty", ev.peek_event(), False)

# windows: 0 and 1 are the whole screen; new ones from 2
expect("pages", (ev.window(0), ev.window(1)), ((0, 0, 319, 199), (0, 0, 319, 199)))
h = ev.assign_window(3, 10, 10, 50, 30)
expect("handle", h, 2)
ev.notify(3, 301, SYS_LEFT_CLICK_REGION, h)
sent.clear()
ev.mouse_move(20, 20)
ev.mouse_button(True, False)
ev.drain_event_queue()
expect("region click", (3, 301, [h, -1]) in sent, True)
ev.mouse_button(False, False)
ev.drain_event_queue()

sent.clear()                                                         # Review Focus 1
ev.mouse_move(200, 150)
ev.mouse_button(True, False)
ev.drain_event_queue()
expect("outside: no region event", [s for s in sent if s[1] == 301], [])
ev.mouse_button(False, False)

# enter / leave
ev.notify(3, 302, SYS_ENTER_REGION, h)
ev.notify(3, 303, SYS_LEAVE_REGION, h)
ev.drain_event_queue()
sent.clear()
ev.mouse_move(15, 15)
ev.mouse_move(16, 16)                                                # still inside: one enter
ev.drain_event_queue()
expect("enter once", [s[1] for s in sent].count(302), 1)
sent.clear()
ev.mouse_move(100, 100)
ev.drain_event_queue()
expect("leave", [s[1] for s in sent].count(303), 1)

# moves coalesce into one pending event: (y << 16) | x
ev.notify(4, 304, SYS_MOUSEMOVE, -1)
sent.clear()
ev.mouse_move(1, 2)
ev.mouse_move(3, 4)
ev.drain_event_queue()
expect("one move", [s for s in sent if s[1] == 304], [(4, 304, [(4 << 16) | 3, -1])])
expect("pointer", ev.pointer(), (3, 4))

# application events match their parameter; cancel stops them
ev.notify(9, 305, 40, 5)
sent.clear()
ev.post_event(0, 40, 5)
ev.post_event(0, 40, 6)
ev.drain_event_queue()
expect("param match", [s for s in sent if s[1] == 305], [(9, 305, [5, 0])])
ev.cancel(9, 305, 40, 5)
sent.clear()
ev.post_event(0, 40, 5)
ev.drain_event_queue()
expect("cancelled", sent, [])

# system events wait behind pending application events
ev.notify(9, 306, 41, -1)
sent.clear()
ev.key_down(13)
ev.post_event(0, 41, 1)
ev.dispatch_event()                                                  # the key is deferred
ev.dispatch_event()                                                  # the app event
ev.dispatch_event()                                                  # then the key
expect("app first", [s[1] for s in sent], [306, 300])

# timers: a request matches once the heartbeat reaches it
ev.notify(5, 307, SYS_TIMER, 3)
sent.clear()
ev.timer_tick(100)                                                   # base: heartbeat 0
ev.drain_event_queue()
ev.timer_tick(101); ev.drain_event_queue()
ev.timer_tick(103); ev.drain_event_queue()
expect("timer at 3", [s[2][0] for s in sent if s[1] == 307], [3])

# flush_input_events drops queued input
ev.key_down(65)
ev.mouse_move(5, 5)
ev.flush_input_events()
expect("flushed (slots left empty, as EVENT.C)", ev.pending(), 0)

# getkey's helpers
ev.key_down(66)
expect("find key", ev.find_event(SYS_KEYDOWN, -1) >= 0, True)
ev.remove_event(SYS_KEYDOWN, -1, -1)
expect("removed", ev.find_event(SYS_KEYDOWN, -1), -1)

# windows: edges, release, release by owner, cancel by entity
ev.set_edge(h, "r", 70)
expect("edge", ev.window(h), (10, 10, 70, 30))
ev.release_window(h)
expect("released", ev.window(h), None)
a, b = ev.assign_window(8, 0, 0, 1, 1), ev.assign_window(8, 0, 0, 1, 1)
ev.release_owned_windows(8)
expect("owned released", (ev.window(a), ev.window(b)), (None, None))
ev.notify(12, 308, 42, -1)
ev.cancel_entity_requests(12)
sent.clear()
ev.post_event(0, 42, 0)
ev.drain_event_queue()
expect("entity cancelled", sent, [])
expect("release page 0 refused", (ev.release_window(0), ev.window(0)), (None, (0, 0, 319, 199)))

# Review fix: event types outside 0-255 are dropped, never an IndexError in dispatch
for bad in (300, -1, 1 << 20):
    try:
        ev.post_event(0, bad, 0)
        ev.send_event(0, bad, 0)
        ev.drain_event_queue()
        expect(f"bad type {bad}", ev.dropped >= 1, True)
    except Exception as e:                       # noqa: BLE001
        expect(f"bad type {bad}", type(e).__name__, "no exception")

# Review fix: only a timer pending isn't "busy" (the host may sleep, e.g. inside getkey)
ev.drain_event_queue()
ev.timer_tick(500)
expect("timer only: idle", ev.busy(), False)
ev.key_down(1)
expect("a key: busy", ev.busy(), True)
ev.drain_event_queue()

print("FAILED:", fails) if fails else print("all ok")
sys.exit(1 if fails else 0)
