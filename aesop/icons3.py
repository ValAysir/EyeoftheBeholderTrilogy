"""(EOB3 step 111) EOB3's item icons that show the same thing as one of EOB1's or EOB2's, so
they borrow its hi-res picture (hires/eob1/items/icons/iconNNN, hires/eob2/...): EOB3's icon
number -> (game, that game's icon number). Found by comparing the pictures (each shape and
colour, shifted a pixel or two) and checked by eye; an icon EOB2 draws as EOB1's names EOB1's.
Recoloured variants (the blue sword, the gold blade, the coloured keys, the gems) and icons only
EOB3 has aren't here: they keep EOB3's look (or an EOB3 redraw, eob3/items/icons/NN)."""

LOOKALIKES = {
    0: ("eob1", 0), 1: ("eob1", 1), 2: ("eob1", 2), 3: ("eob1", 43), 4: ("eob2", 46), 5: ("eob1", 67),
    6: ("eob1", 45), 7: ("eob2", 105), 10: ("eob2", 70), 11: ("eob1", 3), 12: ("eob1", 4), 13: ("eob1", 5),
    14: ("eob1", 6), 15: ("eob1", 7), 16: ("eob1", 8), 17: ("eob1", 9), 19: ("eob1", 13), 23: ("eob2", 101),
    24: ("eob1", 10), 25: ("eob1", 11), 26: ("eob1", 16), 28: ("eob1", 12), 29: ("eob1", 15), 30: ("eob1", 14),
    31: ("eob1", 77), 32: ("eob1", 18), 33: ("eob1", 19), 34: ("eob1", 56), 35: ("eob1", 76), 36: ("eob1", 20),
    37: ("eob1", 75), 38: ("eob1", 71), 39: ("eob1", 21), 40: ("eob1", 72), 41: ("eob1", 25), 42: ("eob1", 74),
    43: ("eob1", 22), 44: ("eob1", 73), 45: ("eob1", 23), 46: ("eob2", 24), 49: ("eob1", 26), 50: ("eob1", 28),
    51: ("eob1", 29), 55: ("eob1", 30), 56: ("eob1", 31), 58: ("eob2", 17), 59: ("eob2", 94), 60: ("eob1", 32),
    61: ("eob2", 47), 62: ("eob1", 48), 63: ("eob2", 49), 64: ("eob2", 60), 65: ("eob2", 89), 73: ("eob2", 104),
    74: ("eob1", 33), 75: ("eob1", 34), 76: ("eob2", 66), 79: ("eob2", 110), 80: ("eob1", 38), 81: ("eob1", 39),
    87: ("eob1", 35), 88: ("eob1", 36), 89: ("eob1", 87), 90: ("eob1", 88), 91: ("eob1", 57), 92: ("eob1", 80),
    93: ("eob1", 81), 94: ("eob1", 80), 99: ("eob2", 40), 100: ("eob2", 41), 101: ("eob2", 42), 104: ("eob2", 63),
    107: ("eob2", 93), 108: ("eob2", 102), 109: ("eob2", 69), 115: ("eob1", 55), 120: ("eob1", 44), 123: ("eob2", 53),
    124: ("eob1", 85), 125: ("eob1", 86), 126: ("eob1", 83), 127: ("eob1", 82), 136: ("eob2", 108), 137: ("eob2", 109),
    140: ("eob1", 27), 144: ("eob2", 84), 148: ("eob1", 68), 150: ("eob1", 54), 151: ("eob2", 106), 152: ("eob1", 78),
    153: ("eob2", 100),
}


def key(index: int) -> str | None:
    """The borrowed picture's name for EOB3's icon `index` (e.g. "eob1/items/icons/icon001")."""
    got = LOOKALIKES.get(index)
    return f"{got[0]}/items/icons/icon{got[1]:03d}" if got else None
