"""The launcher's layout, focus and input (no window)."""
from _env import SRC, DATA, OUT, DATA2
import sys; sys.path.insert(0, SRC)
import games, launcher, launcher_layout as LL
from camp import Event

fails = 0
def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL"), label, got, "" if ok else f"(wanted {want!r})")

def key(ui, k): return ui.send(Event("key", key=k))
def item(ui, kind, k):
    return next(i for i, it in enumerate(ui.items()) if it.kind == kind and it.key == k)
def cur(ui): return ui.items()[ui.focus]
def centre(it): x, y, w, h = it.rect; return x + w // 2, y + h // 2

def make(game="eob1", **kw):
    games.select(game)
    d = {"eob1": DATA, "eob2": DATA2}[game]
    cfg = {"game": game, "data_dirs": {"eob1": DATA, **({"eob2": DATA2} if DATA2 else {})}, "data_dir": DATA,
           "start": "intro", "sound": "adlib", "start_level": "start"}
    return launcher.Launcher(cfg, (2560, 1440), [(1920, 1080), (1280, 720)],
                             **dict(dict(amiga_ok=False, latest=None, original_ok=False), **kw))

ui = make()
expect("focus starts on the chosen game's card", (cur(ui).kind, cur(ui).key), ("card", "eob1"))
expect("three cards", [i.key for i in ui.items() if i.kind == "card"], list(games.REGISTRY))
key(ui, "right"); expect("right on a card chooses the next game", (ui.cfg["game"], cur(ui).key), ("eob2", "eob2"))
key(ui, "left"); expect("left goes back", ui.cfg["game"], "eob1")
key(ui, "down"); expect("down: card -> first option", (cur(ui).kind, cur(ui).key), ("option", "start"))
for _ in range(4): key(ui, "down")
expect("... Movies", cur(ui).key, "movies")
key(ui, "down"); expect("... then the Display page link", (cur(ui).kind, cur(ui).key), ("page", "display"))
key(ui, "down"); key(ui, "down"); expect("... Files", cur(ui).kind, "files")
key(ui, "down"); expect("... Play", cur(ui).kind, "play")
key(ui, "right"); expect("right on Play -> Quit", cur(ui).kind, "quit")
key(ui, "down"); expect("down from the end wraps to the card", cur(ui).kind, "card")
key(ui, "up"); expect("up from a card wraps to the last stop", cur(ui).kind, "quit")

ui = make(); key(ui, "down"); key(ui, "enter")                # on Start, opened
expect("enter opens the dropdown at the current value", (ui.dropdown.key, ui.dropdown.index), ("start", 0))
key(ui, "down"); expect("down moves in the list", ui.dropdown.index, 1)
expect("enter chooses it", (key(ui, "enter"), ui.cfg["start"], ui.dropdown), (None, "title", None))
key(ui, "enter"); key(ui, "esc")
expect("esc closes only the dropdown", (ui.dropdown, ui.cfg["start"]), (None, "title"))
expect("... a second esc quits", key(ui, "esc"), "quit")
ui = make(); key(ui, "down"); key(ui, "right")
expect("right on a closed option steps it", ui.cfg["start"], "title")
ui = make(); key(ui, "down"); key(ui, "enter")
for _ in range(3): key(ui, "down")
expect("unavailable entries are skipped", [ui.dropdown.index], [5])   # Continue and Original save skipped
key(ui, "enter"); expect("... Straight in chosen", ui.cfg["start"], "quick")
ui = make()
it = [i for i in ui.items() if i.kind == "option" and i.key == "start"][0]
ui.focus = ui.items().index(it); key(ui, "enter")
ch = [i for i in ui.items() if i.kind == "choice"]
expect("a list gives choice rects", len(ch) > 0 and all(i.rect[2] > 0 for i in ch), True)
expect("a disabled choice carries its reason", [bool(i.disabled) for i in ch][3:5], [True, True])
x, y = centre(ch[3]); ui.send(Event("click", x, y))
expect("click on a disabled choice: stays open, unchanged", (ui.dropdown is not None, ui.cfg["start"]), (True, "intro"))
expect("... and says why", bool(ui.message), True)
x, y = centre(ch[2]); ui.send(Event("click", x, y))
expect("a pick clears the reason", ui.message, "")
expect("click on a choice picks it", (ui.cfg["start"], ui.dropdown), ("menu", None))
ui.focus = ui.items().index([i for i in ui.items() if i.key == "start"][0]); key(ui, "enter")
ui.send(Event("click", 5, 5)); expect("click outside closes without change", (ui.dropdown, ui.cfg["start"]), (None, "menu"))
key(ui, "enter"); ui.send(Event("rclick", 5, 5)); expect("right-click closes", ui.dropdown, None)

ui = make(); ui.focus = item(ui, "page", "display"); key(ui, "enter")
expect("the Display page opens", ui.page, "display")
expect("... options on it", [i.key for i in ui.items() if i.kind == "option"][:2], ["fullscreen", "size"])
expect("... Back and Play there", [i.kind for i in ui.items()][-2:], ["back", "play"])
key(ui, "esc"); expect("esc returns to the front page", (ui.page, cur(ui).key), ("front", "display"))
ui.focus = item(ui, "page", "advanced"); key(ui, "enter"); ui.send(Event("rclick", 5, 5))
expect("right-click goes back from a page", ui.page, "front")

# a long list scrolls and keeps the value in view
ui = make(); ui.cfg["start_level"] = 5
ui.page = "advanced"; ui.focus = item(ui, "option", "start_level"); key(ui, "enter")
d = ui.dropdown
expect("start level: 5 in view", d.top <= d.index < d.top + LL.VISIBLE, True)
expect("... visible rows are capped", len([i for i in ui.items() if i.kind == "choice"]), LL.VISIBLE)
t = d.top; ui.send(Event("wheel", 700, 300, key="down")); expect("wheel scrolls the list", ui.dropdown.top, t + 1)
for _ in range(40): ui.send(Event("wheel", 700, 300, key="down"))
n = len(ui.all_choices("start_level"))
expect("... within bounds", ui.dropdown.top, n - LL.VISIBLE)
for _ in range(40): ui.send(Event("wheel", 700, 300, key="up"))
expect("... and back to the top", ui.dropdown.top, 0)

# buttons, play and quit
ui = make(); expect("enter on a card plays", key(ui, "enter"), "play")
ui = make(); ui.focus = item(ui, "play", "play"); expect("enter on Play plays", key(ui, "enter"), "play")
ui = make(); expect("the pad's play key plays from anywhere", (key(ui, "down"), key(ui, "play")), (None, "play"))
ui = make(); ui.focus = item(ui, "quit", "quit"); expect("Quit quits", key(ui, "enter"), "quit")
ui = make(); ui.focus = item(ui, "files", "files"); expect("Files browses", key(ui, "enter"), "browse")
ui = make(); expect("back (pad B) never quits", key(ui, "back"), None)
ui = make(); ui.focus = item(ui, "page", "display"); key(ui, "enter"); key(ui, "back")
expect("back (pad B) leaves a page", ui.page, "front")

# the mouse uses the same layout
ui = make(); o = [i for i in ui.items() if i.key == "sound"][0]
x, y = centre(o); ui.send(Event("move", x, y))
expect("hover focuses", cur(ui).key, "sound")
ui.send(Event("click", x, y)); expect("click on a 2-choice option toggles it", ui.cfg["sound"], "off")
ui.send(Event("wheel", x, y, key="up")); expect("the wheel over an option steps it", ui.cfg["sound"], "adlib")
x, y = centre([i for i in ui.items() if i.kind == "card" and i.key == "eob2"][0])
ui.send(Event("click", x, y)); expect("click on a card chooses that game", ui.cfg["game"], "eob2")
ui = make(); x, y = centre([i for i in ui.items() if i.kind == "play"][0])
expect("click Play plays", ui.send(Event("click", x, y)), "play")

if DATA2:
    ui = make("eob2"); ui.page = "advanced"; ui.focus = item(ui, "option", "start_level")
    key(ui, "enter"); expect("EOB2's 17 levels scroll", len(ui.all_choices("start_level")), 1 + games.current().num_levels)
    expect("... only VISIBLE rows drawn", len([i for i in ui.items() if i.kind == "choice"]), LL.VISIBLE)
games.select("eob1")
print(f"{fails} failed")
sys.exit(1 if fails else 0)
