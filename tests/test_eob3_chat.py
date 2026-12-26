"""(EOB3 step 106) EOB2's chat box for EOB3: a party member's line in the message strip
("<Name> says, \\"...\\"") shows over the bottom of the 3D view for 5 s with the speaker's
portrait, in the enhanced graphics (the user's ui/playfield/chat_box); still in the log."""
from _env import SRC, DATA3, OUT  # (paths: see _env.py)
import os
import shutil
import sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, SRC)
fails = 0


def expect(label, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + " " + label, got, "" if ok else f"(wanted {want!r})")


# --- the lines (EOB3's own, as printed: the name, then its string)
from aesop import chat3

NAMES = {0: "Mikeal", 1: "Pixie", 2: "Salina", 3: "Reeya"}
expect("says", chat3.said('Reeya says, "Our intrusion has angered the undead.  We must atone."', NAMES),
       (3, "Our intrusion has angered the undead.  We must atone."))
expect("says with a frown", chat3.said('Mikeal says with a disapproving frown, "Pray us cease this wanton mischief, forthwith!"',
                                       NAMES), (0, "Pray us cease this wanton mischief, forthwith!"))
expect("remarks", chat3.said('Pixie remarks, "A stout axe might well do the job."', NAMES),
       (1, "A stout axe might well do the job."))
expect("an unfinished line (no closing quote yet): not yet", chat3.said('Salina says, "Some of these trees', NAMES), None)
expect("a plain message: no", chat3.said("You hear the sound of grinding stone.", NAMES), None)
expect("a quote not after a party member's name: no", chat3.said('"You have chosen wisely," says the ancient sage.', NAMES),
       None)
expect("a name that only starts another word: no", chat3.said('Reeyabird says, "Hi."', NAMES), None)
# (review) the name after the quote - 5 of EOB3's 13 lines
expect("the name after: remarks <Name>", chat3.said('"That doesn\'t look very appetizing," remarks Pixie.', NAMES),
       (1, "That doesn't look very appetizing,"))
expect("... murmurs <Name> sadly, then more", chat3.said('"The fountain has been vandalized," murmurs Salina sadly.  '
                                                         '"Doubtless its holy waters once held power."', NAMES),
       (2, "The fountain has been vandalized, Doubtless its holy waters once held power."))
expect("... a quote then no party name: no", chat3.said('"You have chosen wisely," says the ancient sage.', NAMES), None)
NAMES2 = {0: "Sir Mikeal", 3: "Lady Reeya"}
expect("names with spaces, either way round", (chat3.said('Sir Mikeal says, "Hold."', NAMES2),
                                               chat3.said('"Too many," objects Lady Reeya.', NAMES2)),
       ((0, "Hold."), (3, "Too many,")))

if not DATA3:
    print("skip: EOB3_DATA not set")
    sys.exit(0)

# --- in play: the box over the view (a magenta picture), with the inventory open too; gone after 5 s
import paths
from PIL import Image
from aesop import host, party3

tmp = Path(OUT) / "eob3_chat_hires"
shutil.rmtree(tmp, ignore_errors=True)
(tmp / "ui" / "playfield").mkdir(parents=True)
Image.new("RGB", (868, 204), (255, 0, 255)).save(tmp / "ui" / "playfield" / "Chat_box.png")
paths.hires_dirs = lambda chosen=None, game_id="eob1": [tmp]

G = {}


def magenta(self):
    surf = self.canvas
    w, h = surf.get_size()
    return sum(1 for y in range(0, h, 7) for x in range(0, w, 7)
               if (lambda c: c[0] > 200 and c[1] < 60 and c[2] > 200)(tuple(surf.get_at((x, y)))))


def at_120(self):
    G["none"] = magenta(self)
    G["names"] = {p.box: p.name for p in party3.party(self.runtime)}
    who = G["names"][2]
    self._on_print((0, 177, 319, 199), f'\n{who} says, "Some of these trees don\'t look all that sturdy to me."')


def at_125(self):
    G["chat"] = self.chat[:2] if self.chat else None
    G["shown"] = magenta(self)
    G["log"] = self.messages.lines[-1:]


def at_140(self):
    self._pad_do([("click", 200, 25, "left")])      # (the inventory)


def at_145(self):
    self.chat = None                                  # (review) the same line again: shown again
    who = G["names"][2]
    self._on_print((0, 177, 319, 199), f'\n{who} says, "Some of these trees don\'t look all that sturdy to me."')
    G["again"] = self.chat is not None
    self._on_print((0, 177, 319, 199), "\nYou hear something.")
    self.chat = None
    self._on_print((0, 177, 319, 199), f'\n{who} says, "Some of these trees don\'t look all that sturdy to me."')
    G["again2"] = self.chat is not None


def at_150(self):
    G["inventory"] = magenta(self)


def at_300(self):
    G["later"] = (self.chat, magenta(self))


def at_160(self):
    self._pad_do([("click", 300, 188, "left")])      # (CAMP, from the inventory)


def at_200(self):
    G["camp"] = magenta(self)


HOOKS = {120: at_120, 125: at_125, 140: at_140, 145: at_145, 150: at_150, 160: at_160, 200: at_200, 300: at_300}
orig = host.Host._pad_tick


def tick(self, ms):
    orig(self, ms)
    hook = HOOKS.pop(self.frames, None)
    if hook:
        hook(self)


host.Host._pad_tick = tick
b = Path(OUT) / "eob3_chat"
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(310, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick",
         graphics="enhanced")
host.Host._pad_tick = orig

who = G["names"][2]
expect("before: no box", G.get("none"), 0)
expect("a party member's line: the chat (their box, the quote)", G.get("chat"),
       (2, "Some of these trees don't look all that sturdy to me."))
expect("... still in the message log", G.get("log"), [f'{who} says, "Some of these trees don\'t look all that sturdy to me."'])
expect("... the box drawn over the view", G.get("shown", 0) > 50, True)
expect("... still with the inventory open (it doesn't cover EOB3's view)", G.get("inventory", 0) > 50, True)
expect("(review) the same line again: shown again (straight after, and after another message)",
       (G.get("again"), G.get("again2")), (True, True))
expect("(review) camp opened from the inventory covers the view: no box", G.get("camp"), 0)
expect("... gone after 5 s", G.get("later"), (None, 0))

# --- (review) the inventory open before the first line: the speaker's face still shown
def inv_first(self):
    self._pad_do([("click", 200, 25, "left")])


def line_late(self):
    who = {p.box: p.name for p in party3.party(self.runtime)}[3]
    self._on_print((0, 177, 319, 199), f'\n{who} says, "Hold."')
    G["face"] = self._faces.get(3, (None,))[0] is not None


HOOKS = {130: inv_first, 160: line_late}
G.clear()
host.Host._pad_tick = tick
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(165, ("close",))], window=(640, 400), save_base=b, layout="original", start="quick",
         graphics="enhanced")
host.Host._pad_tick = orig
expect("(review) a line with the inventory open from the start: the face known", G.get("face"), True)

# --- the wide layout: over its view too
HOOKS = {120: at_120, 125: at_125}
G.clear()
host.Host._pad_tick = tick
shutil.rmtree(b, ignore_errors=True)
host.run(DATA3, input_script=[(130, ("close",))], window=(1280, 800), save_base=b, layout="wide", start="quick",
         graphics="enhanced")
host.Host._pad_tick = orig
expect("wide layout: the box drawn", (G.get("none"), G.get("shown", 0) > 50), (0, True))

print("all ok" if not fails else f"FAILS: {fails}")
sys.exit(1 if fails else 0)
