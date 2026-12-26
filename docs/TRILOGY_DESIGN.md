# Design: the trilogy build (EOB2 first)

Written 22 November 2026. Status: **approved by the user, with their changes (the common hi-res folder, the
shared face pool, EOB2's journal quests found from the flags as EOB1's are).**
Read `HANDOVER.md` and `PROJECT_NOTES.md` first; this builds on them.

## 1. Intent

The EOB1 remake is finished and played through. The user wants Eye of the Beholder 2
(*The Legend of Darkmoon*), and later Eye of the Beholder 3, to run on **this same engine**,
with all of our additions: gambits, the controller, the journal, the enhanced graphics,
the wide layout, the combat log, reach, rear and flank attacks, and the rest.

The user sees EOB2 and EOB3 as **expansions of our version**. They add content: levels,
cutscenes, spells, items and monsters. The gameplay and the engine stay ours.

Where an Amiga version has something better than the PC version, we use it. That
includes EOB1's animated council ending, which the DOS version never had.

## 2. Goals, non-goals, anti-goals

**Goals**
- The launcher offers a choice of game. Each game remembers its own data folder.
- EOB2 can be played from start to finish, faithful to ScummVM's `DarkMoonEngine` and its
  `GI_EOB2` branches, with every addition of ours working in it.
- EOB2 has the Amiga sound option, like EOB1.
- EOB1 gains the Amiga council ending, as the user's choice for its ending.
- Every game's saves stay in that game's original save format (EOB2: 46,891 bytes,
  `EOBDATA0-5.SAV`). Anything extra goes in the JSON extras record, as now.
- EOB2 can import a party: from an original EOB1 `EOBDATA.SAV` (the original game's
  "Transfer Party"), and from our own EOB1 save slots.

**Non-goals**
- **No shared content pool.** Each game keeps its own spells, items, monsters and
  levels. An EOB1 game never sees EOB2 content, and the other way round.
  - **The one exception is character faces (the user's choice).** Faces are one pool
    shared by all the games, so a face that EOB2 or EOB3 adds can be chosen in EOB1 too
    (see 5.2).
- **No continuous campaign.** The games launch separately; the end of one doesn't
  lead into the next. (The import above is the only link, as in the originals.)
- No German or other Amiga language versions.
- **EOB3 is not part of this design.** Its scope gets decided after EOB2 (section 9).

**Anti-goals** (it would count as failure even if it technically worked)
- EOB1 plays differently, looks different or loads old saves differently. The 51 tests
  and the pixel-exact enhanced-graphics check must keep passing at every step.
- EOB2 support built as `if eob2:` checks scattered through every module. The
  user rejected that approach (approach 2 below).
- An addition of ours that silently doesn't work in EOB2, for example gambits that
  only know EOB1's spells.

## 3. Constraints (from the project's conventions)

- Faithful by default: check against ScummVM first. Docstrings name the original
  function. Changes from the original are marked "(our addition)" or "(our fix)".
- GPLv3 header in every file, crediting ScummVM.
- Game logic never imports Pygame.
- Look at what's drawn: render pictures and look at them.
- After every step: run the whole suite and add a `### Step N` entry to
  `PROJECT_NOTES.md`. Deliver changed files to `F:\Projects\EOB\EOB_phase2_step1`.
- The user plays on Windows and on a Steam Deck (Linux build, controller, enhanced
  graphics, wide layout). The new `games/` package must be included by `EOB.spec`,
  `build_windows.bat` and `build_linux.sh`. The first step that adds it says the Deck
  needs a rebuild.

## 4. Approaches considered

1. **A package per game for everything.** All EOB1-specific code and data moves into
   `games/eob1/`, and the shared engine asks the game for it. Cleanest, but it means a
   large reshuffle of about 15 modules before any EOB2 content shows.
2. **ScummVM's way: game checks scattered through the code**, with tables keyed by
   game. The quickest to port and it lines up with ScummVM line by line, but the code
   gets tangled and it does nothing to prepare for EOB3.
3. **A mix (chosen by the user).** Data goes into per-game packages: tables, text,
   level lists, sequences, NPC scenes, journal quests and save layout. The small rule
   differences that ScummVM handles with a `GI_EOB2` check stay in the shared code as
   a few named checks, each citing the ScummVM branch it copies. EOB2 can start soon,
   and EOB3 later means a new package rather than untangling branches.

## 5. The design

### 5.1 The game definition
- A new package `games/`, with one subpackage per game (`games/eob1/`, `games/eob2/`).
  Each one exposes a **`GameDef`** object that the engine reads, with these parts:
  - **Identity:** id (`"eob1"`, `"eob2"`), title, how its data folder is recognised
    (EOB1: `EOBDATA1.PAK`; EOB2: `LEVEL1.INF` plus `DUNG.VCN` and no PAK).
  - **Levels:** the level list, with sub-levels (see 5.3), and each level's music and
    sound files.
  - **Tables:** what `eob1_tables.py` holds now, plus the tables at the top of
    `spells.py`, `items.py`, `monsters.py`, `rules.py`, `npc.py`, `chargen.py`,
    `sequences.py` and `party.py` that are EOB1 values.
  - **Content hooks:** sequences (intro, ending, in-game cutscenes), NPC encounters,
    character creation differences, journal quests, the end-of-game trigger (EOB1:
    Xanathar, monster type 21).
  - **Save layout:** record size, number of levels, where everything sits. EOB1's
    33,101-byte layout moves here unchanged.
- `eob1_tables.py` becomes `games/eob1/tables.py`. A one-line `eob1_tables.py` may stay
  for one step to keep imports working while the moves happen. That's for the builder
  to decide.
- **Rule differences** that ScummVM branches on `GI_EOB2` stay in the shared module, as
  `if game.rules.<named_flag>:`, never `if game.id == "eob2"`. Each flag's comment cites
  the ScummVM branch, for example `# (script_eob.cpp oeob_eval_v2: GI_EOB2)`. The
  `rules` object lives on the `GameDef`.
- **Engine state that must become per-game:** `saveload.NUM_LEVELS`, and the 14 places
  that loop `range(1, 13)` or name EOB1 files: `game.py`, `launcher.py`, `amiga.py`,
  `saveload.py` and `party.py`.

### 5.2 Launcher, settings, saves
- **Launcher:** a game choice at the top, showing the games whose data folders have
  been found. **(My call.)** It remembers the last game played. Each game has its own
  data folder setting, found or browsed to the way EOB1's is now.
- **Settings:** `saves/settings.json` gains `game` and `data_dirs: {game: folder}`. The
  old single `data_dir` setting is read as EOB1's, so an existing install keeps working.
- **Saves:** **(my call)** each game saves to its own folder, `saves/eob1/` and
  `saves/eob2/`, with its own slots, quick save, autosave and `slots.json`. Existing
  saves in `saves/` are moved into `saves/eob1/` once, the first time the new version
  runs, and that's logged.
- **Command line:** `--game eob1|eob2`. The default is the last game played, or EOB1.
- **Hi-res folders (the user's choice: a common folder).** The interface mostly stays
  the same across the games, and the faces come from one pool, so redrawn pictures that
  suit every game are drawn once:
  - `hires/common/`: the interface (`ui/...`: play-screen frame, boxes, buttons, arrows,
    row and slot frames), the fonts (`ui/fonts/`), and the faces
    (`portraits/characters/...`, including the extra faces from step 47).
  - `hires/eob1/`, `hires/eob2/`: everything belonging to one game (walls, decorations,
    doors, monsters, items, cutscene pictures), and any interface picture that one game
    needs drawn differently.
  - **Look-up order:** the game's own folder, then `common`, then (for EOB1 only) the
    old flat `hires/` folder, so the user's current art keeps working before it's
    sorted. `hires.Pack` already takes a list of folders, so this is a matter of the
    order they're listed in.
  - **(My call.)** A small tool sorts the user's existing `hires/` files into `common/`
    and `eob1/` by name. It moves nothing without listing what it would do first, and
    it's run only when the user asks.
  - `export_assets.py` gains `--game`. It marks which names are shared, so the user
    knows what to draw once.
- **The shared face pool (the user's choice).** Character creation in any game offers
  every game's original faces, plus the extra faces in the hi-res folders. A face from
  another game (or an extra) is kept in the JSON extras, like step 47's
  `portrait_alt`. The original save record gets a valid face number from its own game
  **(my call: the nearest by sex and race, as the original's ranges)**, so the
  original game can still load the save.

### 5.3 EOB2 content
EOB2's data is in loose files, which `assets.read_file` can already read. ScummVM is
the reference for every part, mainly `engine/darkmoon.cpp`, the `GI_EOB2` branches,
`sequence/sequences_darkmoon.cpp` and `devtools/create_kyradat/resources/eob2_dos*.h`.

The differences already identified:
- **16 levels, some with a sub-level** (`_currentSub`: one level holds two mazes, and
  each monster carries the sub-level it belongs to). `LEVEL16.INF` has no `.MAZ` of its
  own.
- **Wall sets with their own decoration files** (`*.DEC`), monster decoration rectangles
  (`*.DCR`) and monster palettes made from the level palette (`generateMonsterPalettes`).
- **Different monster property records** (`loadMonsterProperties`), monster replacement
  (`replaceMonster`) and door drawing (`drawDoorIntern`).
- **Script differences** in `script_eob.cpp` (the eval command and others) and in the
  NPC dialogue system (`runNpcDialogue`, `restParty_npc`).
- **Extras:** the horn (`useHorn`), the lightning column, the "choose a character"
  dialogues, `characterLevelGain`.
- **Sound:** a music file for each area (`.ADL` + `.SND`), chosen by
  `snd_playLevelScore`.
- **Sequences:** the intro and the finale (`sequences_darkmoon.cpp`, about 2,000 lines).
- **Character creation:** the EOB2 branches in `chargen.cpp`, including the party
  transfer (`TransferPartyWiz`).
- **Save format:** `saveload_eob.cpp`, the `GI_EOB2` branches.
- **The automap** knows 16 levels.

### 5.4 Amiga data
- The user keeps one set of disk images (EOB1 disks 1-3, disk 3 being the `[a]` dump;
  EOB2 English disks 1-4). A tool reads the files out of the `.adf` images into a
  folder next to each game's PC data, for example `OriginalAssets\EYE\amiga\` and
  `OriginalAssets\DARKMOON\amiga\`.
  - **(My call.)** The game reads from that extracted folder, not from the `.adf` files,
    so the game itself never needs a disk-image reader.
  - The tool must cope with damaged directory chains (a damaged dump looped the first
    reader).
- **Amiga picture decoding** is new work: CPS files in the Amiga bitplane format, with
  32-colour palettes (ScummVM `Screen_EoB` Amiga conversion). The council ending needs
  it.
- **EOB1 council ending:** a port of `EoBAmigaFinalePlayer`
  (`sequences_eob.cpp`, about 350 lines), using `COUNCILA.CPS`, `COUNCILB.CPS`,
  `Council.Cps` and the Amiga finale music. **(My call.)** It becomes EOB1's ending by
  default, and a setting switches back to the DOS ending text, Piergeiron's letter.
  It is marked "(our addition: the Amiga version's ending)". The final save for EOB2
  (step 52) still happens. The council pictures are 32-colour; they also get hi-res
  names, so the user can redraw them.
- The Amiga sound files EOB1 already uses sit loose in the EYE folder. **(My call.)**
  Amiga files are looked for in the `amiga\` folder first, then in the game folder,
  so the current set-up keeps working.
- **EOB2 Amiga sound:** `LEVELn.SAM` and `LEVELnA.SAM` for sub-levels, `INTRO.SAM`,
  `FINALE.SAM`, the effect banks and the instruments, through our existing
  AudioMaster2 driver. ScummVM: `snd_loadAmigaSounds` and `sound_amiga_eob.cpp`.
- **Pictures:** the PC pictures are 256-colour and the Amiga ones 32-colour, so by
  default the PC pictures are used. EOB2 Amiga has a few pictures the PC version lacks
  (`PLAYFLD2-4`, `INVENT3-4`, `BORDER2-4`, `OUTTAKES1-3`, `WESTWOOD1-4`, `TELEPORT`).
  **Render each one beside its PC counterpart, and let the user choose** before any of
  them are used.

### 5.5 Our additions in EOB2
Each of these has to work in EOB2, and gets a test there:
- **Gambits:** classify EOB2's spells and items, the same way EOB1's are classified
  now (`list_number`).
- **Journal (the user's choice):** EOB2's quests work the way EOB1's do. Each quest is
  found from the script flags, so it starts tracking at the point it makes sense in the
  game, and is marked done from the flags. The quests are written from EOB2's level
  scripts and the clue book. They live in `games/eob2/` (journal content), and
  `journal.py` stays shared.
- **Identify:** EOB2 has its own spell list. Whether our Identify spell still belongs
  there is checked against EOB2's list.
- **Reach, rear and flank attacks, the combat log, item descriptions, lock picking,
  rest until healed, autosave, the controller everywhere:** these run on shared code,
  so they need EOB2 tests rather than new code.
- **The "(our fix, as EOB2)" rule fixes** already match EOB2, so nothing changes there.
- **Enhanced graphics and wide layout:** EOB2's play screen layout is checked against
  `widescreen.py`.

## 6. The order of work

Each step ends with the whole suite passing, a notes entry, and delivery to the user.

| Step | What | Done when |
|---|---|---|
| A | **Restructure, no behaviour change.** `games/eob1/` and `GameDef`. Tables and EOB1 numbers move. | All 51 tests pass unchanged. The pixel-exact check passes. |
| B | **Launcher game choice**, settings per game, save folders per game, `--game`; the hi-res look-up order (`<game>`, `common`, old flat folder). | EOB1 plays exactly as before, with the user's art found. EOB2 shows in the launcher as "data found, not playable yet". |
| C | **Amiga files:** the extraction tool, then Amiga picture decoding. | The council pictures render correctly; the user has seen them. |
| D | **EOB1 council ending** (Amiga), as an option. | Played through in tests. The user has seen frames. |
| E1 | **EOB2 data and levels:** all 16 levels and their sub-levels load. | Every level loads. Maps are rendered as pictures and checked. |
| E2 | **EOB2 view:** walls, decorations, doors, items, monsters. | Rendered views compared with ScummVM screenshots or descriptions. |
| E3 | **EOB2 scripts.** | The stress test runs every EOB2 script with 0 errors. |
| E4 | **Monsters and combat.** | Tests as EOB1's. |
| E5 | **Spells.** | Tests as EOB1's. |
| E6 | **NPCs.** | Each encounter can be played in tests. |
| E7 | **Character creation and party import**, and the shared face pool (EOB2's faces offered in EOB1 too). | An EOB1 save imports. A face from the other game survives a save, and the original record still holds a valid face. |
| E8 | **Sequences:** intro and finale. | Rendered and looked at. |
| E9 | **Saves.** | An original `EOBDATA0.SAV` loads; ours round-trips byte for byte. |
| E10a | **EOB2 AdLib sound in play:** each level group's `.ADL` (FOREST, CATACOMB, MEZANINE, AZURE, CRIMSON1/2, SILVER) loaded as the party enters it; the effects and songs from it. Play starts with no sequence's `.ADL` left loaded (E8 left the intro's). | Effects checked against ScummVM's DOS tables; no sound plays from the wrong file. |
| E10b | **EOB2 Amiga sound.** | Compared with ScummVM, as EOB1's was. |
| E11 | **Our additions in EOB2** (5.5). | Each has an EOB2 test. |
| E12 | **EOB2 playable** (added when found missing): the switch, the main menu, the title, the original save, EOB2's class flags and GUI colours. | Every launcher start reaches play or the menu. |
| F | **Decide EOB3's scope** (section 9). | The user has chosen. |

**(My call.)** C and D come before EOB2 because they finish something in EOB1 and are
small. They also build the Amiga picture support before it's needed for EOB2.

## 7. Testing
- `tests/_env.py` gains `EOB2_DATA`, the DARKMOON folder. EOB2 tests are skipped, with
  a message, when it isn't set. EOB1 tests keep using `EOB_DATA`.
- `stress.py` runs over both games.
- The pixel-exact enhanced-graphics check runs over EOB2 levels too.
- The Pygame point from setup: two tests (`test_rules_fixes`, `test_step48`) need Pygame
  installed. `HANDOVER.md` says it isn't needed; fix that in the notes.

## 8. Open questions for the user
1. ~~Which EOB2 Amiga-only pictures to use.~~ Answered in step C: there are none worth
   using. PLAYFLD2-4, INVENT2-4 and BORDER2-4 are copies; OUTTAKES1-3 and TELEPORT are
   sounds; WESTWOOD1-4 are the Amiga intro's logo frames.

(Settled since the first draft: EOB2's journal works like EOB1's; there is a common
hi-res folder; faces are one shared pool.)

## 9. EOB3 (not decided)
EOB3 runs on SSI's AESOP engine. Its levels, monsters and scripts are AESOP bytecode
and resources in `EYE.RES` and `*.GFF`, not files our engine can read. Running EOB3 "on
our engine" therefore means translating its content into our formats, or running
AESOP inside our front end. Thirdeye (`psi29a/thirdeye`) is the reference; its licence
is unconfirmed. Decide this after EOB2.
