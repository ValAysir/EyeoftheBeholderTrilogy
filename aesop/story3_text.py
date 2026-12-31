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
"""(our addition) EOB3's changed words: written by import_dialogue_eob3.py, not by hand."""
STRINGS = {
    1079: (503297281, '"They call me Rex, for back home I wasss to be king of my people.  Then the evil god Moander came to our plane, kidnapped usss, and brought usss here, to your world.  My leader, Grypht, sssent me here looking for the Nether Scroll.  He hopesss the scroll will contain the knowledge necesssary to return usss to our home.  I am a cleric -- perhapsss if we band together, we will live longer.  What sssayessst you?"\n\n'),
    1134: (3687644907, '"We are heroes from Waterdeep, here at the behest of the Harpers to investigate a great evil."'),
    1190: (1527383989, '"Welcome, vile rogues!" snarls the lich.  "I must admit, I am curious -- did you actually believe I would let you saunter into Myth Drannor, steal the Nether Scroll from me, and stroll right back out again as if nothing had happened?  I am called Acwellen, travellers.  And I am the last person you will ever meet in your travels."\n\n'),
    1191: (2815902863, '"Hand over the Nether Scroll, and maybe we\'ll let YOU live."'),
    1193: (3790619474, '"We have come for the Nether Scroll.  We won\'t leave without it."'),
    1197: (3100823226, '"So glad to have amused you.  And now, the Nether Scroll, please."'),
    1199: (678331468, '"Hand over the Nether Scroll, old man, and we might let you live."'),
    1200: (3709347298, '"We want the Nether Scroll, not bloodshed.  Please be reasonable."'),
    1204: (2104346128, '"We seem to have exhausted the scope of this conversation," the lich snaps. "But I have one final question for you who so cavalierly brand me \'evil.\' How many living creatures did you kill in order to break into my chambers and steal from me?"\n\nWithout waiting for an answer, Acwellen attacks.'),
    1206: (2232332133, "With the return of hope to the Temple has come the return of Lathander's bounty.  The hall before you is full of marvelous food and drink.  An aura of joy, power, and new beginnings permeates the hall, comforting to both body and soul.  As you partake of the feast, your wounds vanish before your eyes, and you feel a new sense of readiness for the final battle against the Bhaalspawn."),
    1216: (106434143, '"I am known as Lathander on this world.  To my followers, I am known as the Morninglord, the Bringer of the Dawn, Lord of Birth and Renewal, Patron to Spring and Eternal Youth, or Mentor of Self-Perfection.\n\n"I have come before you to assure you that you are not alone in your endeavors for the cause of Good."'),
    1217: (2628244615, '"The task will not be easy.  You must defeat the Bhaalspawn at the top of this temple.  Should you succeed, this will cause the Bhaalspawn\'s power here to wane enough for our combined might to seal the Nether Scroll and defeat him.  As you have seen, this evil power has many dangers at its disposal.  I will aid you in any way I can.'),
    1219: (679145001, '"We must not let the Bhaalspawn take control of these ruins, for it would be the first step in the spread of his cancerous plans.  First the ruins of Myth Drannor, and then, ultimately, all of Faerun would fall to him.  Have faith, my friends!"'),
    1222: (2829727073, "A tremendous earthquake seems to have struck this quarter of the city recently, perhaps due to the unnatural forces unleashed by Acwellen's death.  Fresh rubble is strewn about, and walls which were once relatively intact have been reduced to pebbles."),
    1223: (2804914154, '". . . evil shall rise by . . . hand of . . . Child of Murder . . .\n\n         I . . . must guard agai . . . Doom of Myt . . . nnor . . .\n\n                  . . . if needs must . . . shall abide here forever \n\n    -- . . . cw . . . n"\n\nThe parchment is too old and frail to withstand even careful handling. It crumbles in your hands and falls to the floor as little more than dust.'),
}
CAPTIONS = {
    'INTRO': {
        4159191416: ('Summoned to a local tavern by a letter marked with the symbol of the Harpers, you await their arrival as you relate your harrowing tale to all.', 0),
        1088733354: ('A horse arrives outside and a stranger enters.', 355),
        2803393922: ('A man bearing the pin of the Harpers enters. He scans the patrons and his eyes lock on your party.', 0),
        921338865: ('"I thank you, Heroes of Waterdeep, for answering my call. We, the Harpers sense great evil gathering. Khelben Blackstaff tells me that you are our best hope to stop it."', 5288),
        782308057: ('"In the ruins of Myth Drannor, a once proud elven city, a lich is gathering evil to him to amass an army."', 0),
        1581990172: ('"It is said he possesses a Nether Scroll. If we can wrest it from him, we can stop his evil plans before they come to fruition. Will you help?"', 1844),
        2722267150: ('A request from Khelben and the Harpers is difficult to refuse. Time is of the essence. The Harper uses a scroll of teleportation and transports you on your way to the ruined city.', 5744),
    },
    'LICH': {
        3324773114: ('"Thank you brave heroes! You have been most useful."', 0),
        813944939: ('"Heroes of Waterdeep! I can finally reach you. It seems a Bhaalspawn has tricked you to gain the Nether Scroll. You must stop him before he can amass any more power!"', 4222),
        2935746480: ('"His lair is in the temple of Lathander. I will teleport you near there. Get the Nether Scroll from him."', 0),
    },
    'DARK': {
        2290955501: ('"I hired you fools to distract Acwellen. I didn\'t actually think that you would defeat him. Perhaps age has finally taken its toll on that old fool."', 1177),
        2999654644: ('"With the Nether Scroll and the power Acwellen left behind, I will have more than enough power to become the next God of Murder!"', 2566),
        3933485211: ('"You do not know the power in which you intend to challenge. Did you actually think that you can take on a God! Take them!"', 1233),
    },
    'FINALE': {
        863835438: ('"My friends, you have done it. You have saved Myth Drannor and stopped this evil."', 0),
        1812790093: ('"I fear this won\'t be the last of the Bhaalspawn seeking to usurp their father\'s throne."', 0),
        709376610: ('"But for now, Myth Drannor is safe from their machinations."', 0),
        735364194: ('"Go forth and be proud of your accomplishments."', 0),
    },
}
