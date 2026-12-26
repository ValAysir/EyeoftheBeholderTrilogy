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
#
# Based on ScummVM's Kyra engine (engines/kyra/engine/chargen.cpp,
# gui/saveload_eob.cpp), also GPLv3.

"""(trilogy build) The shared face pool (the user's choice): one set of
character faces for every game.

  * 0-43: the faces of both games' CHARGENA.CPS (the same pictures).
  * 44-52: EOB1's nine NPCs, Anya to Keirgar. EOB2's CHARGENA.CPS holds them
    after its 44 (the original's party transfer turns an NPC's portrait -n
    into n + 43: loadGameState, slot -1); EOB1 has them in its own
    OUTTAKE.CPS. Their hi-res pictures are EOB1's NPC portraits'
    (portraits/npcs/npc_portraitN_<name>): one redrawn picture serves both.

An EOB1 save record can't hold 44-52 (its sheet is blank there, and a
negative portrait would be an NPC - -9 is Prince Keirgar to its scripts), so
it holds a stand-in face of the same sex; the extras keep the real one.

(EOB3 step E3-6) The pool grows to 0-68: 53-68 are EOB3's new faces (eob3_faces.py;
without an EOB3 folder, stand-ins). On offer in character creation: 0-43 and 53-68 -
EOB1's NPCs (44-52) and EOB3's 69-81 are locked out (the user's choice), and any face
goes with any character (no sex filter)."""

POOL_SIZE = 69
NEW_FACES = range(53, 69)               # (E3-6) EOB3's new faces on offer
OFFERED = tuple(range(44)) + tuple(NEW_FACES)
NEW_STAND_IN = 0                        # what a record that can't hold 53-68 holds instead

# face: (EOB1's NPC, offered to "f" / "m", the stand-in in an EOB1 record)
NPC_FACES = {
    44: ("Anya", "f", 29), 45: ("Beohram", "m", 19), 46: ("Kirath", "m", 10),
    47: ("Ileria", "f", 35), 48: ("Tyrra", "f", 43), 49: ("Tod Uphill", "m", 13),
    50: ("Taghor", "m", 24), 51: ("Dohrum", "m", 21), 52: ("Keirgar", "m", 23),
}


def npc_face(portrait: int) -> int:
    """An EOB1 NPC's portrait (-1 .. -9) as a pool face (n + 43); others unchanged."""
    if -9 <= portrait <= -1:
        return 43 - portrait
    return portrait


def stand_in(portrait: int, own_count: int) -> int:
    """The face a game's own save record holds: the face itself if that game's
    record holds it as it is (own_count: T.RECORD_FACES), else a stand-in."""
    if portrait < own_count or not 0 <= portrait < POOL_SIZE:
        return portrait
    if portrait in NPC_FACES:
        return NPC_FACES[portrait][2]
    return NEW_STAND_IN


def hires_key(portrait: int) -> str | None:
    """The hi-res picture name of an NPC face (EOB1's NPC portrait's)."""
    if portrait not in NPC_FACES:
        return None
    return f"portraits/npcs/npc_portrait{portrait - 43}_{NPC_FACES[portrait][0]}"
