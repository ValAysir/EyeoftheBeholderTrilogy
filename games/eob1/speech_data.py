"""(our addition, the user's lines) What EOB1's party says, and where (speech.py). x, y as the automap's squares."""
from speech import CLERIC, DWARF, MAGE, Line

NORTH, EAST, SOUTH, WEST = 0, 1, 2, 3
BONES = 33                          # item type
# Level 1's four hidden buttons (the outlined brick, wall 60), by the square in front of each. The level's script gives
# its experience for the first one pressed (level flag 5): then the party knows about them.
_BUTTONS_1 = ((23, 12), (15, 19), (9, 21), (8, 23))
STONE, EGG, HEALING_POTION, KEY = 37, 49, 6, 38       # item types (STONE: the portal stones; value 4 the dagger)
_MUSEUM = tuple((x, y) for x in range(8, 14) for y in range(19, 23))
_DWARF_CAMP = tuple((x, y) for x in range(17, 20) for y in range(6, 15))

LINES = (
    Line("1-start", 1, "Someone doesn't want us to leave. There's only one way to go now.", start=True),
    Line("1-bones", 1, "Bones? Let's take them with us. A resurrection spell may be able to help them.", near_item=(BONES, (14, 14)), ability="wisdom", least=15),
    # the level's special quest: the niche in (12, 24), done with global flag 1
    Line("1-secret", 1, "Maybe we could try putting something else in here?", at=((12, 25, NORTH),), unless_global=(1,)),

    # -- level 2
    Line("2-turned", 2, "Something is toying with our sense of direction.", happened="turned",
         ability="dexterity", least=15),
    Line("2-death", 2, "Death Section? I don't like the sound of that.", happened="read:death section.",
         ability="strength", most=12),
    Line("2-dagger", 2, "A dagger? No, this looks like a catalyst for some kind of magic. Let's hold on to it.",
         near_item=(STONE, (13, 21), 4), cls=MAGE),

    # -- level 3: the room of still figures (they wake: level flags 4 and 5), and the idols' eyes (flag 19: all four in;
    # the special quest, global flag 3, is taking them out again)
    Line("3-museum", 3, "Careful, they don't look dead...", at=_MUSEUM, unless_flag=(4, 5)),
    Line("3-eyes", 3, "I wonder what happens if we take the eyes back out?",
         at=((6, 5, EAST), (11, 6, SOUTH), (5, 10, NORTH), (10, 11, WEST)), flag=19, unless_global=(3,)),

    # -- level 4 (Neutralize Poison is a 4th level spell: a cleric of the 7th level's)
    Line("4-spiders", 4, "I can hear spiders. Careful, I can't neutralise poison yet, but I can probably slow it.",
         cls=CLERIC, below=7),

    # -- level 5 (the runes of passage: wall 67, all on this level; Armun met: global 15; the dwarves hostile: 18)
    Line("5-rune", 5, "It's a rune of passage written by my people. We should be able to go through.",
         wall_ahead=67, race=DWARF),
    Line("5-kin", 5, "Ah, good to see so many of my kin, even if they are in a bad way.", at=_DWARF_CAMP, if_global=15,
         unless_global=(18,), race=DWARF),
    Line("5-hostile", 5, "I'm guessing they won't accept that it was a misunderstanding?", happened="global:18", race=DWARF),

    # -- level 6
    Line("6-nest", 6, "A nest? Seems like a good place to leave the eggs we keep finding.",
         at=((13, 16, SOUTH), (13, 17)), clear=(13, 17), have=EGG, unless_global=(6,)),
    Line("6-wand", 6, "The Wand of Silvias, eh? We'll have to see if we can find that if we're going to face a Beholder.",
         happened="global:24"),

    # -- level 7 (the drow hostile: global 27, however it came about)
    Line("7-hostile", 7, "That's it, they'll show us no quarter now.", happened="global:27"),

    # -- level 11: the lever room (what Shindia tells if she's heard out: the journal's "potion_told")
    Line("11-place", 11, "This must be the place Shindia mentioned. The healing potion is nearby.",
         at=((23, 9), (23, 15), (23, 16)) + tuple((24, y) for y in range(9, 17)), fact="potion_told",
         lies=(HEALING_POTION, (24, 17))),
    Line("11-levers", 11, "There's something different about the second and seventh levers. Let's try putting a scroll in "
                          "the box over there.", at=((24, 15), (24, 16)), unless_global=(11,), ability="intelligence", least=18),
    Line("11-potion", 11, "This is what King Teirgoh needs. Let's get back to the dwarves.", have=HEALING_POTION,
         unless_global=(20,)),

    # -- level 12: the three pedestals (the outer two steal; the skull key is on the middle one), Xanathar's door
    Line("12-pedestals", 12, "Those pedestals are cursed... and worthless. Let's avoid them, just grab the middle one.",
         at=tuple((x, y) for x in (6, 8) for y in range(14, 19)) + ((7, 14), (7, 18)), lies=(KEY, (7, 16)),
         ability="intelligence", least=17),
    Line("12-boss", 12, "I have a bad feeling about this one...",
         at=tuple((x, y) for x in (24, 25, 26) for y in (6, 7, 8)), unless_global=(12, 25)),
)
