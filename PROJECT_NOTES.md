# Eye of the Beholder clone - project notes (EOB1 complete: phases 1 and 2, steps 1-52)

A Python / Pygame remake of **Eye of the Beholder 1 (PC DOS, 1991)** that runs on the
original game's own data files. Phase 1 aimed at a *faithful* reproduction: game logic,
screens, sound and timing follow the original as reimplemented by **ScummVM's kyra engine**
(`engines/kyra`), which is the reference for everything.

These notes are for whoever picks the project up (a new chat, or you): what's here, how it
fits together, the conventions, how to test, and what's not done.

---

## 1. Setting up

### The original game's files (not part of this project)
- PC version: `F:\Projects\EOB\Python\Eye of the Beholder ENG\GAME\EYE`
  (EOBDATA1-6.PAK, EYE.PAK, FONT6/8.FNT, EOBDATA.SAV, ...).
- The Amiga version's music and sound files (`*.CPS` containers, 39 files: INTRO1/2/4/5,
  NEWINTRO1, CHARGEN1, FINALE/1/2, SFX1-4, HUM1, the monster sounds, LEVELSAM1-12) have been
  copied into that same folder. **HOUNDATK1.CPS was missed** - copy it from
  `F:\Projects\EOB\EyeOfTheBeholder_v0.2_AGA\EyeOfTheBeholderAGA\data-vga` (that folder is a
  2006 fan AGA port; only its sound files are the original Amiga ones - its graphics are the
  PC files, and its Text.Dat / ItemICN.CPS / LEVEL3.MAZ differ: don't use them).

### Running
```
pip install pygame          (or pygame-ce)
python eob.py               (= python game.py; the launcher opens)
```
The launcher finds the game folder near the program or asks, and remembers it.

### Building EOB.exe (Windows)
Double-click `build_windows.bat` (needs python.org Python). Result: `dist\EOB.exe`, one file.
Details in `README_BUILD.txt`. Recipe: `EOB.spec` (PyInstaller, one file, no console,
`eob_icon.png` bundled). **Not yet built/tried on a real Windows machine.**

### The ScummVM reference
Fetch it for any work that should match the original:
```
git clone --depth 1 --filter=blob:none --sparse https://github.com/scummvm/scummvm.git
cd scummvm
git sparse-checkout set engines/kyra audio/softsynth/opl audio/mods devtools/create_kyradat
```
Most useful: `engines/kyra/engine/{eobcommon,eob,kyra_rpg,items_eob,magic_eob,monsters_eob,
sprites_eob,scene_eob,chargen}.cpp`, `gui/gui_eob.cpp`, `script/script_eob.cpp`,
`sequence/sequences_eob.cpp`, `text/text_rpg.cpp`, `sound/*eob*`, `sound/drivers/
{adlib,audiomaster2}.cpp`, and the static data in `devtools/create_kyradat/resources/
eob1_dos*.h` / `eob1_amiga*.h`.

---

## 2. The code (all in one folder)

| Module | What it is |
|---|---|
| `eob.py` | Entry point (what EOB.exe runs): logging to `saves/eob.log`, error message box, then `game.main()` |
| `game.py` | `Game` (world state and rules: moving, doors, walls, flying items, scripts' host), `main()` (options, launcher, display, title/menu/chargen loop), `play()` (the in-game loop and keys) |
| `launcher.py` | The launcher window (drawn like the game's menus) |
| `display.py` | The window: size, full screen, sharp/smooth scaling, 4:3; stands in for `pygame.display.set_mode/flip`, `pygame.event.get`, `pygame.mouse.get_pos` (see 3.5) |
| `settings.py` | `saves/settings.json` (launcher choices, display, sound) |
| `paths.py` | Where the program and its saves are (source folder, or next to EOB.exe, or %APPDATA%) |
| `assets.py`, `pak.py`, `formats.py` | Reading the original files: PAK archives, CPS/CMP images (LCW), VCN/VMP wall tiles, palettes, levels (MAZ/INF), decorations |
| `games/` | (trilogy build) One `GameDef` per game (`games/eob1/`, ...): its tables, numbers and data-folder check; `games.T` = the current game's tables, `games.current()` = its GameDef |
| `games/eob1/tables.py` | Fixed tables from the original (view layout, door/monster shape rectangles, ...); was `eob1_tables.py` |
| `scene.py` | Builds the 176x120 first-person view from wall tiles, then decorations, doors, items, monsters |
| `renderer.py` | `ClassicRenderer` (the original look, scaled) and the wireframe test view, the map panel |
| `hud.py` | The play screen around the view: character boxes, compass, messages, inventory and stats pages, spellbook, letters; the bitmap fonts |
| `party.py` | Characters, classes, races, the original save's character records, the ready-made party |
| `items.py` | The global item table and each square's item "rings" (exactly as the original links them) |
| `inventory.py` | What can go where, armour class, the quiver, eating; returning thrown items (our addition) |
| `actions.py` | Using hands: melee, throwing, bows/slings, potions, wands, scrolls, letters |
| `rules.py` | Dice, damage, hit points, saving throws, experience/levels, character timers, poison, food |
| `combat.py` | Party vs monsters, monsters vs party, flying items hitting things |
| `monsters.py` | Monster types, a level's monsters, their movement AI, sprites (shrunk and shaded for distance) |
| `magic.py` | Spells that fly, explosions, monsters casting |
| `spells.py` | The spellbook, casting, what each spell does |
| `camp.py` | The camp: rest, memorise/pray, scribe, preferences, game options |
| `menus.py` | Main menu, save/load menus (6 slots + quick save), defeat screen, `Dialog` |
| `chargen.py` | Character creation (CHARGEN screens), as the original |
| `script.py` | Level-script interpreter (LEVELn.INF bytecode), pauses for sequences/NPCs |
| `npc.py` | The 8 NPC encounters (runNpcDialogue): scenes, dialogue box, text layout, joining, raising the dead |
| `sequences.py` | Intro, Xanathar's death, the portal, the ending text |
| `audio.py` | Music and sound through `pygame.mixer`; AdLib or Amiga backend; music cues and sound sets |
| `adlib.py`, `opl.py` | Westwood's AdLib driver and the OPL2 chip (MAME core), in Python |
| `amiga.py` | Amiga sound: CPS/IFF resources, ScummVM's AudioMaster2 driver and Paula emulation |
| `saveload.py` | Saved games in the original's 33,101-byte format, slots, quick save, extras |
| `export_assets.py` | Tool: every graphic as PNG (+ placement JSON, + `hires_names.csv` with 6x sizes), zipped, for a redraw |
| `drawlist.py` | (phase 2) While recording, the drawing primitives note what they draw where, by picture name |
| `hires.py` | (phase 2) The enhanced graphics: `Pack` (the hi-res folder), `Compositor` (redraws a draw list at 6x), play-screen parts |
| `journal.py` | (phase 2) The journal: side quests (EOB1's special quests), discovery, done-ness from the flags |
| `gamepad.py` | (phase 2) Game controller: stick/button logic and actions (pygame-free) |
| `controllers.py` | (phase 2) SDL GameController events (XInput pads, hot-plug) -> `gamepad.Pad` |
| `hires_pygame.py`, `hires_pillow.py` | (phase 2) The compositor's drawing done with Pygame (the game) or Pillow (tests, tools) |
| `viewer.py` | Tool: browse the full-screen pictures |

Other files: `tests/` (section 5), `tools/reference_harness/` (5.3), `EOB.spec`,
`build_windows.bat`, `README_BUILD.txt`, `requirements.txt`, `eob.ico`, `eob_icon.png`,
`LICENSE` (GPLv3).

---

## 3. How it fits together

### 3.1 Game state
`Game` holds everything: `level` (walls as `faces[y][x][side]`), `player` (x, y, facing),
`party` (6 `Character`s; empty places have `flags & 1 == 0`), `items` (`ItemWorld`),
`monsters`/`mover`, `flying` items, `flags` (18 script flag words; `[17]` is global), per-level
saved walls/monsters, `visited` (automap), `camp` (see 3.2). Time runs in `update(dt_ms)`; the
original's tick is 55 ms (`TICK_MS`).

### 3.2 Dialogs: one pattern for camp, menus, NPCs, cutscenes
Anything modal sits in `game.camp` and has the interface `send(event) / tick(dt) / draw(buf, hud)
/ done / view / frame_clock / quit_game / load_slot / to_main_menu / then`. While it's set the
world waits and all input goes to it. Most are **generators**: they `yield` a view object to draw
and receive `camp.Event(kind, x, y, key, dt)` (kinds: click, rclick, move, key, tick).
`menus.Dialog(gen)` wraps a generator. `game._open_dialog()` queues dialogs that arrive while
one is showing; `game._camp_closed()` calls `then()`.

### 3.3 Level scripts pause
`script.ScriptRunner` runs a square's script. The sequence command (portal, NPCs) **suspends**
the script (snapshot of position/stack/calls) and calls `host.pause_script(kind, arg, resume)`;
the dialog's `then` resumes it - the scripts test flags the conversations set right after.
Xanathar's death aborts the script and starts the ending.

### 3.4 Drawing
Everything is drawn in **palette indices** into 320x200 (or 176x120 for the view) `bytearray`s,
pure Python, no Pygame - so it can be tested by saving PNGs. `ClassicRenderer` turns the frame
into a Pygame surface at `SCALE` (whole number) and caches it until something visible changes
(a big key tuple in `draw()` - add to it when adding something drawable).

### 3.4a Enhanced graphics (phase 2, our addition)
`renderer.EnhancedRenderer` (View: Enhanced / Enh. smooth in the launcher, `--enhanced`,
`--enhanced-smooth`) builds the same 320x200 indexed frame as `ClassicRenderer`, but while it
does, `drawlist.current` records every draw: wall pieces and the backdrop (`scene._place`),
sprites (`scene._blit`, `hud._blit/_blit_clipped/_paste`), fills and lines, text (`Font.draw`),
named boxes (`draw_box(..., key=)`), and "raw" areas written straight into the frame
(`drawlist.raw`, used by the NPC box and in-game cutscenes). `hires.Compositor` replays the list
at `SCALE` (6 = 1920x1200): each picture from the hi-res folder by its **name** if redrawn,
otherwise the original enlarged (sharp, or Scale2x + smooth). Names are the export's paths:
every `Shape` gets `key` (and `alt_keys`, `fx`) when loaded (`drawlist.tag`); see
export_assets' README for the extra names (ui/playfield/*, ui/hud/box, hand_slot, ...).
Recording only happens for the frame buffer (`rec.target`) and the renderer's scene
(`rec.scene`), so scratch buffers aren't recorded. The hi-res folder: `hires/` next to the
program, or settings `hires_dir` / `--hires-dir`; `--hires-scale N` changes the 6.
(Trilogy build, step 54:) in each of those, the game's own folder (`hires/eob1`), then
`hires/common` (what the games share: `ui/...`, fonts, `portraits/...`), then - EOB1 only -
the folder itself, where older versions kept EOB1's pictures (`paths.hires_dirs`). Music
files are found the same way (`<folder>/music`). `tools/sort_hires.py HIRES_DIR [--apply]`
sorts an old flat folder into common/ and eob1/ (lists the moves unless `--apply`).
**Invariant (tested):** at scale 1 with no redraws the composed frame equals the classic frame
pixel for pixel - so when adding anything drawable, draw it through the recorded primitives
(or call `drawlist.raw`) and check `test_hires`.

### 3.5 The window
`display.Display.install()` replaces `pygame.display.set_mode/flip/update`,
`pygame.event.get/poll/wait` and `pygame.mouse.get_pos`: screens get a "canvas" of the size they
ask for, `flip()` scales it into the real window, mouse positions come back in canvas pixels.
So no screen knows about window size or full screen. F11 / Alt+Enter toggles.

### 3.6 Sound
`audio.py` has one `Player`; `backend` is "adlib" or "amiga". The game asks for music by **cue**
(`audio.song("credits"|"title"|"story"|"waterdeep"|"chargen"|"finale")`), sound sets
(`select_set("intro"|"ingame"|"finale")`), the level (`level(n)`), sound effects by the
original's numbers (`play(n)`), environmental sounds by square (`env_sound`, flushed once a frame).
AdLib: rendered by `adlib.py`+`opl.py`, music on a thread. Amiga: songs rendered on a thread,
effects rendered once each in the background; the Amiga's volume works by playing quieter
*named variants* of a sound (see `amiga.py`'s docstring). Both were checked sample-for-sample
against ScummVM's own drivers compiled from source (5.3).

### 3.7 Saves
`saves/SLOT1-6.SAV` and `saves/QUICK.SAV` are byte-for-byte the original EOB1 save format
(round-trips exactly). `saves/slots.json` holds names and **extras** the original format can't:
spell effect bits, thrown items waiting to return, the automap (bits, per level), save time.
`saves/settings.json` holds the launcher's choices. An `EOBDATA.SAV` in the game folder is
imported as slot 1 the first time. Saves go next to the program (`paths.save_dir()`);
`EOB_SAVE_DIR` overrides (tests).
(Trilogy build, step 54:) each game saves in its own folder, `saves/eob1`, `saves/eob2`
(`paths.game_save_dir`, `saveload.SAVE_DIR` follows `games.select`); `settings.json` and
`eob.log` stay in `saves/`. An older version's saves in `saves/` move into `saves/eob1` once at
start-up (`saveload.migrate_legacy_saves`; a file whose new place is taken is left, logged).
The final save for EOB2 is now `saves/eob1/EOBDATA.SAV`.

---

## 4. Conventions

- **GPLv3+ header** in every file, with the ScummVM credit line in files based on its code.
- **Faithful by default.** Behaviour, numbers, messages and quirks come from ScummVM / the
  original data; docstrings name the original function (e.g. "(snd_playSoundEffect)"). Even
  original bugs are kept unless clearly unwanted; then say so in a comment.
- **Our additions are marked** "(our addition)" and are optional where possible: returning thrown
  items, the automap, Esc opens the camp, F5/F8 quick save/load, god mode, the map panel, the
  launcher and display options, the Amiga sound option, the enhanced graphics.
- **Messages and UI text** are the original's English strings (including its odd spellings).
- **Game logic doesn't import Pygame** (only `renderer`, `display`, `launcher`, `audio`'s player and
  the `main`/`play` loops do), so it runs and tests without it.
- New UI is drawn in the game's style (FONT6/FONT8, the blue boxes `camp.menu_box`,
  `hud.draw_box`, level palette colours: frame 135/130, fill 132, white 15, light blue 9).
- When changing something, check it against the ScummVM source first; render pictures (or sound
  files) of the result and look at them; run the whole test suite.

---

## 5. Testing

### 5.1 The suite
```
set EOB_DATA=F:\Projects\EOB\OriginalAssets\EYE
set EOB2_DATA=F:\Projects\EOB\OriginalAssets\DARKMOON    (trilogy build; EOB2 checks skip without it)
python tests\run_tests.py              (everything, ~3 minutes)
python tests\run_tests.py test_npc     (one)
```
Pillow is needed (the picture tests), and Pygame for two tests (test_rules_fixes, test_step48). Each test is a plain script (exit code + printed checks); pictures and sounds
they make go to `tests/_out/` - **look at them** after changing drawing or sound code. Saves
during tests go to `tests/_out/saves` (never the real ones). `stress.py` runs every script on
every square for every event (6,968 runs, should be 0 errors). The runner finally checks that
every module imports with only a minimal Pygame stand-in.

### 5.2 Stand-in Pygames (`tests/stubs/`)
- `importcheck/` - just enough to import everything.
- `mockpg/` - `pygame.mixer` only, logs what's played (sound tests).
- `fakepg/` - enough of Pygame to run `game.main()`, the launcher and `play()` headless:
  events are queued in `pygame.QUEUE`, the window closes after `QUIT_AFTER` flips, `LOG` records
  `set_mode`/`flip`/`quit`.

### 5.3 Reference harnesses (`tools/reference_harness/`)
ScummVM's AdLib driver + MAME OPL, and its AudioMaster2 driver + Paula, compiled with small
stubs, to compare our sound output sample for sample (`compare_adlib.py`, `compare_amiga.py`;
build commands in their docstrings; needs a C++ compiler). AdLib: identical. Amiga: identical
apart from rounding and a few samples where ScummVM filters per voice and we filter the mix.

**The view** (`view_refs.py`, `view/eob_view_ref.patch`; trilogy build, step E2): a ScummVM
built from source with the null backend and only the kyra engine with EOB, patched so that
`EOB_VIEW_REF=<list>` draws listed views (level, sub-level, square, facing, draw flags) and
saves the 176x120 view and palette. `view_refs.py make` turns them into SHA-1s in
`tests/data/view_refs.json` (no pictures in the repo); `tests/test_view_refs.py` draws the
same views with `SceneBuilder.render(..., flags)` and compares. Both games, every level and
sub-level, about 30 squares each, in five layers (tiles; + decorations, teleporter; + doors,
wall of force; + items; + monsters). The ini needs `importOrigSaves=false` or a dialog hangs
the null backend. Only the references need ScummVM; the game and the tests don't.

### 5.4 Tested for real
Developed without a real Pygame window (tests use the stand-ins), but the user has since built
and played it through to the end on Windows (EOB.exe) and on a Steam Deck (the Linux build, a
controller), in the enhanced graphics and wide layout. Still not heard by the user: the Amiga
sound setting.

---

## 6. Phase 1: what's done

- Engine: levels, walls, doors, levers, niches, teleporters, pits, stairs, all 12 levels'
  scripts; items (floor, niches, flying, throwing); the original's view drawing; the play screen,
  inventory, stats, compass, messages, letters.
- Party: character creation (as the original), the ready-made party, classes/races/levels,
  experience, food, poison, paralysis, death, timers.
- Combat (melee, missiles, monsters' attacks and AI) and magic (all EOB1 spells the party casts,
  monster spells, wands, scrolls, potions).
- Camp (rest with interruptions, memorise/pray, scribe, preferences, options).
- NPCs: all 8 encounters, joining (with the drop-a-character dialog), raising the dead.
- Sequences: intro (with subtitles), Xanathar's death, the portal, the ending text.
- Sound: AdLib music and effects (exact), Amiga music and sampled effects (selectable).
- Saving/loading in the original format, 6 slots + quick save, defeat screen.
- Additions: launcher, window/full screen/scaling/4:3, map panel (on/auto/off), automap,
  returning thrown items, Esc = camp, F5/F8, god mode, asset export, EOB.exe packaging.

## 7. Known gaps and quirks

- **Sparkle effects** (sparkEffectDefensive/Offensive - the glitter on healed characters and in
  the view) aren't drawn (the Amiga's sparkle sound is played).
- **Turn undead** is only a gambit action (by the user's choice - no automatic turning).
- The **Amiga's animated ending** (the council scene) isn't ported; on the Amiga setting its
  music plays under the ending text. The fan AGA folder has 256-colour redraws of its pictures.
- The original's **copy-protection question** (sequence 10) is skipped.
- Original quirks kept: Taghor's "Dwarf Bones" can't be raised properly; a hum on the portal
  loops (capped at 8 s on the Amiga).
- Developer keys still in: PageUp/PageDown jump levels (only in god mode), T prints an ASCII map.
- Saving is refused while a dialog/NPC conversation is open (a paused script can't be saved).

## 8. Command line (any option except --data-dir and --game skips the launcher)
`--game eob1|eob2 --data-dir DIR --level N --start x,y,dir --skip-title --default-party --mute --amiga --adlib
--no-intro --god --wireframe --continue [SAVE] --last --menu --launcher --no-launcher
--fullscreen --window --size WxH --smooth --sharp --aspect --no-map --auto-map
--enhanced --enhanced-smooth --original-graphics --hires-dir DIR --hires-scale N`

## 9. Keys in the game (and the controller: see 10, step 2)
Arrows or W/S move, Q/E (or Left/Right) turn, A/D step sideways, Space uses the wall ahead, mouse for everything the original
did, I / Tab next character's inventory, C or Esc camp (Esc first closes letters/spellbook/swapping), F5 / F8 quick
save / load, F11 or Alt+Enter full screen, PageUp/Down (dev) change level, T (dev) ASCII map.

## 10. Phase 2 log

### Step 1: hi-res pipeline (done)
- Draw-list recording + `hires.Compositor` + `EnhancedRenderer` (3.4a); Pygame and Pillow backends.
- Launcher View: Original / Enhanced / Enh. smooth / Wireframe (settings `graphics`, old
  `wireframe` setting still understood); window shrinking is now always smooth (display.py).
- Exporter: new parts (ui/playfield/*, ui/hud/box, hand_slot, hp_frame, name_back) and
  `hires_names.csv` (every name, original size, 6x size); README explains the hi-res folder.
- Tests: `test_hires` (672 views on all 12 levels + inventory/stats/letter/camp/detect magic,
  pixel-exact at 1x; a tiny pack at 6x saved to tests/_out/hires_6x_smooth.png),
  `test_hires_main` (command line, settings and launcher reach play()). The fake Pygame
  (tests/stubs/fakepg) grew alpha-surface stand-ins.
- The user's art so far (F:\Projects\EOB\Assets): a 1024x640 AI mockup of the play screen and
  pieces cut from it (CharacterBox, Arrows, InfoBar, GameScreen frame, Webbing background,
  Logo). Fitted as a test they map to ui/hud/box, ui/playfield/arrows, info_bar, view_frame,
  background (with transparent hand_slot/name_back/hp_frame) and work.

### Step 1b (done)
- Struck monsters flash as a flat white silhouette on redrawn pictures too (was a no-op:
  `colorize` multiplied by white; now `silhouette`).
- TrueType fonts: `ui/fonts/FONT6.ttf/.otf` (FONT8 likewise) in the hi-res folder replaces that
  font in the enhanced look (`hires.TTF_EM` = size vs the cell height; lines wider than the
  original are squeezed). The user wants "Roman SD" for FONT6.
- Enhanced box layout (`hud.layout`, set by `EnhancedRenderer.LAYOUT` while drawing): names
  centred with no strip behind, no "HP" label. Text ops carry a `centre` area so a
  proportional font centres properly. The pixel-exact test uses `layout={}`.

### Step 1c (done)
- User's font: Roman SD as ui/fonts/FONT6.ttf, `TTF_EM = 0.8`. TrueType capitals are now centred
  vertically on the original font's capitals (was: tops aligned, so text sat high).
- Enhanced layout adds `hp_centre` (bar centred in the box) and `name_nudge` (names 4 px lower
  at 6x; text ops carry a `nudge` in original pixels). Hit numbers (red splat), the hands'
  MISS/HACK/damage and CAN'T REACH / NO AMMO carry `centre` areas, so TrueType text centres.

### Fix: items lost in saves (the crash when Taghor joined)
- Our save writer padded the 500 item records with zeros; loaded, those looked used (only
  square -1 is free), so items made afterwards went to 500+ and the next save dropped them -
  characters were left holding item numbers past the table, and the first full inventory scan
  (Taghor's join: deletePartyItems for his bones) crashed. Now: padding is written as unused
  records (square -1, like ScummVM's dummy item); all-zero records in older saves count as free
  on loading; carried items missing from the table are taken out on loading (logged);
  `ItemWorld.duplicate` never grows the table past `items.MAX_ITEMS` (500); npc's inventory scan
  skips bad entries. Test: test_items_limit.

### Still to do for the hi-res look
- Not yet hi-res: the title/intro/menus/character creation/ending screens (full-screen pictures:
  hook `draw_fullscreen`/the menus' drawing the same way), the NPC dialogue box and in-game
  cutscenes (copied as "raw", so enlarged low-res), the map panel (enlarged).
- Detect-magic blue icons need their own redraw (items/icons_detect_magic/...); maybe tint the
  normal redraw instead.
- (The Pygame backend is now tested for real: tests/test_hires_pygame.py, skipped without Pygame.)
- Performance: first sight of a picture enlarges/fits it (cached after). Watch for stutter on a
  real machine; pre-warming a level's pieces in the background would fix it.

### Step 2: game controller, part 1 (done)
- `gamepad.Pad`: left stick = forward/back/turn left/right (dominant axis; push past 0.55, let go
  below 0.35; read once a frame since x and y arrive as separate events; held: step every 330 ms,
  turn every 450 ms). Start = inventory open/close, Back = `Game.escape()` (what Esc does: close a
  letter/spellbook/swap, else camp; in a dialog it sends "esc"). Not a mouse pointer on a stick
  (the NES port's approach) - the pad drives the game's own actions.
- `controllers.Controllers` uses SDL's GameController API (`pygame._sdl2.controller`), so XInput
  pads have the same names whatever the Windows driver; pads plugged in later are picked up.
  Only in `play()` so far (not the title, menus, character creation).
- Tests: `test_gamepad` (logic, actions, and real controller events through play() when
  Pygame is installed).

### Step 3: game controller, part 2 (done)
- Rows of characters: `game.pad_row` (0-2; None until the pad is used), L2 = next row with
  someone in it (row 3 = joined NPCs). Drawn by `hud.draw_row_select` as a dim yellow frame
  (palette 60, the same in every level palette) round both boxes; "ui/hud/row_select" in the
  enhanced graphics (exported as a template).
- Face buttons: X/Y = the row's first character's top/bottom hand, A/B = the second's
  (`gamepad.FACE_BUTTONS`). Tap (< HOLD_MS = 350 ms, acts on release) = `actions.use_hand` (the
  original's right click: attack/cast/use); hold = `Game.hand_slot` (left click: take the item,
  or put the held one there, swapping).
- Right stick flicks (past 0.75, re-armed below 0.35; eight directions) = clicks on the view's
  areas (`gamepad.flick`): down-left/down-right own square, left/right square ahead, up-left/up/
  up-right the wall ahead then throwing (up throws from the right side), down = drop left / pick
  up either side. Empty-handed up-flicks fall back to the items ahead.
- While the pad was the last input (`game.pad_cursor`), a held item shows at `PAD_ITEM_AT`
  (bottom middle of the view) instead of at the mouse; moving the mouse switches back.

### Step 4: game controller, part 3 (done)
- Hands swapped (user's choice): X/A = the bottom hand slot, Y/B = the top (weapon) hand.
- L1/R1 = sidestep left/right in the field (held: repeats every REPEAT_MS). Pad actions "l2"/"r2"
  are given meaning by context (field: L2 next row, R2 nothing yet).
- Inventory screen (the user called it "the camp menu"; it's the one with the item slots):
  the left stick moves `game.pad_slot` between the 27 slots only (`gamepad.slot_neighbour`:
  the nearest slot within ~60 degrees of the push), a yellow frame (`hud.draw_slot_select`,
  palette 5, "ui/hud/slot_select") marks it; face button empty-handed = take the item (tap or
  hold); holding an item, hold = put it in (swapping); tap with an item does nothing. L2/R2 =
  previous/next character. The held item is drawn on the chosen slot (`gamepad.held_item_at`).
  The stats page ignores the stick. Right-stick flicks still reach into the view.

### Step 5: game controller, part 4 (done)
- D-pad (`("dpad", dir)`, repeats after 400 ms every 150 ms). Camp/dialogs: the pad becomes keys
  (D-pad = arrows, A = enter, B/Back = esc, X/Y = minus/plus for memorising) - the camp already
  had full keyboard support. Inventory: D-pad = the stick. Field: nothing yet.
- Spellbook: the face button that opened it (`game.pad_book` = (character, hand), set when a tap
  opens a book) casts the chosen spell, or closes the book on ABORT SPELL; D-pad up/down
  (`gamepad.book_move`: memorised spells then ABORT, wrapping; offset 0/6 like the original),
  left/right = level tab. "On which character?": a face tap picks the row's character (X/Y the
  first, A/B the second; L2 changes row). Other face buttons do their usual thing (e.g. another
  caster's book opens instead, as a right click would).
- Flicks aim at things on the wall ahead: `Game.wall_targets()` lists the click points the
  original's wall_action would accept (decoration rects, a door's button rect, the wall itself
  for scripts/pry), from the same rect helpers as the hit tests. `gamepad.wall_target` picks the
  one within 50 degrees of the flick as seen from (88, 60) (low ones count as level with it);
  left/right now reach side switches and door buttons, else fall back to the floor ahead.

### Step 6: game controller, part 5 (done)
- Inventory: tap = use the item where it lies (`gamepad.use_slot_item` -> `actions.use_hand` with
  the inventory slot; our addition - the original only uses hand items; weapons are skipped).
  Hold = take/put/swap (taking moved from tap to hold). The plate (eat button) is a 28th stop
  for the cursor (`SLOT_EAT` = 27, `slot_rect` gives the button's frame); a face button there
  eats the held food (`Game.eat`).
- While a letter is open, a face tap = MORE / OK (`Game.parchment_next`).

### Step 7: game controller, part 6 (done)
- Outside the dungeon the pad is keys (`controllers.MenuPad`, `gamepad.menu_keys`): left stick /
  D-pad = arrows, A (or Start) = enter, B/Back = esc, Y = "delete". Used by the title (any key
  goes on), the intro (skips), the main menu (and its load menu) and character creation.
  `controllers.shared()` keeps one set of opened controllers for every screen.
- Character creation got arrow-key navigation where it had only letters or clicks (our
  addition, keyboard too): down from the bottom row frames PLAY (frame 20); REROLL / MODIFY /
  FACES / KEEP are a 2 x 2 of frames 21-24 (Enter presses); button frames are redrawn (not
  blacked out) when the frame moves and pulse yellow (`BUTTON_FRAME_COLOURS`, the original's
  frame colours vanish on the blue buttons); Enter = OK when modifying; names: up/down cycle the
  letter at the cursor (`NAME_LETTERS`), left/right move; the view screen takes "delete" (Y).
- Tests: `test_pad_menus` makes and starts a whole party with pad keys only, and drives the main
  menu.
- Not on the pad yet: the launcher (before the game window), typing a save game's name (the
  default name is used).
- Next: the "gambit/situation" spell commands.

### Step 8: compact camp menus and the journal (started)
- `camp.COMPACT` (default True, our addition): the camp's button menus (Camp, Preferences, Game
  Options) use FONT6 and 11-pixel buttons 12 apart (`_main_buttons`); `Button.draw` centres the
  small font. `SelectView` keeps the big font (its messages are laid out for it); text boxes,
  memorising etc. are unchanged. False = the original's layout and menu (no journal: a 7th
  big button would cover Exit). test_camp, test_camp2 and test_saveload run with False (they
  click at the original's places); test_journal covers the compact layout.
- The camp menu has "Journal" after Scribe Scrolls (`_camp_buttons`, value "journal", so the
  original entries keep their numbers). `Camp.journal()` shows `JournalView`: "Journal:", a page
  box (`PAGE`, drawn with key "ui/camp/journal_page" for a redraw), Exit; Esc/Enter/Exit/B go
  back. `JournalView.lines` is ready for text - the page is blank for now.
- Tests: `test_journal`.

### Step 9: journal - side quests (done); quests (to come)
- EOB1's special quests: one on each of levels 1-11. Every one ends the same way in the level
  script: `if not global flag N: message "special quest for this level!", sound 28, set global
  flag N` (N = level). So done-ness = `flags[17] & (1 << N)` (`journal.done`) - already in the
  original save. Level 12 sets global flag 12 too, but right before sequence 9 (Xanathar's
  death / the ending): main story, not a side quest. (The community lists a 12th "quest" -
  Xanathar's secret treasure area - but the data has no special quest there.)
- Where: `journal.quest_sites` follows every branch of a level's script from every square and
  lists the squares that reach the message (dagger carvings x4, idols x4, key niches x3, dart
  traps x12, levers x8, else one square). Baked into `SIDE_QUESTS` with our own hint texts;
  test_journal re-traces and compares.
- Discovery: `Game.mark_visited` (every step) -> `Journal.visit`: within 2 squares of a site
  writes the entry and shows "New entry in the journal: <title>." Saved in the slot extras
  ("journal": {"side": [levels]}).
- Page: tabs Quests / Side Quests (left/right or click), entries "[ ]/[X] Level N: Title" (done:
  yellow) with the hint (light blue), scrolls (up/down, or click the page's top/bottom half;
  little triangles show there's more). Quests says "Nothing written here yet." for now.

### Step 10: journal - quests (done)
The Quests tab: "Vanquish the Evil beneath Waterdeep" (from the start) and
"Lost Dwarves" (on meeting Taghor, Armun or the dwarven cleric), with
objectives added and ticked off (journal.MAIN_QUESTS). Facts come from
the original's global flags where there are any (so old saves show the
right state) and otherwise from Journal.events, noted as they happen:
npc.py (met Taghor/Armun/cleric, Shindia told of the potion, prince
freed), game.pause_script (a stone portal used after Armun gave the
medallion), Game.update_journal (the Dwarven Healing Potion - item type
6 - and the Wand of Silvias - type 48 value 5 - seen in the party's
hands or packs). Game.update_journal runs on each step, on picking up,
after any dialog/sequence and on opening the journal; it says "New entry
in the journal: ..." or "The journal has been updated.". tests/test_quests.py
plays the real conversations through.

### Step 11: the cleric's Others (done)
Anyone removed from the party (npc.remove_character_from_party: the
camp's Drop Character, or making room for a new member) goes to
game.reserve, their things still falling to the floor as in the
original; so do NPCs asked to join who didn't (npc_join_dialogue: the
raised dead, Taghor, Dohrum, Keirgar - declined, or Cancel at "only
six"; a declined Keirgar can be fetched there and taken to Armun). The dwarven cleric's menus get an
"Others" button while anyone waits (Heal Party / [Resurrect Dead] /
Others / Leave; after his rest or before Armun's been helped, his words
then Others / Leave); others_select lists names ten a page (Next,
CANCEL), asks who to drop when the party is full (they wait in turn).
A waiting character is a Character (saved in extras["reserve"] as the
original's 243-byte record, hex) or an NPC number (joins with preset
gear). Nobody waiting: the original's menus exactly. tests/test_others.py.

### Step 12: gambits (done)
gambits.py (pure): per character [condition, action] rules tried from
the top whenever the character is free (conscious, not paralysed, rest
over, nothing holding the game); the first that holds and can be done is
done, then GAMBIT_REST_MS (1 s) rest. Slots: one every two levels for
fighting classes and thieves (ceil(level/2)), one a level with mage or
cleric in the class; highest level of a multi-class; max 12.
Conditions: single / distant (2-3 squares, nothing closed between) /
multiple foes straight ahead (friendly monsters don't count); own HP <
80/50/30%; ally HP < 80/50/30% (worst off first), ally poisoned /
paralysed. Actions: left (inventory slot 0, the top hand box) / right
hand attack - melee only from the front row at a foe ahead, thrown and
bow/sling (with ammo) also distant, never empty-handed or at nothing;
any spell (needs it memorised, book/symbol in a hand, book not resting,
a free hand for touch spells; spells.cast_memorised casts from the slot
with a target, cast_spell(target=) skips "on which character?");
healing potion (Healing, else Extra Healing, from anyone's pack via
actions.drink_potion(drinker=); not on full health). Enemy conditions
target the foe ahead (spells cast as normal: missiles fly ahead; others
on the caster), HP the character, ally ones that ally.
UI: inventory page 3 (the page corner cycles items -> stats -> gambits;
pad L1/R1 step pages, L2/R2 characters): ON/OFF switch, gambits as
condition over action, 6 a page with arrows; clicking a field (or a pad
face button) opens a choice list (- none -, 12 lines a page, arrows,
BACK / pad Back). hud.draw_gambits_page / gambit_hit / gambit_field_rect;
Game.gambit_sheet (gambits.Sheet), gambit_click, inventory_page_step.
Saved in extras["gambits"] (and with the cleric's others). Character got
fields gambits, gambits_on, gambit_rest. tests/test_gambits.py.

### Step 13: TrueType shadows (done)
hud._shaded_text tags its three shadow draws (Font.draw(shadow=(dx, dy)) ->
the draw list's text op, index 10); with a TrueType font the compositor
puts them hires.SHADOW_PX (2) screen pixels off the letters instead of a
whole original pixel (6). FONT8.ttf (the big font) works like FONT6.ttf
wherever the game screen draws it (camp boxes, rest, load/save, original
camp layout); the main menu and character creation don't go through the
enhanced graphics yet.

### Step 14: main menu, character creation and NPC boxes in the enhanced graphics (done)
drawlist: History (a buffer drawn on bit by bit: its ops pile up, ones a
later opaque op covers are dropped, the same text drawn again replaces
the old, text printed in pieces is joined), attach/detach/history/
recorder(buf) (hud._recording and Font.draw use recorder), copy_region
(a copy between buffers carries the source's ops, shifted and clipped -
text ops got a clip, index 11 - or, if they don't give the source's
pixels, the pixels as a picture), replay (the ops at 320x200) and
verify (8x8 tiles where they differ from the frame).
renderer.ScreenPresenter: original look = scale as before; enhanced =
set_mode(320*SCALE, 200*SCALE), compose the ops (+ "raw" for any tile
verify finds), cached by frame; close() restores the caller's size
(game.py re-fetches `screen` after the main menu and chargen).
menus.run_main_menu / draw_main_menu: INTRO.CPS (keys
ui/menus/main_menu_background, ui/sheets/INTRO_CPS) + boxes + text noted
each frame. chargen.CharGen(record=True): histories for screen
(ui/sheets/CHARGEN_CPS), page2 (ui/sheets/CHARGENB_CPS) and the name
input's save buffer; _copy calls copy_region. npc.Context: canvas
history, font named FONT6, fills through hud._fill, the scroll through
copy_region; NpcView.draw copies the box with copy_region instead of raw.
So FONT6/FONT8 .ttf show everywhere. export_assets writes the sheets in
EOBPAL and ui/menus/main_menu_background. tests/test_hires_screens.py
(exact at 320x200, fonts used, sheets asked for).

### Step 15: replacement music (done)
music.py: MusicFiles (the hi-res folders' "music" folders; first folder
wins; .opus .ogg .mp3 .flac .wav; names case-insensitive) and Jukebox
(pygame.mixer.music, streamed, 600 ms fade-in; the same file asked for
again goes on; a file that fails is dropped and the original plays;
music off/on resumes the last). Cues: title/story/credits/waterdeep (each
falls back to "intro"), menu (our own cue, from run_main_menu - no file:
nothing changes), chargen (loops), finale (or "ending"); levels:
levelNN / levelN / dungeon (loop). audio.Player.song tries the file
first, else the original's music; stop_music(replacement=False) for the
original only; audio.use_music_files(dirs) (main, enhanced graphics only)
and audio.level_music(n) (Game._attach_level and play()). Checked:
pygame-ce 2.5.8 streams Opus. tests/test_music.py (fake mixer).

### Step 16: music volume (done)
Camp > Preferences: "Music volume: N%" under "Tunes are ON/OFF" (our
addition). Camp.menu: buttons whose value is in camp.STEPPED return
(value, +1) on click / Enter / right / plus (pad: A, D-pad right, Y) and
(value, -1) on right click / left / minus (pad: D-pad left, X); the menu
stays on the button. 10% steps, going round (100 -> 0, 0 -> 100).
audio.set_music_volume(percent) -> Player.set_music_volume: the
original's songs (each chunk's Sound volume) and the music files
(Jukebox.set_volume, pygame.mixer.music) alike; sound effects unchanged.
Kept in settings.json "music_volume" (read in audio.init).

### Step 17: boss music (done)
music/boss (or xanathar): Game.boss_fight() = level 12, Xanathar's
conversation done (npc.F_XANATHAR_MET) and he isn't dead (global flag
12). Game.update_music() -> audio.level_music(level, boss) (falls back
on the level's own music without a boss file); called on entering a
level, at the start of play() and after every dialog closes (the NPC
conversation is one), never once the ending has begun.

### Step 18: cooldown sweep (done)
Enhanced look (hud.layout "cooldown_sweep", on in EnhancedRenderer.LAYOUT,
off in ORIGINAL_LAYOUT): a resting hand (disabled_slots bit with its
timer) gets a ("cooldown", x, y, w, h, frac) op instead of the dithered
slot_grid - the compositor darkens the wedge hires.cooldown_polygon gives
(from (1 - frac) of the way round, clockwise from the top, to the top;
black at alpha 150, backends' shade_polygon). frac from
rules.hand_cooldown (of the whole 18 + 36 ticks, 9 hasted: the result
shows first, so the sweep starts two thirds full) and book_cooldown (the
book/symbol hand while BOOK_SLOT_DISABLED, 72 ticks). Unusable hands,
unconscious or paralysed characters keep the grey. The renderer's key
has _cooldown_key (48 steps a rest) so the sweep moves. Nothing is drawn
into the 320x200 picture for it. tests/test_cooldown.py.

### Step 19: dimmed unusable hands, trimmed faces (done)
Enhanced look: a hand that can't be used (two-handed weapon's off hand,
an unusable item, unconscious / paralysed) gets the cooldown darkness at
1.0 (no sweep) instead of the dithered grey. hud.layout "portrait_trim"
(EnhancedRenderer.LAYOUT: 15/6 original pixels = 15 at 1920x1200) clips
the party boxes' faces (and the disabled / dead overlays) at the left so
the box art's frame shows; _clip_rect and drawlist.replay round
fractional clips. music: "bossbattle" also names the boss music (the
user's file).

### Step 20: the wide layout (done)
The enhanced graphics' default screen (settings "layout": wide / wide_16_9 /
original; launcher Display > Layout; --layout). widescreen.py (pure): the
user's "New UI" design - VIEW (6x, under the gold frame), BOXES (party slot
i: left column 0/2/4, right 1/3/5; the third row only for a 5th/6th
member), ARROWS, CAMP, MESSAGE_BOX, MAP_BOX, INVENTORY (the user's art,
614x728 at 1303,60), BOOK (6x, beside the arrows over the map), the camp's
menus fitted into the view (5x), NPC/defeat box centred at the bottom
(1060 wide), letters fitted into the view, sequences over the view.
pieces(State) in drawing order; to_game / to_screen map clicks and the
pad's cursor (State from the game: present, inventory, book, dialog).
16:9 = the same with 60 rows cut top and bottom.
renderer.WideRenderer(EnhancedRenderer): composes the 320x200 frame at 6x
as before, plus the frame as it was before the camp / dialogs / letter
(_before_dialogs marks the drawlist; the "under" pieces use that, so a
menu isn't cut up into the view and arrows) and, with the inventory open,
the party's boxes drawn apart; then background, under pieces, frames
(darkened message / map boxes), the message history (TrueType-measured
wrapping, TEXT_SCALE 4), the automap (visited squares, the party's
triangle, the facing letter), over pieces; cropped for 16:9.
hud: layout "wide" -> inventory page keys ui/layout/inventory, stats /
gambits pages one filled background ui/layout/stats (text without back).
npc: the box keyed ui/layout/npc_box; clears and text backgrounds in the
box's colour become pieces of it (so the stone shows behind text); the
history merger steps over those pieces. ~6 ms more a frame.
Pictures cut from New UI.psd into hires/ui/layout. tests/test_widescreen.py.

### Step 21: wide layout fixes (done)
- Inventory (wide): the backpack's icons (slots 2-15) a pixel up and left
  (hud.WIDE_GRID_NUDGE; the user's art puts its slots 4-5 px off the
  scaled original's); the quiver gets the arrow item's icon (ICON_ARROWS
  16) since the art's quiver box is empty (the original's is painted).
- Automap: the facing letter top left, COMPASS_SCALE 7.
- NPC text wraps to the TrueType font's widths: hud.TEXT_WIDTH (set by
  EnhancedRenderer to Compositor.text_width; reset to None by
  ClassicRenderer), npc.Context._w in display/_print_line. A line with more
  letters than the original's font fits: recorded whole with its pieces
  (op[12]: [(text, x, clip)] - replay() draws those, each cut where its
  original-font letters stop) and the whole line's clip at the box's edge
  (op[11], for the compositor); the canvas gets the original-font pixels
  cut there. Pieces of a line join at either width (drawlist._ends); a
  piece's background clear starts after the previous piece's
  original-font letters (Context._back_from) so replay stays exact.
  _rect of a text op honours its clip (pruning works on clipped lines).
  backends: text_length.

### Step 22: stone buttons and windows, portrait, NPC/inventory (done)
- Blue boxes in stone (enhanced only): hud.stone(buf, x, y, w, h, draw,
  pressed) records a drawn box as one image op keyed STONE_BUTTON
  ("ui/layout/button", "9") if h <= 20, else STONE_WINDOW; pressed ->
  fx ("shade", 2). Used by camp.menu_box (all camp/menus.py windows and
  buttons; fill=False boxes stay as drawn), draw_box(key="stone"): the
  letter and its MORE, NPC conversation buttons, the gambit page's BACK
  and ON/OFF. The spellbook stays (its lines are drawn on FILL).
- Compositor: a key (name, "9") is a picture cut in nine (_nine): corners
  scaled together, edges stretched along, the middle scaled to cover and
  cropped. Frame width: NINE_EDGE (fraction of the picture's shorter side;
  button 0.08, window 0.06). Backends: new_clear.
  User art: "Plain Stone.png" -> hires/ui/layout/button.png,
  "PlainStone Large.png" -> hires/ui/layout/window.png.
- Image ops may carry fx ("nudge", dx, dy): the enhanced picture moved by
  fractions of a pixel (compose rounds x*s). The wide inventory's portrait
  (and dead/unconscious overlays) gets WIDE_FACE_NUDGE (-1.5, 0).
- An NPC conversation closes the inventory (game.pause_script "npc", when
  the dialog is shown); close_inventory also drops the gambit pick list.

### Step 23: letters full width, the spellbook's cooldown sweep (done)
- Letters: with a TrueType FONT6, parchment_pages wraps by measured width
  (wrap_text_to; the font kept in hud.LETTER_FONT by draw_parchment, as
  game.py pages without one). A line longer than the original's font fits
  is noted whole (clip at the text area's edge, op[12] cut at the last
  whole original-font letter - like NPC lines), _letter_line.
- The open spellbook resting after a cast: with layout cooldown_sweep a
  cooldown op over BOOK_AREA (71, 122, 105, 53) instead of the grey grid
  (draw_spellbook's caster=; renderer passes party[book.char]).

### Step 24: a Linux / Steam Deck build (done)
- build_linux.sh (any Linux, incl. the Deck): venv (BUILD_VENV), pygame +
  PyInstaller, EOB.spec -> dist/EOB-linux/ (EOB, EOB.sh, add_to_menu.sh
  writing a .desktop entry, eob_icon.png, hires/ unless NO_HIRES=1,
  README_STEAM_DECK.txt) and dist/EOB-linux.tar.gz (keeps exec bits).
- build_linux.bat (Windows, CRLF): runs build_linux.sh (CRs stripped) in
  Docker python:3.12-bookworm (glibc 2.36, safe for SteamOS) or else WSL.
- EOB.spec: the .ico only on Windows.
- launcher.pad_keys: a controller in the launcher (A = Space, Start =
  Enter/play, Back = Esc/quit, B nothing, D-pad/stick move); run() polls
  controllers.MenuPad.
- Not tried here: a real PyInstaller build (no PyPI from this workspace);
  the packaging was checked with a stand-in.

### Step 25: journal width, pad fixes, NPC text, inventory sides (done)
- hud.long_line(buf, f, line, x, y, room, colour, shaded): a line noted
  whole and cut at the box edge when it has more letters than the old font
  fits (letters and the journal); hud.wrap_room(text, chars, font): wrap()
  or, with a TrueType font, by measured width in chars * font.width.
  JournalView keeps self.font (set on draw) for lines().
- Pad: book_action leaves the pad to the inventory while it's open (the
  book stays visible beside it in the wide layout - D-pad moved the book).
- draw_row_select in the wide layout: a frame on each box's edge
  ("ui/hud/box_select"; hud._frame), as the row's two boxes are apart.
- Font.em (our addition): its TrueType replacement em times bigger
  (hires text_width/_ttf_text); npc.Context's FONT6 gets NPC_TEXT_EM 1.25.
- Wide: State.inventory_side - "left" for slots 0, 2, 4 (inventory_rect
  mirrors INVENTORY; the left column hidden), "right" otherwise.

### Step 26: journal page in stone, names with small letters (done)
- JournalView's page: hud.stone(..., pressed=True) - the darker stone
  (was key "ui/camp/journal_page").
- Names: chargen keeps typed letters as they are when recording for the
  enhanced graphics (CharGen.record), capitals otherwise (the original).
  game.play with an EnhancedRenderer: mixed_case_names(game) - all-capitals
  names of the party and game.reserve -> str.title (party.mixed_case_name);
  saved that way. FONT6's small letters are its capitals, so the classic
  look is unchanged.

### Step 27: save names (done)
- menus.edit_name keeps small letters when hud.TEXT_WIDTH is set (the
  enhanced graphics' font), capitals otherwise (the original).
- Enter on an empty name (a controller's A) saves under
  menus.default_name(game): "Level 3 8 Nov 11:12", "Lv12 28 Nov 11:12"
  when longer than NAME_MAX; an occupied slot keeps its name to Enter.

### Step 28: inventory taps, pygame-ce fallback (done)
- Inventory tap (pad): holding an item -> put/swap; empty-handed on an item
  of gamepad.USE_IN_PLACE kinds (book, symbol, food, letter, potion,
  wand) -> use it where it lies (scrolls not: reading one from the backpack
  crashed in _finish_scroll - now guarded too - so a tap takes them); anything else -> take it. Hold
  still takes/puts anything. use_slot_item returns True when it used.
- build_linux.sh: pygame only as a ready-made wheel (--only-binary),
  else pygame-ce (no compiling - SteamOS's Python 3.14 has no pygame wheel
  and no gcc). PyInstaller's "hook-magic" warnings: our magic.py shares
  python-magic's name; harmless.

### Step 30: "Any enemy" gambit (done)
- gambits.CONDITIONS gains ("any", "Any enemy") first: a hostile foe ahead
  at any distance foes_ahead() sees (1..DISTANT_RANGE). Target "foe".

### Step 31: more gambits (done)
- Conditions: undead (undead_ahead: type_flags & 4 in the square ahead),
  flank ("Enemy at side/back": none ahead, a foe left/right/behind ->
  target "flank:<turns>"; only the "face" action acts on it), hp10,
  selfpoison, ally10, dead (_dead: hp <= -10, not an elf), hungry (food <
  HUNGRY_FOOD 30, the hungriest incl. self), buffs (BUFFS: nobless/noprayer
  party effects 0x400/0x8000; noarmor 0x1, noshield 0x8, nohaste 0x10000,
  noevil 0x800 the character's) - only in_fight (a foe ahead or beside).
- Actions: best (hand0 then hand1), curepotion ("Antidote potion", potion
  value 8), eat (iron rations first, from anyone), face (turn the party),
  turn ("Turn undead": clerics/paladins with a holy symbol; ScummVM's
  spellCallback_start_turnUndead/turnUndeadHit with
  eob1_tables.TURN_UNDEAD_EFFECT taken from EOB.EXE at 159992 (140 bytes);
  level: cleric's, paladin's - 2; monster flag 0x10 = tried; 255 destroys
  (500 damage), else d20 >= value turns it (mode 0, spell_left 40, flag 8,
  steps away); message "%s uses the power to turn undead!", sound 95).
  Raise Dead (48) as a gambit only on the dead. Labels fit the page's
  fields (<= 18 / 17 letters).
- Not done: the original's automatic turning (turnUndeadAuto, levels 2 and 7).

### Step 32: stuck doors, the intro's size (done)
- SPECIAL_PRY doors (stuck: "force") were never done - a click only said
  "Nobody is able to force the door." Now Game.force_door (clickedDoorPry):
  the strongest conscious member (strength + ext), d20 < FORCE_DOOR_CHANCE
  [min(18, strength)] -> "The party forces the door.", both faces become an
  ordinary door (30 -> 8, else 18) and it opens; else "The party tries to
  force the door and fails." tests/test_force_door.py.
- The intro and title: on a 320x200 canvas (was 3x plus the map panel's
  room, so small and to one side); display.Display scales it to the window
  (sharp: the largest whole factor, smooth: fills). The canvas goes back to
  ClassicRenderer.window_size() for the main menu.

### Step 33: Quit Game -> the main menu (done)
- Camp > Game Options > Quit Game, Yes: game.menu_request (as after a
  defeat) - back to the main menu. (quit_game was set, but the camp closed
  as its generator returned, and the loop only checked it on an open camp,
  so nothing happened.) tests/test_camp_quit.py.

### Step 34: the intro redrawn with replacement pictures (done)
- sequences.SeqScreen(record=<hires.Pack>): pages keep drawlist Histories
  while one holds a replaced picture (live[] per page; load_bitmap snapshots
  with screen_keys(name) = screens/<STEM>_<EXT> / _CMP / _CPS; copies carry
  ops (copy_region), fills/lines noted, shapes as their pixels; a whole-page
  copy or clear passes/clears "live"; OPS_LIMIT 300 -> the page as pixels).
  Recording off (no live page): no cost. game.intro_pack(): the enhanced
  graphics with any screens/* file.
- play_fullscreen with record: renderer.ScreenPresenter at 6x - composed
  when a replaced picture is in page 0's ops, else the 1x frame scaled.
  crossfade with recording: SeqScreen.blend = ((frame, ops) before, after,
  t) -> ScreenPresenter.picture() both, backend.mix() (a real fade).
- drawlist.replay(region=): only that part (verify uses it) - copy_region's
  checks were the cost (worst step 1.4 s -> 0.13 s with all replaced).
- menus.INTRO_KEYS + screens/INTRO_CPS (the main menu's background).
  tests/test_intro_hires.py.

### Step 35: damage per turn on the stats page (done)
- actions.hand_damage(game, ci, hand): (least, most) of one attack against
  a small monster as combat.monster_damage works it: melee dice + item
  value + str_damage_bonus (fists 1-2 + strength); thrown (daggers): dice +
  value; launcher: its own dice + its value + the next ammo's value
  (_ammo_for; see step 36); None if the hand can't attack.
  damage_per_turn: both hands added; fists only with both hands empty;
  None -> "N/A". hud.draw_stats_page(dpt=) "DMG PER TURN" at y 131.
  tests/test_dpt.py.

### Step 36: bows and slings do their own damage (done)
- combat.LAUNCHER_DICE (True; our addition, as ScummVM's "AD&D rule
  enhancements" in calcDamageModifers): a missile fired from a bow or
  sling (Flying.weapon) rolls the launcher's dice and adds its bonus as
  well as the missile's. The original: an arrow's 1d1, a rock's 1d2.
  monster_damage(weapon=); flying_hits_monster passes fo.weapon.
  hand_damage follows it.

### Step 37: picking locks from the pack (done)
- wall_action (wall shapes, scripts), a click with nothing in hand ->
  Game.pick_lock(block) first: lock_of(block) reads the block's script
  (triggers offset to the next): hand-type checks E7 E1 <type> - lock picks
  28 with "lock has been picked" in it: "pickable"; picks that only ever
  fail ("failed lock pick attempt.") or keys (38) only: "unpickable".
  find_lockpicks: a thief (CLASS_FLAGS & 8) present and picks in anyone's
  slots (not the quiver). Pickable: the picks go to the hand, the script
  runs as usual (success, failure, breaking), unbroken picks go back.
  Unpickable: MSG_CANT_PICK at once. No thief/picks or no lock: as before.
  tests/test_lockpick.py.

### Step 38: rear and flank melee (done)
- actions.melee_reach(game, ci): for ci > 1 (the front rank still only
  strikes ahead) - the back rank (the last row with anyone in it: 2/3 in a
  party of four, 4/5 in six) at a hostile monster in the square behind;
  middle and back ranks at one beside (own side first: even slots left,
  odd right). melee_attack uses it (else STATUS_CANT_REACH as before);
  combat.melee(block=, facing=), closest_monster(facing=) for the way.
- gambits: _hand_attack lets a melee weapon swing for ci > 1 when
  melee_reach finds a foe; "Any enemy" holds for them as target "flank:0"
  (hand attacks only - no spells/turning at nothing ahead); "Enemy at
  side/back" + a hand attack works for the ranks behind too.
  tests/test_rear_flank.py.

### Step 39: the combat log (done)
- A blocked step: only the thump (MSG_BLOCKED no longer shown).
- combat.COMBAT_LOG / Combat.log(): melee "X attacks. Misses." / "X hits
  the Kobold for 5 hp." (actions.use_weapon), missiles "X's arrow hits /
  misses the ..." (flying_hits_monster), spells' damage "Hits the ... for
  N hp." (damage_monster's default line), "The ... is slain!" (death
  spells), "... is destroyed!" (turning); kills "X kills the Giant
  Spider. 5 xp" (each living member's share) or "The ... dies.".
  damage_monster(by=, line=); Monster.killed_by; Combat.last_caster set on
  casting (spells). Monster names: combat.MONSTER_NAMES by the level's
  monster_sets picture file (m.shape), else the file's name title-cased.
  tests/test_combat_log.py.

### Step 40: monsters' blows, why attacks fail, the log's switch (done)
- resolve_attack: "The Kobold hits X for N hp." / "The Kobold misses X." /
  "X's stoneskin stops the Kobold's blow."
- Why: monster_damage notes Combat.last_note ("resists" ordinary weapons:
  halved, " (it resists ordinary weapons)"; "evades" the magic: 0). melee:
  "miss" or "hit0" (landed, no harm; last_reason). Lines: "X hits the
  Kobold, but does no harm.", "The Kobold evades the magic.", missiles the
  same. Spells (spell_damage_monster): saved -> "Hits ... (it resists,
  half)." or "The Kobold resists the spell."; evaded -> "evades the
  magic."; status spells (status_hit) likewise.
- Preferences: "Combat log is ON/OFF" (value 5, after Sounds) ->
  combat.COMBAT_LOG, saved as settings combat_log; loaded at start-up.

### Step 41: the pad chooses a spell's target; B leaves the inventory (done)
- book_action while b.casting: game.pad_target (starts on the caster) -
  D-pad moves it (target_neighbour: left/right that column, up/down the
  next row with anyone, empty places skipped), A casts on it, B aborts.
  Drawn as hud.draw_target_select (a frame on that box, "ui/hud/box_select")
  instead of the row frame; in the hud key. (Was: a face button picked
  the pad row's character by column.)
- inventory_action: B (tap or hold) closes the inventory - on the gambit
  page an open choice list first.

### Step 42: rule fixes (our fixes, no switch - as EOB2 / ScummVM's AD&D option) (done)
- Fear wears off: monsters.walk counts spell_left down while flag 8 is set
  (fear: 20 steps, turn undead gambit: 40) and clears the flag at 0. EOB1
  never cleared it.
- combat.character_hits: the weapon's magic adds to hit when its type's kind
  (extra & 0x7F) is 1-3 - any melee weapon, missile or launcher. EOB1 tested
  the item *type* number 1-3 (long sword, short sword, orb).
- rules.level_hit_points: a multi-class character's share keeps the
  remainder in c.hp_carry for the next level (saved in the extras sidecar:
  "hp_carry" for the party, per reserve entry too).
- Elves +1 to hit with long/short swords (types 1, 2) and arrows fired from
  a bow (type 7): character_hits(..., weapon=) - flying_hits_monster passes
  fo.weapon.
- rules.damage_check_item_type: only kind 2 (missiles: darts, daggers,
  spears, arrows, rocks) use their dice when thrown; a thrown bow or sling
  (kind 3) does 1.
- Turn undead stays a gambit only (no automatic turning).
- Display: renderer._stats_key (everything on the stats page, damage per
  turn included) is in the hud key, so the page redraws when strength
  (strength_ext too), levels or the hands' weapons change.
- tests/test_rules_fixes.py.

### Step 43: autosave, the log, rest until healed, item descriptions, rumble, ALL gambits, hints (done)
All "our addition".
- Autosave: Game.change_level sets autosave_due; the main loop then calls
  saveload.auto_save (AUTO_SLOT = NUM_SLOTS + 1, saves/AUTO.SAV, named
  "Autosave (level N)"). The load menu shows an Autosave button beside the
  quick save's (menus.AUTO_BUTTON; both: "Quick" / "Auto"); latest_slot
  (Continue) counts it. game.AUTOSAVE switches it.
- The log: Game keeps MESSAGES_KEPT (120) messages; the journal has a third
  tab, Log (camp.TAB_LOG), opened at its end (JournalView.show_tab).
- Rest Until Healed (camp menu, value "rest_healed"): rest_party(until_healed=True)
  - the healers heal and the rest goes on without asking, the hours pass
  REST_FAST (8) times as quickly. Poison and starving still ask.
- iteminfo.py: describe(game, ci, item) - up to three lines (name and who
  it's for; dice / armour / food; "X can't use it." or the damage a turn
  with it in hand against now). Only known magic counts. Game.shown_messages
  adds them (yellow) after the messages while an item is looked at on the
  inventory page: the pad's slot, the slot under the mouse (Game.hover), or
  the held item. The renderers draw shown_messages (renderer._shown).
- items.name: scrolls (kinds 9, 10) name their spell, identified or not:
  "Mage Scroll of Fireball" (ItemWorld.scroll_name).
- Rumble: Game.on_character_damaged sets game.rumble (RUMBLE_HIT, or
  RUMBLE_DOWN when the character falls); the main loop plays it
  (Controllers.rumble). Preferences: "Rumble is ON" (settings "rumble").
- Gambits: an ALL OFF / ALL ON button under the gambits (hud.GAMBIT_ALL;
  the sheet's last cursor stop, Sheet.all_field) - Sheet.toggle_all: all
  off if anyone's are on, else all on.
- Rumble's and the buttons' preferences are Game class attributes (they
  outlive a loaded game).
- Experience: Game.award(per_level) - XP_PICK_LOCK (60) / XP_FORCE_DOOR (30)
  times the dungeon level, shared by the party, "Each gains N xp." A picked
  lock is known by the script's text (PICKED_TEXT, in Game.show).
- PageUp / PageDown (level skip) only work in god mode.
- tests/test_step43.py; test_journal, test_gamepad, test_force_door updated
  (the camp menu's new line, the award's message).

### Step 44: the controller's buttons on the hands (done)
- The hint line of step 43 is gone (nothing over the view). Instead, small
  symbols on the hands of the controller's row say which face button uses
  which: gamepad.hand_buttons(game) -> {(character, hand): "a"/"b"/"x"/"y"}
  (from FACE_BUTTONS; empty with the inventory, a camp menu or a letter
  open, while choosing a spell's target, or when the pad isn't in use);
  hud.draw_hand_buttons / draw_button draw 7x7 pictures in the hand box's
  top right corner (hud.button_pixels: Xbox letters on coloured discs,
  PlayStation shapes on dark ones). Replacement pictures:
  "ui/hud/button_xbox_a" ... "ui/hud/button_playstation_y" (a = bottom /
  cross, b = right / circle, x = left / square, y = top / triangle).
- Preferences: "Buttons: Xbox / PlayStation / not shown" (Game.pref_buttons,
  settings "buttons"), in place of "Button hints are ON".

### Step 45: Rest Party for spells only (done)
- Rest Party (camp.rest_party, until_healed False) now rests only until
  the spells are learnt: no healers question, no "still injured, rest on?"
  (Rest Until Healed does the healing). Nothing to learn: S_NO_SPELLS at
  once (after the monsters check); done with someone still hurt:
  S_SPELLS_BACK. The hours' natural healing and food still happen.
- Bug: Camp.need_rest (set by memorising) was never cleared, so leaving the
  camp always said "Your party needs to rest to gain spells." The original
  clears it after a rest (gui_eob.cpp, 0x8001); ours sets it to
  spells_to_learn() after any rest, so a rest cut short still warns.
- test_step43 covers both.

### Step 46: R2 moves the row up (done)
- Field: R2 = gamepad.next_row(game, -1), the row above with anyone in it
  (round to the last); L2 still goes down. (Inventory: L2/R2 still change
  character.) test_gamepad.

### Step 47: extra portraits (done)
- A picture in the hi-res folders named as an original portrait with a
  letter after it - portraits/characters/portrait38b - is another face in
  character creation (enhanced graphics only). hud.find_portrait_variants
  (pack keys) -> hud.PORTRAIT_VARIANTS {38: ["b", "c"]}, set by game.main
  (game.portrait_variants) after the graphics are chosen.
- The character keeps portrait 38 and Character.portrait_alt = "b" (saved in
  the extras sidecar: "portrait_alt" for the party and per reserve entry).
  The original's save record has 38, so the original game and our original
  graphics show portrait 38.
- hud.face_shape(hud, portrait, alt) / character_face(hud, c): the original
  portrait's pixels under the key ".../portrait38b", with ".../portrait38" as
  its fallback key; used by the character box, the inventory face and
  character creation (CharGen._face).
- CharGen.face_list(): (portrait, letter) for the 44, each followed by its
  extras; next_free_face counts in it (the sex ranges and "someone has it"
  rules as the original's, by portrait number / exact face).
- export_assets' README says how to name them. tests/test_portrait_variants.py.

### Step 48: pad gaps, the book's button, automap marks, spell traps (done)
- Load menu: with both a quick save and an autosave (side by side), left /
  right move between them (down already went Quick -> Auto -> Cancel).
- Memorise / pray: down past the last spell highlights Clear (ListView
  highlight 0); A / Enter there clears the page; up goes back.
- Spellbook: game.pad_book = (character, hand, face button). While the book
  is open that face button is the book's on any row (gamepad.book_action):
  tap casts the chosen spell or, on ABORT SPELL, closes; hold closes. Its
  symbol is drawn after ABORT SPELL (hud.draw_spellbook pad_button=,
  renderer._book_button) and left off the row's hands (hand_buttons). The
  book closed: pad_book is cleared on the next pad action.
- Automap marks (Game.map_marks -> {block: MAP_ITEM 1 | MAP_TODO 2};
  renderer.MAP_MARK_COLOURS light blue / blue / purple, in the classic map
  panel with the automap on and in the wide automap):
  - items: a visited square with an item on the floor (pos < 4);
  - to do: script.wants_item - a new script decoder (script.decode, the
    ops' lengths as the handlers') finds trigger blocks whose part of the
    script tests an item (in hand: type or which; on a square) and changes
    the level (wall, door, item, flag) - locks, sockets, altars, plates;
    plus stuck doors (SPECIAL_PRY faces). Done when the block's script, run
    by a click / drop / hit, changes a wall (Game.run_script compares the
    faces; flags alone don't count - some scripts note any click).
    Game.solved {level: blocks}, saved in the extras ("solved"). A wall
    block's mark goes on visited neighbours whose face toward them is
    decorated, special or a door.
  - Saves from before have nothing marked solved: a lock opened then
    shows as to do until its script acts again.
- Spell traps: script op_launch with -33 (a spell) did nothing ("spells not
  implemented"); now magic.launch(host, -1, kind, block, startPos, dir) as
  the original's launchMagicObject(-1, ...). Levels 7-10 and 12 have them
  (e.g. level 9's plates at 457, 524, 550 ... fire at the party).
- tests/test_step48.py; test_gamepad (pad_book has the button).

### Step 49: the book's symbol by its line; the chosen character's frame (done)
- hud.draw_spellbook draws the controller's symbol after the chosen line
  (the spell a tap casts) or after ABORT SPELL when that's chosen.
- hud.draw_target_select: a double frame - the outer in its colour
  (yellow), an inner white one ("ui/hud/box_select_inner") - brighter.
- Camp "which mage / cleric?" (Camp.frame_char): the original's blinking
  frame was drawn straight into the picture at the original box places,
  so the enhanced graphics and the wide layout lost it; now
  draw_target_select with the blinking colour outside. The pad / keys
  already moved it (left/right/up/down, A picks).
- test_step48 covers them.

### Step 50: the Identify spell (done)
- A new 1st level mage spell, every mage's (our addition). Numbering: in
  the mage lists (spellbook, memorised slots, MAGE_LIST, MAGE_LEVELS) it is
  26 - the original's stop at 25; as a spell (SPELLS, casting, gambit keys
  "spell:53") it is 53, after the original's 52 (mage 26 + nothing would be
  cleric 1, Bless, in the old "n + CLERIC_OFFSET" arithmetic).
  spells.spell_number(book_type, n) / list_number(spell) convert; used by
  click_line, use_scroll, cast_memorised, the camp's rest messages, gambits.
- SPELLS[53]: flags 0x20 | 0x80 (on whom?, sparkles), Detect Magic's sound.
  _start_identify -> inventory.identify_items_of(game, target) (the Orb of
  Knowledge's identify_party_items, for one) + "X's items are identified."
- Every mage knows it: the memorise screen adds spells.IDENTIFY_KNOWN to
  mage_spells_known (never stored - the original's bits stay its own).
- Saves: a memorised Identify is 0 in the original's record (the original
  game would read 26 as nonsense) and kept in the extras ("identify":
  [[slot, value]] per character, per reserve entry); restored on loading.
- tests/test_identify.py; test_gambits classifies spells by list_number.

### Step 51: the ending after a fight; spears and halberds reach (done)
- The ending: combat.kill of Xanathar (type 21) said "(The ending is not in
  yet.)". As the original (killMonsterExtra -> _playFinale ->
  seq_playFinale) it now sets game.finale_due; the next update runs
  Game._finale: the finale music, sound 20, Piergeiron's letter (TEXT.DAT
  51, with the twelve-bonus names and password), then the main menu.
  _finale runs once (a script's Xanathar death scene calls it too).
- The final save (step 52): Game._finale writes saveload.final_save -
  saves/EOBDATA.SAV, the original's own save file (our saves already use
  its format), for Eye of the Beholder 2's party import (copy it into
  EOB2's folder, or import it in ScummVM). An item in hand goes into a
  free pack slot first (the import keeps only what's carried). The
  message lines say where it is (MSG_FINAL_SAVE).
- Reach (our addition): actions.REACH_TYPES = (9 spear, 10 halberd). In
  the middle rank melee_reach(game, ci, item) tries ahead (past the front
  rank), beside (own side first), then behind (past the back rank). A
  middle-rank spear thrusts (melee) when a foe is in reach instead of
  being thrown; with none, it's thrown as before. Front rank spears still
  throw (the original). Gambits pass the hand's item (any-enemy, hands,
  _melee_only).
- tests/test_finale_reach.py.

### Next goals (from the user)
EOB1 is finished. Next: merge Eye of the Beholder 2 and 3 into this build (a trilogy rebuild).
The design is `docs/TRILOGY_DESIGN.md` (approved); the plan for its steps A and B is
`docs/superpowers/plans/2026-11-22-trilogy-steps-a-b.md`.

### Step 53: the trilogy build, step A - one engine, told which game it runs (done)
- No change to how EOB1 plays (the whole suite, and test_hires' pixel-exact check, pass).
- New package `games/`: `GameDef` (id, title, short, tables, num_levels,
  final_monster_type, save_size, recognise, marker_file, launcher_palette, playable),
  `REGISTRY`, `select(id)`, `current()`. `games.T` is a plain namespace holding the
  current game's tables; `select()` refills it, so read `T.NAME` when code runs - never
  copy a table at import time.
- `eob1_tables.py` moved to `games/eob1/tables.py`; every `import eob1_tables as T` is now
  `from games import T`.
- EOB1's numbers now come from its GameDef: the level count (game.py's level links, the
  launcher's start level, `amiga.all_files()` - was `ALL_FILES`), Xanathar's type (combat:
  the ending), the save size (saveload's checks of a file), the data-folder check and the
  launcher's search for it.
- Kept on purpose: `saveload.NUM_LEVELS` / `SAVE_SIZE` and party.py's 12-level loop are EOB1's
  save FORMAT (commented so); EOB2's format gets its own code (trilogy step E9).
- The rest of the EOB1 tables (spells, monsters, NPCs, sequences, journal, party) move into
  `games/eob1/` in the EOB2 step that first needs each of them.
- `EOB.spec` lists the new modules (a test checks it does). tests/test_games.py.

### Step 54: the trilogy build, step B - choosing the game (done)
- EOB1 plays as before. EOB2 is known but not playable yet (`GameDef.playable = False`).
- `games/eob2/`: its GameDef (16 levels, the 46,891-byte save, recognised by LEVEL1.INF +
  DUNG.VCN + FONT6.FNT and no EOBDATA1.PAK). EOB1's folder check now also needs BRICK.VCN -
  EOB2's folder has a PLAYFLD.CPS and FONT6.FNT too and was accepted as EOB1's.
- Settings: `game` (the last played) and `data_dirs` ({game: folder});
  `settings.data_dir_for(cfg, game)` (EOB1 also reads the old `data_dir`, which is still
  written for older versions), `settings.remember_data_dir`.
- `--game eob1|eob2`; an unplayable game says "<title> isn't playable yet." and exits (2).
  `--data-dir` is the chosen game's folder (`game.launcher_cfg`).
- Saves per game and the one-time move of old saves (3.7). Hi-res look-up order and
  `tools/sort_hires.py` (3.4a).
- The launcher: a "Game" row at the top of the right box (now headed "Options"); the title
  is the chosen game's; the Files box shows that game's folder and only accepts a folder
  that is that game's ("That isn't EOB 2's folder."); the start level follows its level
  count; Play on an unplayable game says so instead. Switching game re-reads its saves and
  Amiga files (Amiga sound turns to AdLib where there are none). It opens on the chosen
  game's folder, else on another game's that has one, else asks for files.
- Tests: test_save_dirs, test_hires_dirs, test_launcher_games; test_games and test_launcher
  extended. Pictures: tests/_out/launch/launcher_games.png.

### Step 55: the trilogy build, step C - the Amiga files (done)
- `tools/adf_extract.py OUT IMAGE...` reads AmigaDOS disk images (OFS/FFS), disks in order;
  damaged chains (loops, blocks past the end) end that file and are reported, never hang;
  a name on two disks with different bytes keeps the first and says so; Workbench folders,
  .info icons and Amiga programs (hunk header 000003F3: the game, installers, a crack intro,
  EOB1's Council.Cps) are left out.
- Run on the user's disks (EOB1 1, 2, 3[a]; EOB2 English 1-4): 153 files in
  `OriginalAssets\EYE\amiga`, 259 in `OriginalAssets\DARKMOON\amiga`. EOB1's Amiga sound
  files already in EYE are byte-identical to the disks'. EOB1 disk 3's plain dump is damaged
  (DROWELF.CPS empty, two Xanathar pictures cut short); [a] and [h SKR] agree.
- `formats.decode_amiga_cps` (Screen_EoB::loadBitmap): the PC's CPS header and LCW, then 5
  bit-planes (Screen::convertAmigaGfx) -> 320x200 indices 0-31; palettes as
  Palette::loadAmigaPalette (EOB1: the 64 bytes after a 40,064-byte picture, colour 0 black;
  EOB2: in the header). Not a picture (not a CPS, or a CPS of sound data) -> ValueError.
  `amiga_planar_to_chunky`, `amiga_palette`. Looked at: COUNCILA/COUNCILB (the council
  ending's pictures) and EOB2's PLAYFLD decode correctly.
- `assets.read_amiga_file(dir, name)`: `<dir>\amiga\` first, then the game folder (EOB1's
  set-up so far). The Amiga sound reader (audio.Player, the launcher) uses it.
  `read_game_file`'s subfolder search now skips `amiga\` (Amiga files share many PC names).
- EOB2's Amiga-only pictures (design question 1): PLAYFLD2-4, INVENT2-4, BORDER2-4 are
  pixel-identical copies; OUTTAKES1-3 and TELEPORT are sounds; WESTWOOD1-4 are the Amiga
  intro's logo frames. So there's no extra art to choose; the PC's 256-colour pictures are
  better than the Amiga's 32-colour ones (compared: EOB2's play screen).
- Tests: test_adf, test_amiga_gfx.

### Step 56: the trilogy build, step D - EOB1's council ending (done)
- As the Amiga version (ScummVM seq_playFinale -> EoBAmigaFinalePlayer): Piergeiron's letter
  first, then - after it's read - the council of Waterdeep, full screen like the intro: the
  council at the table ("Perhaps you have captured a sewer rat?"), the beholder's eye on the
  table, the inspection, the apology, the councillor's thanks, the handshake ("Come sit down,
  tell us of your adventure."), "Thus begins a legend.", waiting for a key. Any key, click or
  controller button ends it; then the main menu.
- Only when the game folder's `amiga\` has COUNCILA.CPS, COUNCILB.CPS and TEXT2.CPS (step C)
  and they decode (`sequences.council_available`); otherwise the letter alone, as before.
- `sequences.council(s)` (class `_Council`: start/entry/delivery/inspection/surprise/
  congratulation, animateCouncil1/2, playDialogue) with ScummVM's tables from
  `eob1_amiga.h`; `sequences.fade` (Screen::fadePalette: a fade of `delay` lasts delay/60 s);
  `SeqScreen.load_amiga_bitmap` (palette 0 = `base_palette`), `SeqScreen.shape_of` (the pages
  pair up as in VGA/Amiga: _pageMapping[i] = i & ~1). The finale song restarts as it begins
  (snd_playSong(0)). About 75 s before the final line.
- Camp > Preferences: "Council ending is ON/OFF" (only when the files are there); settings
  `council_ending` (default on). The Preferences' lines and toggles are now
  `camp.preference_labels` / `toggle_preference`.
- `game.play_council` runs it from `main()` when `play()` returns "menu" for a finished game.
- Enhanced graphics: the pictures are recorded as `screens/COUNCILA_CPS`, `COUNCILB_CPS`,
  `TEXT2_CPS`; `export_assets.py` exports them (in their 32-colour palette) when `amiga\` has
  them, so they can be redrawn.
- Design correction (logged): the design said the council would *replace* the letter; the
  Amiga plays it *after* the letter, so that's what we do, and the setting turns the council off.
- Tests: test_council (files, fades, the whole run with a fixed seed, frames in
  tests/_out/council/), test_council_flow (main(), the setting, the Preferences line, the export).

### Step 57: the council always; however Xanathar dies (done)
- The user's choice: no switch for the council - it always follows the letter when its files
  are in `amiga\` (the "Council ending" Preferences line and the `council_ending` setting are
  gone; an older settings file's value is ignored).
- Checked that every way of killing Xanathar ends the game the same way (letter, then back
  out of play(), then the council): killed in a fight (combat.kill -> finale_due), by a spell
  that gets through (he evades "magic" spells - evasion 100, as the original), crushed in
  level 12's trap - the party steps onto (28,16) while he stands on (28,17) (oeob_sequence 9
  -> the Xanathar-death cutscene -> _finale) - and the Wand of Slivias pushing him there first.
  They all did already; tests/test_xanathar_endings.py keeps it so.

### Step 58: the trilogy build, step E1 - EOB2's levels load (done)
- **EOB2's LEVELn.INF** is read by `games/eob2/levels.py` (`parse_level_file(raw, name)`):
  one `LevelInfo` per sub-level. The layout is in the module's docstring: a chain of
  sub-level records (maze, wall set, palette, sound, two doors, monster sets, monster types,
  walls, timed scripts), then the script node (the monsters the level starts with, the
  script, the triggers with 16-bit flags). A damaged file raises ValueError naming the level.
- **Sub-levels:** levels 1, 3, 7, 8, 11 and 16 have two. `load_level(data_dir, level, sub=0)`
  applies every earlier sub-level's walls first, as ScummVM's loadLevel; `Level.sub`. Four
  levels borrow a maze: 6 uses LEVEL5.MAZ, 14 LEVEL12, 15 LEVEL14, 16 LEVEL15.
- **New in `LevelInfo`** (EOB1 leaves the defaults): `sub`, `palette_file`, `sound_file`,
  `doors` (DoorDef: `Level.apply_info` toggles their frames' flag 0x02, toggleWallState),
  `monster_decorations`, `monster_props` (MonsterProps per type), `script_timers`.
- **Per game:** `GameDef.parse_level` (EOB1's wraps `parse_level_info`), `GameDef.start`
  (EOB2: level 4, (11,5), facing south), and `T.WALL_FLAG_PRESET` (moved from assets.py;
  EOB2's door frames 13-17 lack flag 0x02). `assets.load_level_infos` asks the current game.
- **Parked monsters:** both games' data place monsters at block 0 or inside rock for scripts
  to bring in later (EOB2: 6:870, 7:17, 8:555, 9:89; EOB1: level 9 block 244).
- **`tools/render_maps.py --game eob2 DATA OUT`** draws every level from above (rock grey,
  walls white, doors yellow, the level's own walls cyan, triggers red, monsters green, the
  start blue) and a sheet of them all, `maps.png`. Looked at: all 22 maps are closed
  dungeons. Tests: test_eob2_levels, test_eob2_maps (skip without EOB2_DATA).

### Step 59: the trilogy build, step E2 - EOB2's view (done)
- **Checked against ScummVM itself**, byte for byte (section 5.3): 2,755 EOB2 views and 1,460
  EOB1 views, all identical, with every level's palette.
- **Found in EOB1 by the new check (our fix):** past the map's edge the original's square
  numbers run on modulo 1024, so a view out of the map shows its other side (EOB1 level 4,
  square (30,0) looking north); we drew rock. Only the view changed; walking off the edge is
  still blocked (a question for the user). EOB1's items and monsters already matched.
- **EOB2's view:** `games/eob2/tables.py` gains the view tables (most are EOB1's; door
  positions and scales, item and flying-object shape maps are EOB2's), teleporter wall 44,
  item counts. What EOB2 does differently, as table values or data, not game checks:
  sprites on odd columns (`T.EVEN_COLUMNS`), door-frame rows, item sheets (8 per column,
  smaller sizes shrunk and shaded by `scaleShape`), the doors from the .INF (`DoorDef`; three
  kinds, `drawDoorIntern`), the wall of force (wall 74), monsters' types from the sub-level
  (`monster_type_from_props`), their three colourings (`generateMonsterPalettes`) and
  decoration sprites (`.DCR`), the size-1 placing rule. Sprites keep 16 colours
  (`assets.encode_16_colours`, as `encodeShape`). CPS compression method 3 is read.
- **Sub-levels:** `load_level_graphics(info, earlier=...)` replays earlier sub-levels'
  decorations as `initLevelData` does. A sub-level's views start without the level's
  starting monsters (they belong to its main part).
- `monsters.MONSTER_TYPES` became `monster_types()`, read per game when asked.

### Step 60: the edge wrap, and the trilogy build's step E3 - EOB2's level scripts (done)
- **EOB1 at the map's edge (the user's choice: as the original).** `Level.ahead` steps as
  `calcNewBlockPosition` does (square + offset & 0x3FF, on 32 x 32 maps): the party's steps,
  the wall ahead, a reach weapon, flying items and "can the party see it" all wrap, as the
  view already did. In EOB1's data no crossing is walkable or clickable, so play is the same.
- **`GameDef.rules`** (design 5.1): `script_v2`, `script_timer_event`,
  `timer_frees_monster_slot`, `replace_monster_v2`, each citing its ScummVM branch. Shared
  code asks the rules, never the game's id.
- **EOB2's commands** (`script.py`): the command range -1 .. -30, the `_v2` handlers
  (move with levels, messages from the script's string table with a character's name,
  damage with saving throws, the new condition codes `cmd + 50`, level and sub-level
  changes, monster sets, items, delay, redraw, dialogues, special events). `walk()` reads a
  whole EOB2 script: in all 16, every trigger and jump lands on a command.
- **The game as EOB2's host:** `change_level(..., sub)` keeps a level's state across its
  sub-levels; EOB2's timers (each on its own clock, event 0x80); `load_monster_set`;
  EOB2's `replaceMonster`; the movement tables (E4 checks them).
- **Script dialogues** (`scriptdialog.py`, on npc.py's dialogue box): pictures in the
  BORDER frame, TEXT.DAT texts, buttons; "choose a character", a level gained, items given
  up, the lightning column, the walls reloaded.
- **Stress test** (`tests/stress.py --game eob1|eob2 [--quick]`): EOB2 12,016 runs, 0
  errors; EOB1 6,968 runs, 0 errors (as before). Left, and reported: EOB2's NPC encounters
  and special events 3 and 4 (step E6), its sequences (E8). `test_eob2_stress` runs the
  quick version.

### Step 61: the trilogy build's step E4 - EOB2's monsters and combat (done)
- **Two more rule flags** on `games.Rules`:
  - `monsters_v2`: `sprites_eob.cpp`'s `GI_EOB2` branches;
  - `combat_v2`: `eobcommon.cpp`'s combat branches.

  **A per-game hook,** `GameDef.kill_monster_extra(game, monster) -> remove?`: EOB1's ends the
  game on Xanathar; EOB2's is Dran's.
- **The monster data:** `MonsterType` gained `immunity_flags`, `remote_weapon_change_mode` and
  `remote_weapons` (EOB1's types: none). `Monster` gained `cur_ranged_weapon`.
  `Level.plain_door(wall)` is the original's `_wllShapeMap[w] == -1`. No `.INF` in either game
  names walls 3-7 or 13-17, so every such door is plain.
- **Movement (EOB2):**
  - Monsters start 1d3 steps from a ranged attack.
  - A monster arriving on a square runs its script with 0x200; one leaving it (dying too)
    runs it with 0x400. Scripts set off by monster scripts nest at most 4 deep (our fix: the
    original has no limit).
  - Medium monsters pair up by `MONSTER_MEDIUM_POS`; big ones never share.
  - Next to their target, monsters take the diagonal table's step (`MONSTER_STEP_DIAG`) or
    turn.
  - Caps 0x800: strikes the party on any side without turning.
  - Caps 0x1000: opens plain doors; type 1 with caps 4 smashes them (wall 72).
- **Ranged attacks (EOB2):** each type's own weapon list, used in turn or at random:
  - item templates thrown;
  - the mind blast (20);
  - spells (0-19): step E5. Until then they're noted and the monster fights hand to hand.
- **Hitting and being hit:**
  - EOB2 only: immunities 0x200 and 0x1000 need a +1 or +2 weapon; 0x100 halves ordinary
    weapons; damage of a kind the monster ignores (the immunity table) is 0.
  - The to-hit bonus is from party effects 0x8400 and the character's 0x1000.
  - A stoned monster crumbles to dust; random drops are 1 in 10.
  - "BASH" (-5) for a fist or a cleric's weapon at a cobweb, with every breakable side of
    that square torn down.
  - Rules only EOB2's data can set off are in the shared code: caps 0x2000 explodes, 0x4000
    strikes several characters, 0x8000 petrifies; immunity 0x2000 scales damage by the
    weapon's magic.
- **Dran:** on level 16's second sub-level he becomes the dragon (150 hp). The
  transformation picture and the finale are step E8. Until then they are noted, and killing
  the dragon removes it.
- **Tests:**
  - `test_eob2_monsters` (55 checks) and `test_eob2_fight` (the party kills level 4's wolf,
    as `test_combat` on EOB1).
  - `stress.py --fights`: every level's first three groups fought for 300 updates. No
    square is ever over-full or mixed by a monster moving in (level 9 begins with two big
    monsters on square 547, as the data has it). 38 fights, 0 errors.
  - Script stress: EOB2 12,016 runs and EOB1 6,968 runs, 0 errors, as before.
- **Left for later:**
  - monsters' spells, turn undead, stoned monsters' overlay and EOB2's "attacking ends
    invisibility" effect number (E5);
  - Dran's transformation and the finale (E8);
  - `cur_ranged_weapon` in saves (E9);
  - EOB2 monster names in the combat log (E11).

### Step 62: the trilogy build's step E5 - EOB2's spells (done)
- **The spell tables are each game's** (`games/<game>/tables.py`):
  - names, the mage and cleric lists and their levels;
  - flags, timings, sounds;
  - magic objects, wand spells, the burning hands / cone of cold squares, explosion colours;
  - memorising tables (`NUM_SPELLS_*`, `NUM_SPELLS_STRIDE` 5 / 8), prayable spells, rest's
    heal spells;
  - the book's layout (`BOOK_COORDS`, `BOOK_PAGES` 5 / 6);
  - and, by name, which function each spell runs (`SPELL_START`, `SPELL_END`, `SPELL_HIT`).

  EOB1's moved unchanged (a SHA-1 of the old tables is pinned in `test_games`). EOB2's come
  from `eob2_dos.h`; its 1750-byte spell property table is parsed as
  `DarkMoonEngine::initSpells` does. The old module names (`spells.SPELLS`, `MAGE_LIST`,
  `magic.MAGIC_OBJECTS`, `hud.BOOK_TAB_BUTTONS`, ...) still answer, for the game selected.
- **`Rules.spells_v2`** (`magic_eob.cpp`, `gui_eob.cpp`, `items_eob.cpp`'s `GI_EOB2` branches).
- **The book:** six numbered tabs, ABORT as a box, and the list's scroll button. Clerics
  always have Turn Undead in slot 0, and casting it doesn't use it up.
- **Casting:**
  - "already under the effect" warnings for every spell;
  - after every cast the party's square runs its script with 0x800 (if that changes level,
    the book closes);
  - Dispel Magic clears everyone;
  - invisibility is spell 10.
- **The new spells:** Improved Identify, Remove Curse, Wall of Force (five at most; each
  remembers its level - our fix), Disintegrate, Flesh to Stone (stoned monsters drawn in
  colour 0x0D), Stone to Flesh, True Seeing (wall 46's set), Slay Living / Finger of Death,
  Power Word Stun, Harm, Heal, Turn Undead, Mystic Defense (wand 5).
- **The monsters' spells:** EOB2's 14 magic objects; the passives (fireball 1 and 2, death
  spell, disintegrate, cause critical wounds, flesh to stone - which never works, as the
  original's broken saving throw); hold person reaching the party holds 1d4 characters.
- **Items:** a scroll's value is the spell number; wand 5 is mystic defense; potions aren't
  decremented ("satiated" for 4).
- **Tests:**
  - `test_eob2_spells` (all of the above), and `test_eob2_magic` (every spell on the six
    pages cast from the book, as `test_magic`).
  - `stress.py --spells`: every spell cast on every level with monsters, 915 casts, 0
    errors.
  - Fights 38/0 with no notes left. Scripts: EOB2 12,016 runs, EOB1 6,968, 0 errors.
- **Left:**
  - the horn and NPC resurrection (E6);
  - spell state in saves (E9);
  - gambits and combat-log names for EOB2's spells (E11);
  - a new EOB2 cleric gets Turn Undead's slot when first resting; character creation is E7.

### Step 63: the trilogy build's step E6 - EOB2's NPCs (done)
- **The NPC tables are each game's:** `NPC_NAMES`, `NPC_PRESETS` (levels and experience now
  three each), `NPC_SHP_DATA` (EOB1: rectangles; EOB2: `drawNpcScene`'s chains), `NPC_FACES`
  (EOB1 `OUTTAKE.CPS` y 160, ten; EOB2 `OUTPORTS.CPS` y 0, six), `HORN_STRINGS` /
  `HORN_SOUNDS`. EOB1's moved unchanged (SHA-1 pinned in `test_games`); EOB2's presets are
  `eob2_dos.h`'s verbatim (Calandra joins at 4 / 76 hp). `npc.NPC_NAMES` etc. still answer.
- **`Rules.npcs_v2`** and a new module, `npc_eob2.py`:
  - Insal (level 1, square 367), Calandra (level 2, 845) and Shorn (level 2, 746), as
    `runNpcDialogue`, with their sounds; Shorn's "release him" rolls 1d2 (he runs, or offers
    to join); "leave" turns the party north and his square's script walks it back.
  - The resurrection (special event 3, level 5's altar, square 65): the party's dead, the
    remains carried (item type 33, the hand too), ABORT; three uses (the level's flags 9-11).
  - Tanglor (special event 4, level 7, square 116); a full party gets the drop list.
  - Both run in the script dialogue's box and give the script their answer.
- **(our addition) "Others" at the altar,** as with EOB1's dwarven cleric: anyone dropped,
  and the NPCs refused (Insal, Calandra, Shorn after their offers; Tanglor when the drop list
  is cancelled), wait there. Calling one back is free; with the powers spent, clicking the
  altar still offers Others / Leave.
- **Insal the thief:** after a rest of more than 4 hours that nothing cut short, if he's
  alive in a party of five or more he leaves with some of its things (`stripPartyItems`) and
  a note; he doesn't wait at the altar.
- **Items:** the horn (item kind 19) sounds by its value; wands of types 48 and 62 lose
  charges (the wand of mystic defense never runs out); types 26, 34, 35 are used up.
- **Tests:** `test_eob2_npcs` (every encounter played from its square, the resurrection's
  cases, Others, the theft, the horn, hand items). Stress: EOB2 scripts 12,016 runs, fights
  38, spells 915, EOB1 6,968 - 0 errors, no notes.
- **Left:** the journal's EOB2 NPC events (E11); EOB2 saves (E9 - the reserve already saves as
  EOB1's does); the nightmare on level 3 and Kheldran's laugh (E8).

### Step 64: the trilogy build's step E7 - character creation, the party transfer, the face pool (done)
- **EOB2's character generation:**
  - EOB1's screen and rules, with what differs in the tables: starting levels (fighters 7 ...),
    69,000 experience, a mage's first spells (0x81CB6), `PALETTE.COL`, the class flags;
  - EOB2's starting kit is its `GameDef.start_items` (`CharacterGenerator::finish`'s rolls);
  - clerics and paladins start with Turn Undead in slot 0 (the E5 gap closed);
  - the ready-made party gets the same kit every time (seed 0).
- **The shared face pool (`faces.py`), faces 0-52:**
  - 0-43 are both games' faces;
  - 44-52 are EOB1's nine NPCs (the user spotted it: EOB2's `CHARGENA.CPS` holds them,
    and EOB1 cuts them from its own `OUTTAKE.CPS`);
  - their hi-res names are the NPC portraits' (`portraits/npcs/npc_portrait3_Kirath`, in
    `common/`), so one picture serves both games;
  - offered by sex;
  - an EOB1 save record holds a stand-in face (a negative portrait would be an NPC to the
    scripts), and the extras keep the real one (`portrait_pool`).
- **The transfer (`transfer.py`), as `TransferPartyWiz`:**
  - EOB2's main menu (`MENU.CPS`) has TRANSFER EOB I PARTY;
  - the sources are EOB1's final save, its named slots, and an `EOBDATA.SAV` in its folder;
  - the choose-four screen and its three messages;
  - every character's stats converted (spell book through the table, hp full, experience
    capped);
  - items converted or dropped, named as EOB2's;
  - Khelben's coin given;
  - an NPC keeps their face (`-n` -> `n + 43`);
  - the party starts at EOB2's start in the game's own item table.
- **The item table is each game's** (`T.MAX_ITEMS`: EOB1 500, EOB2 600, as the saves).
- **Tests:**
  - new: `test_eob2_chargen`, `test_faces`, `test_transfer` (the original EYE `EOBDATA.SAV`
    and a six-character save);
  - pictures looked at: EOB2's character generation, EOB1 offering Keirgar's face, the
    source list, the choose-four screen, EOB2's main menu.
  - Stress unchanged: EOB2 12,016 / fights 38 / spells 915, EOB1 6,968 - 0 errors.
- **Left:**
  - RUN INTRODUCTION (E8);
  - EOB2's own saves (E9: 600 items, faces 0-52 as they are);
  - gambits checked against EOB2's spells (E11);
  - `party.CLASS_FLAGS` and the hud's box colours are still EOB1's in EOB2 (rangers' and
    paladins' flags; blue boxes) - for the step that makes EOB2 playable.

### Step 65: the trilogy build's step E8 - EOB2's sequences (done)
- **What it brought:**
  - `games/eob2/sequence_data.py`, generated by `tools/extract_darkmoon_seq.py --scummvm PATH`
    from ScummVM's `eob2_dos.h`, `eob2_dos_english.h` and `sequences_darkmoon.cpp`: the intro's
    and finale's strings, scenes, palettes, animation commands and shapes, the dream's steps,
    Kheldran's line, the sound files, and ScummVM's built-in credits.
  - EOB2's AdLib files: the driver's version is a table value (`T.ADLIB_VERSION`, EOB1 1,
    EOB2 2: 250 programs, relative jumps); `audio.load_sound_file`, `audio.trigger_times`
    (when a song's markers come, by running it silently).
  - `sequences_eob2.py`: `Helper` (DarkmoonSequenceHelper, DOS VGA: scenes, the animation
    commands, text in dim 17, the street's scroll, palette fades, song markers), `intro`,
    `finale` with `credits` and the heroes, and the dialogue-box scenes `nightmare`,
    `kheldran`, `dran_transformation`.
  - The game: RUN INTRODUCTION (EOB2's menu, 4th line); the intro at start-up through
    `GameDef.intro`; the dragon's death and script -3 end play for the finale
    (`GameDef.finale`, `GameDef.end_sequence`, full screen, then the main menu); script -2 the
    portal; resting on level 3 the nightmare (`GameDef.rest_abort`); a defeat with script
    flag 0x100000 Kheldran before the question (`GameDef.defeat_extra`); Dran's death the
    transformation scene. `Game.play_scene` runs a scene in the dialogue box.
  - `sequences.Skipper`: a key skips a part of a sequence in parts (the finale: story ->
    credits -> heroes -> end), as the original's resetSkipFlag.
- **Decisions:**
  1. Timing by the song's markers, computed: a sequence keeps the song's pace with the music
     off (our change; the original wouldn't wait). No song file: 2 s a marker.
  2. DOS VGA only (no EGA, PC-98, FM Towns, Amiga, Chinese branches).
  3. The finale ends at the heroes until a key, then EOB2's main menu; the final save for a
     party transfer is E9's (printed once to the log meanwhile).
  4. RUN INTRODUCTION between TRANSFER and EXIT; the intro also plays at start-up.
  5. E10 split (the user's call): E10a EOB2's AdLib sound in play, then E10b its Amiga sound.
  6. Hi-res: the scenes are recorded under their CPS names through `SeqScreen`, as EOB1's.
- **Found on the way:**
  - The intro waits for 8 song markers and the finale for 5 (INTRO.ADL 12 and FINALE1.ADL 1
    give exactly those); the finale has 20 strings.
  - This copy of EOB2's `CREDITS.TXT` has lost its 280 CR line ends (byte-identical to
    ScummVM's built-in copy otherwise): `credits_data` then rolls ScummVM's copy (our fix).
  - After the last key the original's closing fades still run (half a second).
  - EOB2's finale waits while the inventory is open (our change).
- **Tests:** new `test_eob2_sequences` (the data, markers, helper, intro, finale, credits,
  heroes, skipping, the three scenes and their hooks, the portal); `test_eob2_stress` now
  allows no notes at all; `test_eob2_monsters` and `test_eob2_scripts` pins updated.
  Pictures looked at: the intro's and finale's keyframes, the credits, the heroes, the three
  scenes (`tests/_out/e8/`). Stress: EOB1 --quick 1,600 runs, 0 errors, 0 notes; EOB2
  scripts, fights, spells: 0 errors, no notes.
- **Left:** E9 (EOB2's saves, the final save); E10a (EOB2's AdLib sound in play - including
  that the intro's `.ADL` stays loaded into play for now: wrong effects in the dungeon) and
  E10b (EOB2's Amiga sound), split at the user's call; E11 (gambits against EOB2's spells).

### Step 66: the trilogy build's step E9 - EOB2's saves (done)
- **What it brought:**
  - `games/layout.py`: `SaveLayout`, each game's save file described in its tables
    (`T.SAVE_LAYOUT`); `party.parse_save(data, layout)` and `saveload.build_save(game, name)`
    read and write either game's file. The EOB1 -> EOB2 transfer always reads EOB1's.
  - EOB2's layout (46,891 bytes, `EOBDATA0-5.SAV`): a 20-byte name; 345-byte characters
    (16-bit hit points, 80-byte spell books, effect flags as they are); the sub-level;
    32-bit flags; "prevent rest" and 18 script flags; 600 items; 17 levels of 2,130 bytes
    (30-byte monsters with their sub-level, then 5 walls of force); the same 99-byte tail.
  - Slots, quick save and autosave in that layout (the slot's name in the header); the
    regular game's `EOBDATA0-5.SAV` imported into the slots the first time
    (`T.ORIGINAL_SAVE_NAMES`, named from their headers); the final save at the dragon's death,
    `saves/eob2/EOBDATA.SAV`, for EOB3 later.
  - Walls of force, "prevent rest" (`Game.prevent_rest`, the level runner's) and a monster's
    sub-level, ranged weapon and palette come back from a save.
- **Byte for byte:** the user's `EOBDATA0.SAV` loads and saves back to the same 46,891 bytes.
  For that, what we don't model is written back as loaded (`SaveLayout.keep_unknown`, EOB2
  only): each character's 4 unused bytes, the original's packed walls of a level whose walls
  haven't changed (our compressor packs them differently), the records of levels the party
  holds no state for (the original leaves old data there), and old durations in empty
  wall-of-force slots.
- **EOB1 unchanged:** a new test pins EOB1's saves byte for byte. Found on the way: EOB1's
  original `EOBDATA.SAV` doesn't round-trip exactly today (15,614 bytes differ: the same
  unused bytes and packing); left as it was, pinned, rather than changing EOB1's output.
- **Fixed on the way:** an EOB2 save with a reserve character (one waiting at the altar)
  crashed on loading - its longer record was read as EOB1's.
- **Found in the final review and fixed:** a loaded EOB2 save crashed at the first frame
  (monsters from a save had no level type - `_attach_monsters` now gives it, as for a
  fresh level); EOB2's party effect bits were dropped (now loaded and written as they
  are); a damaged original save in the folder could stop the first-time import for good
  (the slot's name now comes from the header alone). Each has a test, and the user's save
  now plays 400 frames after loading.
- **One-off for existing installs:** a `saves/eob2` folder from before E9 holds only saves
  in the wrong (EOB1) layout, which can't load, and its existence stops the first-time
  import of the regular game's `EOBDATA0-5.SAV`. Delete or move it once.
- **Calls made:** the final save's file `saves/eob2/EOBDATA.SAV` (named "FINAL SAVE" inside);
  over 600 items in play: a warning, the rest kept in our slot's extras; no message about
  the final save in EOB2 (play goes straight into the finale).
- **Tests:** new `test_eob2_saves`; `test_eob2_monsters` (the final save at the dragon's
  death). Stress: EOB1 --quick 1,600 runs, EOB2 --quick 2,857 runs - 0 errors, 0 notes.
- **Left:** E10a (EOB2's AdLib sound in play), E10b (its Amiga sound), E11 (gambits against
  EOB2's spells), the EOB3 import when EOB3 is scoped; EOB1's original-save round trip, if
  wanted (it would change EOB1's output for original files).
  - Seen in review, from before E9: a fresh EOB2 level's monsters all get sub-level 0
    (`parse_level_monsters`), so sub-level monster counts (level 16) may be off; the
    launcher's "Original save" start and `--continue` look only for EOB1's `EOBDATA.SAV`.

### Step 98: the launcher for EOB3 (E3-8c, 7 Dec; launcher, game, aesop/host, savefiles, eye, god, hires, screen, wide, export_eob3; tests/test_launcher_eob3, test_eob3_launch_play, test_aesop_hires)
- Every launcher row works for EOB3 (Wireframe hidden). Map panel and Movement are stored and
  say "EOB3: takes effect in a later update." (the automap step, E3-8e).
- Start: Intro (the Introduction item), Title/Menu (EOB3's title is its main menu), Continue
  (the slot EOB3 last saved to in our program: savefiles.last_save.json, from the save
  built-in), Original save (the DOS EOB3's own saves copied in - a slot of ours holding another
  save is left - then the Restore list), Straight in (the shipped Quick Start Party fresh in
  slot 1). The clicks go in once each screen listens (the Restore list's region is live under
  the menu: it waits for the menu to go, then 8 frames).
- SAVEGAME.DIR's line i names slot i+1 (the Restore list's row i+1 loads ITEMS_{i+1}; slot 0
  is the new game's files): savefiles.name_of.
- Start level 1-14: the party's place patched into ITEMS_01 (Straight in) / ITEMS_00 (a new
  game; its original kept beside it as ITEMS_00.BIN.start-level and put back when the run ends,
  or at the next start if the run was killed) at the level's first open (0xFF) square of its
  map (EYE.RES n+4).
- God mode (aesop/god.py): a PC's hit points and food can't drop (a lowering static store is
  undone), "die" (55) sent to a PC does nothing. Level drain, poison and the like still apply.
- Size, full-screen size and 4:3 as EOB1/2 (host.window_prefs).
- View → Enhanced (aesop/hires.py): a picture under the EOB3 export's name
  (export_eob3.key_for, e.g. hires/eob3/monsters/sword_wraith/00.png) is drawn where EOB3's own
  shows - through the pixels it still owns (Screen.owner/stamps: up to 255 pictures with a
  replacement; fills, lines, text and scrolling take pixels back; never past the clip window
  it was drawn in), or with its own outline when nothing covers it. One composed piece kept per
  picture and place; pictures no pixel shows forgotten each frame (past 16). Classic: over the scaled frame (the pointer drawn again on top); wide: in
  each piece. Composed pieces are kept by what they show (a still frame is blits: ~3 ms for 20
  pictures at 1280x800). No files: nothing kept, nothing extra. Enh. smooth: the replacements
  smooth-scaled. Films aren't replaced yet.

### Step 99: EOB2 floor spots with the controller (8 Dec; game, gamepad; tests/test_eob2_floor_spots)
- A floor spot (Game.floor_spot): a decoration on the floor of a square you can walk onto
  whose script wants an item - in both games only Darkmoon level 6's soil (23,25), planted by
  clicking it with a tropelet seed. The right stick's left / right flicks reach its halves
  (before putting the held item down); with an empty hand, an item lying on that half is
  picked up first. Up still reaches it.
- Clicked holding an item its script neither takes nor acts on (no wall changed):
  "Nothing happens." stands for the script's lines (EOB2 says "the floor feels soft here." to
  any item; an empty hand still gets that). Mouse, keyboard and controller alike.

### Step 100: EOB3 E3-8d - gambits (8 Dec; aesop/party3, acts3, gambits3, gambits_page, savefiles, eye, host, eob3_party; tests/test_eob3_party_state, test_eob3_acts, test_eob3_gambits, test_eob3_gambits_page, test_eob3_gambits_save)
- EOB1/2's gambits for EOB3 (the user's choice: the same conditions, actions, slots, order,
  1 s rest, ON/OFF and ALL ON / ALL OFF; spells EOB3's own, "spell3:<n>").
- State read from the VM (aesop/party3): PC objects with PC_num 0-5 are the boxes (4-5 the
  NPC row); hands = inventory slots 16/17; PCstat 2/4/8 poisoned/paralysed/petrified;
  unconscious hp <= 0, dead <= -10; spell_cnt (209 + n) memorised, n = 10 * level + k (mage),
  100 + 10 * level + k (cleric, Turn Undead 115 always there); monsters = NPC subclasses on
  the party's level (undead: NPC private dword 16 & 0x80; NPCstat & 0x10 turn tried).
- Done by EOB3's own commands (aesop/acts3): a hand = PC "use/attack request" [16/17, 0];
  a potion = its "use" [drinker] (only one the drinker carries: EOB3 removes it through the
  drinker's "drop item"); a spell = the book / symbol's hand used (magic "activate"), the
  panel's cursor (magic statics 68 tab, 71 line) on the spell, magic "spell selected" (EOB3
  uses the memorised spell up and sets the recovery), "deactivate"; "on which character?"
  (camp "selecting") answered with a click on the portrait; eating = the inventory clicks a
  player makes (EOB3 eats only through its food icon; each click checked against the
  inventory it expects, the rest dropped if not; the player's mouse and pad held back while
  they run); facing = EOB3's turn keys.
- The rules (aesop/gambits3, a World read each check, ten a second; one action a check, so
  the next character sees the game after it; a spell under an enemy condition aimed at the
  caster if EOB3 asks; no eating in a fight): EOB1/2's limits kept
  (turn undead once per monster, no potion / ration at full, a protection running not cast
  again - EOB3's "spell" objects, recipient -1 the party); distant foes through open (0xFF)
  squares only; melee from the front row. Busy (nothing acts): a menu, a dialogue (the
  scripts deeper than the dungeon loop's own depth), the inventory or spell panel, the gambits
  page, a gambit's own clicks pending.
- The gambits page (aesop/gambits_page + host): the stop after EOB3's two inventory pages
  (kernel 265: 1 equipment, 2 character info), over the character page's area in EOB3's 6x8
  font and colours; the corner / R1 forward, L1 back (round to ours from the first page).
  Mouse and pad as EOB1/2's page 3 (A opens a list / takes a line, B closes a list).
- Saved beside each slot (SAVEGAME/GAMBITS_nn.json, by PC object; the save hook writes, a
  restore reads; none for a new game, an old save, a slot copied over). Summon brings the
  four's EOB2 gambits from our EOB2 slots' extras (spells by name, EOB2's short names spelled
  out; gambits3.from_eob2).

### Step 101: EOB2 play-test fixes - stuck hands and books, the camp's picker (11 Dec; rules, saveload, camp, renderer; tests/test_eob2_rest_bits)
- A hand stuck resting after loading ("Use bug"): Game readies the hands on loading but the
  loader kept their timers, and a rest's end flipped the bit (setWeaponSlotStatus) - turning
  the ready hand to resting for good. Now a rest's end always readies the hand, and the
  loader drops the hands' half-finished rests.
- A spellbook stuck resting ("Spell bug"): clearing a character's effects (EOB2's Dispel
  Magic on everyone, death, stone) clears every timer, the book's and hands' rests too. Now
  rules.free_stuck_rests readies a hand / the book with no timer left to end its rest - after
  clearing effects, on loading, and each timer update (old saves repaired as they load).
- The camp's "which mage?" picker in the wide layout: its frame and greyed boxes were drawn
  after the picture the wide boxes are taken from - now drawn before the dialog
  (Camp.draw_boxes); the controller's row frame isn't drawn under a camp menu.

### Step 102: View -> Enhanced UI (14 Dec; launcher, game, hires, renderer, aesop/hires, aesop/host; tests/test_enhanced_ui)
- A fifth View choice (all three games; `--enhanced-ui`): Enhanced, but the 3D view keeps the
  original pictures - walls, doors, decorations, backdrop, monsters, items on the floor,
  things in flight, spell effects - enlarged sharp; the view's frame, panels, inventory,
  portraits, menus, fonts and music as Enhanced.
- EOB1/2: hires.ORIGINAL_VIEW (set by game.py) -> Compositor.original_view: pictures named
  walls/, monsters/ or items/ (not items/icons...) drawn from the original (hires.in_view).
- EOB3: Replacements.original_view: no replacement for one of the view's pictures (the
  export's walls/, decorations/, monsters/, items/, spells/) whose box touches the view's area
  (0,0)-(175,119); the ui/ pictures drawn from (0,0) (the backdrop, the menus) stay replaced.
- The flag follows renderer.GRAPHICS wherever a compositor is made (make_renderer,
  ScreenPresenter) as well as game.py.

### Step 103: EOB2's thrown sprites in the enhanced graphics (15 Dec; assets, export_assets, games/eob2/tables; tests/test_eob2_thrown_names)
- Redrawn thrown pictures in hires/common are numbered after EOB1's THROWN.CPS (06 fireball,
  09 magic missile...); EOB2's sheet is laid out differently, so its gold arrows showed
  common's fireball and its fireball the magic missile. EOB2's thrown sprites are now named
  by EOB1's number for the same thing (tables.THROWN_HIRES_NUMBERS: rock 0, dagger 4, red
  arrows 1-2, gold dart 3, gold arrow 5, sparkles 10, fireball 6, lightning 7, ice storm 8,
  magic missile 9); the two EOB1 lacks are 12 (gold dart, toward) and 13 (small gold arrow),
  falling back on 3 and 5 (THROWN_HIRES_LOOKALIKES). Their old index names are dropped.
- The export names item files by the sprite's key, so EOB2's export uses the same names. An
  EOB2 redraw made from an older export (index names) would need renaming.

### Step 104: monster movement sounds from nearby only (15 Dec; monsters; tests/test_monster_step_range)
- The original plays a monster's movement sound on every step or turn (walkMonsterNextStep),
  heard up to 15 squares away: on EOB2's Silver Tower 3 four will-o'-wisps restarted their
  2-second hum (SILVER.ADL 44) about 5 times a second - a constant "bouncing" sound. Now
  monsters.MONSTER_STEP_RANGE (4): only monsters within 4 squares are heard moving (the user's
  choice). EOB1 and EOB2 alike (shared code); attack, spell and script sounds keep the
  original's range.

### Step 105: EOB3 gambits with the inventory open, the missile lane, back-row reach (15 Dec; aesop/reach3, gambits3, party3, objects, host; tests/test_eob3_reach, test_eob3_gambits)
- Step 100's open questions, settled as EOB1/2 (the user).
- **The inventory open**: gambits act (EOB3 counts its inventory as a screen of its own: busy
  lets that one through); spells cast cleanly over it (checked in play); eating waits
  (World.inventory_open - its clicks are the inventory's). The gambits page, EOB3's spell
  panel, menus, camp: still busy.
- **The missile lane**: entities' `region` (offset 5: 0-3 the square's quarters, bit 0 east,
  bit 1 south; 4+ the whole square) read for monsters; a missile keeps its side of the party
  (even boxes left, odd right, every row - seen in play) - gambits3.lane / foe_in_lane: a
  launcher / thrown gambit fires only at a foe on its side or filling the square.
- **Back-row reach** (aesop/reach3, our addition, for every attack - the player's too): EOB3's
  own rule is the weapon's "hand-to-hand attack" [PC]: the middle row needs a weapon flagged
  2 or 4096 (its "report" 1), the back row 4096, then the PC's "acquire NPC target" [weapon]
  finds a monster in the square ahead only. Added as EOB1/2's melee_reach: rows 2+ strike a
  monster beside (own side first), the last row one behind; the middle row with a reach
  weapon ahead (EOB3's own), beside, behind. Done around those two messages
  (`ObjectSystem.around`: message -> fn(index, args, proceed)): for such an attack the PC's
  box reads as the front row of its side for the row check, and "acquire NPC target" puts the
  real box back and answers with the chosen monster - to-hit, damage, recovery, sounds and
  the hand's message (in the character's own box) are EOB3's. Installed by the host on each
  object system. Gambits: rows behind "Any enemy" -> flank:0 and hands strike in reach.

### Step 106: EOB3's chat box (E3-8e part 1, 16 Dec; aesop/chat3, host; tests/test_eob3_chat)
- EOB2's chat box (step 76) for EOB3: its party members' lines (the speaker's name printed, then
  one of about ten strings: ' says, "..."', ' remarks, "..."', ' says with a disapproving
  frown, "..."') - `chat3.said(line, names)`: a party name as the line's first word and a
  closed quote - show in the user's hires .../ui/playfield/chat_box over the bottom of the 3D
  view, 56% of its width, the speaker's portrait (its replacement when there is one, else the
  box's own pixels, sharp) and the quote in FONT6 as big as fits (EOB2's sizes), for 5 s; a
  new line replaces it; still in the message log.
- Watched in Host._on_print (as the log is); `Host.chat` (box, quote, ms left); while it's up
  the screen is redrawn each frame (idle EOB3 doesn't redraw). Portraits kept per box as last
  seen (`_faces`: EOB3's inventory covers the boxes, not the view - the box stays up with it).
- View → Enhanced (any), original and wide layouts; not while a menu, the camp, a film,
  character creation or the gambits page has the screen (its time runs on).
- (review) a line's text may come again (reset on each new line); the name may come after the
  quote ('"...," remarks Name.' - 5 of EOB3's 13 lines; the quoted parts joined); the faces
  refreshed each second while the boxes show; hidden when anything is drawn over the view
  outside EOB3's own view pass (slides3.Recorder.covered: the camp opened from the inventory).

### Step 107: EOB3's smooth movement by depth (E3-8e part 2, 16 Dec; aesop/slides3, host, game, launcher; tests/test_eob3_slides)
- EOB1/2's step 84 for EOB3, transitions.py's prepare / draw / classify / timings unchanged.
- **How EOB3 draws its view**: the kernel's "draw view" sends the dungeon's "draw floor" (one
  backdrop), "draw walls" (25 cells far to near, one picture each at the cell's fixed place:
  the dungeon class's tables 66 / 14; squares ahead -table 374: cells 0-10 three, 11-17 two,
  18-22 one, 23-24 the party's), "draw objects" (18 squares far to near - table 802 - each
  thing's "draw" [window, square]: 0-6 three ahead, 7-11 two, 12-14 one, 15-17 the party's
  row), then "show" (which presents mid-script); again while monsters animate.
- `slides3.Recorder` (around those messages, and the screen's draw_bitmap): every picture
  drawn into the view tagged "back" / 3 / 2 / 1 / 0 (a wall by its (x, y) among the cells
  from the last one matched on); at "show" the pass is kept for the party's pose (the last 3).
  Its layers laid over each other make the view exactly (the test). `covered`: something
  drawn over the view outside a pass (the camp, dialogs) - till the next pass.
- `slides3.layers`: a layer redrawn from its own pictures on a scratch Screen (whole, not cut
  by nearer ones), RGBA at the view's canvas size; the enhanced graphics' replacements by a
  Composer on the scratch screen. `Slides`: a pass at a pose one turn / step / sidestep from
  the last -> the old pose's last pass and this one move (its clock from its first frame:
  EOB3 can take longer than a slide to draw a turn); drawn over the view in `present` (both
  layouts; the wide view frame put back), under the chat box; `_slide_tick` presents each
  frame while it runs (present clears `dirty`). ~5 frames a move at EOB3's 30.
- Movement (Instant / Smooth, settings smooth_moves) now offered for EOB3 in the launcher
  (no later-update note); `host.run(smooth=)`; game.eob3_launch passes it.
- (review) The pass is kept and the move started *before* EOB3's "show" presents it (no flash
  of the new view); both poses' layers made then, the slide's clock from its first frame (no
  stall); the chat box drawn on "show"'s mid-script presents too (`Recorder.in_show`);
  EOB3's own depth rectangles (`slides3.FRONT3`: its far front walls sit lower than EOB1/2's)
  - transitions.draw takes `front=`. The Recorder is installed with Movement Instant too (its
  `covered` hides the chat box under the camp); moves start only with Smooth.

### Step 108: EOB3's Enhanced view sharp with Scaling smooth (16 Dec; aesop/wide; tests/test_aesop_wide)
- The wide layout scaled each piece's original pixels by the launcher's Scaling (smooth: soft),
  so View → Enhanced looked smoothed everywhere but in the slides (made by the View choice).
  Now with the enhanced view on, the View choice decides, as EOB1/2's: Enhanced (and Enhanced
  UI) sharp, Enh. smooth smooth; the original look still follows Scaling.
- (review) One rule for the view still and sliding (`Host._view_smooth`: the View choice with
  the enhanced view, else the wide layout's Scaling, the classic layout sharp) - the slides
  were sharp under Original + Scaling smooth. And the redrawn pictures themselves are always
  smooth-scaled (`Replacements.picture`), as EOB1/2's: plain Enhanced shrank 6x art to the
  Deck's 4x by dropping pixels.

### Step 109: EOB3's automap (17 Dec; aesop/automap3, host, savefiles, widescreen, game, launcher; tests/test_eob3_automap)
- EOB1/2's automap for EOB3. EOB3's map: the dungeon class's statics 0-1023, [y * 32 + x], 255
  an open square, else a wall block (its type: the pictures "draw walls" uses). Things on a
  level: entities with x, y, lvl at offsets 2, 3, 4; a door's class ends "door"; an item
  descends from "items" (carried: x, y 255). `automap3.read / things / Walked / draw` - the
  look as renderer._automap / _draw_minimap (MAP_* colours, the party's triangle), doors a
  bar across the way through, floor items light blue; no "to do" marks (EOB1/2 decode their
  own scripts for those).
- Host: `walked` (per level, marked each frame the party's in its boxes), saved beside the slot
  as AUTOMAP_nn.json (as the gambits: on_saved / on_restored; a new game: none; another slot's
  files copied over: dropped). Things re-read twice a second.
- Wide layout: drawn in widescreen.MAP_BOX (cell MAP_CELL * k), the facing's letter top left
  (FONT8 at COMPASS_SCALE 7, as EOB1/2's). EOB3's compass dial is no longer shown (the user:
  "just show a letter for the compass in the automap") - its piece only while the spell panel
  is up there (State3.spells).
- Original layout: the launcher's Map panel (on: the whole level; auto: walked; off) - the canvas
  widened by EOB1/2's panel ((PANEL_W + 24) * scale // 3, the scale chosen with it), the game's
  320x200 at the left (`Host.game_size`: films, the pointer, the view's rectangle, the chat box
  use it), the map at 3x scaled with the game, a "Level n x= y= facing X" line; clicks in the
  panel go nowhere. Launcher: Map panel offered for EOB3 (no later-update rows left).
- (review) No map while EOB3's spell panel is up in the wide layout (its place overlaps the map
  box: EOB1/2's book is drawn over theirs). Blocking things standing on open squares drawn
  solid (automap3.BLOCKING: the "solid wall" family - secret, glass, ice walls - trees,
  movable trees, graves, monster walls, rubble, statues, walls of force; illusionary walls
  left open); doors by class ("doors": gates too). The facing letter from the hi-res FONT8
  glyph sheet, as EOB1/2's (automap3.letter), a plain font without it.

### Step 110: EOB3's UI in the common pieces (17 Dec; aesop/hires, host; tests/test_eob3_common_ui)
- Enhanced views (both layouts): the party boxes, the arrow pad and CAMP in the user's common
  pieces, as EOB1/2's: "Character display" 0 (the 65 x 51 party box) falls back to
  common ui/hud/box when no EOB3 redraw of its own is found (hires.COMMON_UI); "Backdrop" 0 (the
  whole 320 x 200 screen, its arrows and CAMP painted in) gets a see-through replacement with
  ui/playfield/arrows at (117, 125, 61, 36) and ui/playfield/camp_button at (289, 178, 31, 22)
  (hires.COMMON_OVERLAYS, `Replacements.overlays / _overlaid`, built once a size) - the composer
  shows it only through the backdrop's pixels still on screen, so menus and anything EOB3 draws
  over stay on top. EOB3's own names, portraits, hands and health bars over the box. Original
  graphics unchanged (no replacements there).
- (review) The chat box's face: a replacement only when the picture there is a portrait (the
  box's or the backdrop's replacement had become the face).
- Not done: the dead skull (EOB3 draws its dead differently; left for a matching moment).

### Step 111: EOB3's UI tidied as EOB1/2's (17 Dec; widescreen, aesop/host, hires, screen, icons3; tests/test_eob3_pointer, test_eob3_icons, test_eob3_text)
- Wide arrows: the piece is the pad only (117, 125, 61, 36), filling the arrows' place - no strip
  under it (eob3_pad.ARROWS' 7th region, 117-176 x 161-173, nothing drawn there, no longer shown).
- Pointer: the system's, as EOB1/2's, in every view, while EOB3's is its arrow (Icons 0); anything
  else (an item held) drawn - its hi-res icon in the enhanced views - with the system's hidden
  (`Host._pointer_shown / _pointer_picture`); hidden for films.
- Icons: aesop/icons3.LOOKALIKES - 91 EOB3 icons that show the same thing as EOB1's or EOB2's
  (found by comparing the pictures, checked by eye) borrow hires/eob1|eob2/items/icons/iconNNN
  (Replacements reads those folders beside hires/eob3); recoloured variants and EOB3-only icons
  keep their look; an EOB3 redraw wins.
- Text (enhanced): what EOB3 prints in its 6x8 / 8x8 fonts isn't drawn into the picture - kept as
  lines (screen.Run: where, what, colour, font, window) while nothing is drawn over them (a fill,
  a pixel, a picture's pixels, another line's letters), moved with a scrolled window - and the
  composer draws them in common ui/fonts/FONT6 / FONT8 (as EOB1/2's: the font's height x scale x
  TTF_EM, capitals centred on the line, squeezed to the original's width; a line printed in
  pieces flows on). Party names black and centred in the box; "HP" not drawn. The Ornate and
  Temple fonts as they are; no common font: as before. Lines under the gambits page not drawn.

### Step 112: the ending as a movie (17 Dec; game, movies, tests/run_tests; tests/test_ending_movie)
- As the intro's (step 74): with Movies: Enhanced and `hires/<game>/video/Ending.mkv` (.mp4/.webm,
  any case; looked for in the same folders as the intro's), the ending is the movie, then the main
  menu. EOB1: from Xanathar's death - his death over the view, Piergeiron's letter and the Amiga
  council are skipped for it (`Game.ending_movie`, set as play starts; `_finale` makes the final
  save and leaves play). EOB2: in place of the full-screen Darkmoon finale (its final save as
  before). The movie is only taken when it can be played (`movies.playable`: PyAV there, the file
  opens with a picture) - else the original ending, EOB1's letter included.
- `tests/run_tests.py`: the suite list now has test_eob3_common_ui, test_eob3_pointer,
  test_eob3_icons and test_eob3_text (steps 110-111 - run by hand then, all passing) and
  test_ending_movie.

## 11. Ideas raised for phase 2
- A **high-resolution redraw**: `export_assets.py` exported every graphic with placement JSON
  (walls cut into the 9 pieces the view uses, doors, decorations, monsters, items, UI, portraits,
  screens). Next step suggested: let the game load hi-res replacements by the same names and
  draw at a higher internal resolution.

### Dialogue export (tool)
`python export_dialogue.py --data-dir <EYE folder> --out dialogue.txt` writes every line of
dialogue and text in the game: the intro subtitles (transcribed from TEXT.CMP, which holds
them as pictures), the NPC encounters with their choices, the raised dead, the letters and
riddle notes, the ending, and an appendix of every level-script message with the squares
that print it. The game files don't name speakers; the speakers come from our ENCOUNTERS
table (sequence number, level and square).

### Step 67: the trilogy build's step E10a - EOB2's AdLib sound in play (done)
- **What it brought:**
  - Each EOB2 level loads the sound file its `.INF` names, as ScummVM's `loadLevel`:
    CATACOMB (levels 1-3), FOREST (4), MEZANINE (5-6), SILVER (7-9), AZURE (10-14), CRIMSON1
    (15), CRIMSON2 (16). Every way into a level loads it - a new game, stairs, portals,
    sub-levels, loading a save - in `Game._attach_level`, before the level's replacement
    music starts. `audio.use_sound_file` doesn't load the file already loaded (SoundPC_v1's
    check), so stairs between levels of one group reload nothing. A missing file leaves
    the one before.
  - So play never keeps a sequence's file (E8 left INTRO.ADL loaded into the dungeon).
  - The main menu loads INTRO.ADL (`T.MENU_SOUND_FILE`; `DarkMoonEngine::mainMenu`), and
    character creation plays its song 13 (`T.CHARGEN_SONG`, `audio.chargen_song()`; EOB1
    keeps ADLIB.DAT's 20).
  - The background sound is per game (`T.AMBIENT_SOUNDS`, `T.AMBIENT_LEVELS`): EOB2 picks
    27 or 28 on every level; EOB1 keeps 30 on levels 1-3, drawing the same dice as before.
- **The original's own gaps:** some effects EOB2 asks for have no sound in the level's file
  (the background 27/28 from level 7 on, Kheldran's 53/55/57 on some levels, spell 56's 72,
  a few monsters' sounds, character creation's click 76 in INTRO.ADL). The original plays
  nothing for them, and so do we; `tests/test_eob2_sound.py` lists them.
- **Found in the final review and fixed:** loading another sound file stopped the replacement
  music too, so a track restarted on the stairs between level groups (3 -> 4, ...); now only
  the AdLib song stops (as `haltTrack`).
- **Not here:** EOB2's Amiga sound (E10b); replacement music per game (E11).

### Step 68: the trilogy build's step E10b - EOB2's Amiga sound, and substitutes for the gaps (done)
- **The Amiga option for EOB2** (English Amiga Darkmoon, checked against ScummVM). Its files are
  looked for in `<EOB2 folder>\amiga\` (`OriginalAssets\DARKMOON\amiga` is one); without them
  the option isn't offered for EOB2.
  - Each game's Amiga data is now its own: `T.AMIGA` (`games/amiga_tables.py`); EOB1's tables
    moved unchanged to `games/eob1/amiga_data.py`; EOB2's are generated from ScummVM's
    `eob2_amiga.h` by `tools/extract_darkmoon_amiga.py` into `games/eob2/amiga_data.py`.
  - In play: SFX1-4 / OUTTAKES1-3; on entering a level, its group's `.OUT` (the NPC themes,
    52-67), its monster sound files (slots 36-39) and `LEVEL<n>[A].SAM` - a port of
    `snd_loadAmigaSounds`, sub-levels included (`audio.level(number, sub)`). Switching to the
    Amiga in a level loads that level's sounds at once.
  - Monster sounds on the Amiga use the English Amiga's numbers (`audio.monster_sound`:
    ScummVM's patch table, default attack 38 / walk 36).
  - The main menu and character creation use the intro's set (character creation's song is
    CHARGEN3); sound 2 is a fade-out (`audio.fade_out`, ScummVM's delay units).
  - The intro and finale run at the Amiga's pace with the Amiga selected: no waiting for the
    AdLib song's markers; the Amiga's own songs and fades (INTRO1A, the fade before scene 5,
    INTRO1B, INTRO1C, the fade at the magic hands); the finale's three tunes in turn. The
    pictures stay the PC's (each Amiga branch is listed in the E10b rulings).
- **Substitutes for the gaps (our addition)** - `games/eob2/substitutes.py`, one line and a
  reason each. Only where the original plays nothing; each option from its own files.
  - PC: Slay Living's sound on levels 4-6, character creation's click, the finale's teleport,
    Kheldran's scene on level 15, and the monsters with no sound for an action (gas spore,
    beholder, aerial servant, mage, mind flayer, Dran).
  - Amiga: a few spell and script sounds the Amiga left out, the horns, monsters with an
    empty slot, and every effect in the menu, character creation, intro and finale (from the
    in-game banks).
  - Quiet, as agreed: the background sound (27/28) on PC levels 7-16 and on the Amiga; the
    NPC themes the Amiga leaves out (music, not effects).
  - `tests/test_eob2_sound.py` lists every place a sound can be asked for and checks each gap
    is substituted (and plays) or is one of the quiet ones.
- **Found in the final review and fixed:** the Amiga finale and credits played no music (the
  finale's sound set was never selected); the fade (sound 2, at the end of a dialogue) didn't
  reach the NPC themes, so a theme played on for up to a minute; and half a second of the song
  came back at full volume after each fade.

### Step 69: the trilogy build's step E11a - our additions in EOB2 (done)
E11 was split: E11a (this), our additions working in EOB2; E11b, EOB2's journal (Darkmoon's
level scripts have no "special quests", so its side quests need choosing).
- **Gambits:** the spells come from the current game's lists; the mage spells left out are a
  table value (`T.GAMBIT_SKIP_MAGE`: EOB1's Read Magic and Knock; none in EOB2).
- **Combat-log names:** each game's own (`T.MONSTER_NAMES`, by the monster pictures' files);
  EOB2 names all 29 of its pictures; an unknown picture shows its file's name.
- **Replacement music in EOB2** (from `hires\eob2\music`, then the common folders): `intro`,
  `finale`, `endcredits`, `chargen`, `menu`, `level01`-`level16`, `dungeon`, and `boss` - Dran's
  lair (level 16's sub-level) until the dragon dies. A file for the intro or finale plays in
  place of the original's song; the scenes keep the song's pace. The boss rule is a per-game
  hook (`GameDef.boss_fight`; EOB1's is Xanathar's, unchanged).
- **Tested in EOB2** (`tests/test_eob2_additions.py`): rear and flank attacks, the combat log,
  every item's description, rest until healed, the autosave (EOB2's own save layout), the
  controller in play, Identify (EOB2 has Improved Identify, so ours stays EOB1's), and the wide
  layout on every level and sub-level.
- **Lock picking:** as in EOB1 (the user's choice), a lock clicked with nothing in hand uses
  the picks any character carries, a thief in the party. `lock_of` reads EOB2's scripts too
  (the hand item's type as a number; success is "you pick the lock!"); a lock that only ever
  says "you fail to pick the lock" (level 15's) can't be picked, and says so at once.
- **Found in the final review and fixed:** a party brought over from EOB1 kept its gambits'
  spell numbers, which mean other spells in EOB2 (Cure Serious became Flame Blade) - they're now
  matched by name, and spells EOB2 hasn't are dropped; EOB2's end credits have their own music
  name, `endcredits` (else `finale`), not the intro's; music files replace the Amiga's tunes in the
  intro and finale too; the developer level jump (god mode) crashed in EOB2 - it now says it's
  EOB1's only.

### Step 70: the trilogy build's step E11b - EOB2's journal (done)
- **Each game's journal content in its own package** (`games/eob1/journal_data.py` - EOB1's,
  moved unchanged; `games/eob2/journal_data.py`); `journal.py` is the shared machinery. A side
  quest can have sites on several levels and a done rule of flag bits and noted events.
- **EOB2's side quests** - Darkmoon's puzzles that set a task (the user's choice), found within
  two squares of their sites:
  - The Graves (level 4): all five graves dug (each grave's wall changed from how it starts).
  - The Mouth That Begs for Bones (7): level-7 flag 21 (set once the three bones are given).
  - The Eye That Won't Budge (7): level-7 flag 20.
  - The Thirsty Carving (8): its wall changes once given a drink.
  - The Singing Carving (8): its wall changes once it sings (the fifth gift).
  - The Tooth (12, 13): the tooth in place on level 12 (the wall beside it opens).
  - The Regal Banners (13, 15): level-13 flag 27 and level-15 flag 2.
  - The Tentacle's Hoard (15): level-15 flag 7.
  Ticked by what the puzzle leaves behind: its reward branch's level flag, or (where the flags
  don't mark the solution - the final review found flag 23, flag 18 and "a reward handed over"
  all tick at the wrong moment) its wall changed from how the level starts (`SideQuest.done_walls`,
  noted as `wall:<level>:<block>:<side>` by `Game.update_journal` from this level or a saved one).
  Both are in the original's save, so original saves are right too.
- **EOB2's main quests** follow where the party has been (the current level and every level
  the save has a record of) and Dran's death: Answer Khelben's Summons (find the temple);
  The Temple of Darkmoon (its upper halls, the catacombs beneath); The Three Towers (Silver,
  Azure, Crimson); Defeat Dran. Darkmoon sets few global flags, none a clear milestone.

### Step 71: the trilogy build's step E12 - EOB2 playable (done)
- **EOB2 starts:** `GameDef.playable = True`; the launcher's Play and `--game eob2` start it. No
  roadmap step had turned it on (the user found it "not available"); E12 was added for it.
- **What a scratch run found and E12 fixed:**
  - the main menu loaded EOB1's intro picture and palette (`EOBPAL.COL`) before EOB2's `MENU.CPS`
    and crashed - now only where the menu is drawn on it (EOB1);
  - Title screen: EOB2 has no title picture (`T.TITLE_IMAGE = None`) and goes straight to the main
    menu (the user's choice);
  - "Continue the original save": `saveload.latest_original` - the newest of the game's own save
    files of the right size (EOB2: `EOBDATA0-5.SAV`); the "none found" message names them;
  - class flags per game (`T.CLASS_FLAGS`; EOB2's rangers 0x20, paladins 0x10 -
    `kEoB2ClassModifierFlagsDOS`); `party.CLASS_FLAGS` answers for the current game;
  - GUI colours per game (`T.GUI_COLOURS`: frames, fill, the stats fill, the HP bar's back, the
    spellbook's inactive tab - `DarkMoonEngine::_guiSettingsDOS`); `hud.apply_colours()` in
    `Game.__init__` and after `games.select` in `main`.
- **Tests:** `tests/test_eob2_playable.py` - EOB2 started with each launcher start (menu, title,
  intro, straight in, last, original save, none there), the menu twice, a short play (step,
  save, load); EOB1's flags and colours back after EOB2. The "not playable" checks now "start".

### Step 72: EOB2 bugs found in play (after E12)
- **A script dialogue hidden in the wide layout** (the guards on level 1): the wide renderer
  knew EOB1's NPC box but not EOB2's `ScriptView`, so it showed the camp menu's corner of the
  screen (176 x 144) - two lines of text, cut off. Now: the dialogue box (as an NPC's), and a
  picture across the top (`drawSequenceBitmap` dest 1) shown with it ("script_wide"); the
  lightning column shows as a picture over the view.
- **Item icons both games share** come from `hires/eob1/items/icons` in EOB2: 65 of EOB2's 112
  icons are drawn exactly as EOB1's at the same place (`T.SHARED_ITEM_ICONS`, checked against
  both games' files); they get the alt key `eob1/items/icons/iconNNN`, and EOB2's `hires.Pack`
  indexes `hires/eob1` beside its own folder under `eob1/` (only alt keys reach it). EOB2's own
  `hires/eob2/items/icons/iconNNN` still wins. (A few browns are a shade different in EOB2's
  palette; the redrawn icon is used as it is.)
- **The EOB I party import in the enhanced graphics** (`transfer.run`): it showed the original
  screen enlarged (no ops given to the presenter). Now `transfer.draw_frame` notes the frame as
  the main menu does - the faces by name (the redrawn portraits), the text (the redrawn fonts) -
  and its boxes are stone (`hud.stone`: windows, the low ones buttons), as the camp's and menus'.
- **The Amiga intro's substitutes** (the Amiga intro has no sound effects; E10b filled them): the
  intro's numbers are INTRO.ADL's own, not the game's, so the game's names ("door", "eat") were
  wrong. Rendered and compared: 3-6 are the storm's thunder - now "explode"; 9 the drip - "text"
  (a short ping); 11 the crackle after a thunderclap - "electric".

### Step 73: the trilogy build's step E13 - the asset export for EOB2 (done)
- `python export_assets.py --game eob2 --data-dir <DARKMOON> --out <dest> [--eob1-data <EYE>]`:
  everything EOB2 draws, by the game's own loaders and under the names its pictures carry
  (`T.EXPORT_BY_KEYS`): walls and floors per look (`_export_wall_pieces`, shared with EOB1's),
  doors per wall, decorations, teleporter, lightning, wall of force, monsters and their
  decorations (every level and sub-level), items and the interface in the play screen's
  palette, portraits, every full-screen picture in the palette it's shown with (its own; the
  intro's or finale's - found by running them unseen; a level's for its decorations, doors,
  monsters and dialogue pictures; character creation's; else the play screen's -
  `screens/palettes_used.json`). Placement notes: walls.json (look and palette per level and
  sub-level), doors_decorations.json, monsters.json.
- **Sorted** (the user): `<dest>/common` - the same picture as EOB1's export under the same name
  (129 of them) - and `<dest>/eob2`; `<dest>` copies over `hires/` as it is. EOB1's folder for the
  comparison: `--eob1-data`, else the settings'; with none, everything in eob2/ (README says so).
- EOB1's export is byte for byte as before (tests/test_eob2_export.py, with EOB1_EXPORT_BASE).
  The test walks every EOB2 level and sub-level and checks every picture asked for is exported.

### Step 74: Movies - Original / Enhanced (our addition)
- The launcher's Options: **Movies: Original / Enhanced** in New party's place (the user: New
  party isn't needed any more; `--default-party` stays). Setting `movies`, `--movies` option.
- `movies.py`: a movie is found by name in the hires folders' `video` folder
  (`hires/eob1/video/Intro.mkv`; .mkv/.mp4/.webm, any case) and played with PyAV (FFmpeg's
  decoders: the user's is AV1 1080p + Opus): its own soundtrack (the user; Sound Off mutes it),
  decoded up front (~1.5 s for the 2.5-minute intro) and played as one sound; frames shown by
  that clock, dropped when behind; at its own size, the display scaling it into the window
  keeping its shape; a key, click or pad button skips it.
- With Enhanced, EOB1's intro (at the start and RUN INTRODUCTION) is the movie, then the main
  menu as after the original. No movie, no PyAV, or a file that won't play: the original intro.
- PyAV in requirements.txt (optional) and the build (EOB.spec). tests/test_movies.py makes a
  tiny clip to play (skips without PyAV).
- **The builds carry PyAV** (the Steam Deck played the original intro with both choices: the
  build scripts never installed PyAV, so the built program had no movie player and fell back).
  build_linux.sh and build_windows.bat install it; EOB.spec takes all of it (`collect_all("av")`:
  its compiled modules and FFmpeg's libraries). The frame is read without numpy (the build
  leaves numpy out). Checked with a real build_linux.sh build: the built program plays a movie.

### Step 75: EOB2 bugs found in play (30 Nov)
- **The start**: a new game (and the EOB I party import) began on level 1 (the barracks):
  main used `--level`'s default 1 and EOB1's `find_start`. Now no level chosen means the game's
  own start (`GameDef.start`: EOB2's forest, level 4 block 171 facing south - startupNew). The
  launcher's testing option is now `start_level` ("Start", or 1..N); the old `level` setting
  (1 for everyone) is no longer read.
- **Rest Until Healed** didn't heal in EOB2: the cure spells were EOB1's numbers (2/15/20);
  now the game's (`T.HEAL_SPELLS`: EOB2 3/16/20, as gui_eob restParty).
- **Messages inside a script dialogue** (the guards' lines on level 1: -8 between begin and
  restore) went only to the message log; printMessage writes in the box's text area there.
  Now they show in the box too (waiting for a click only when the box is full).

### Step 76: EOB2's chat box (our addition)
- A character's line (a script message -8 with `%s` - about 150 in Darkmoon's levels - said
  outside a dialogue box) shows in the user's `hires/common/ui/playfield/Chat_box.png` over the
  bottom of the 3D view, centred, 56% of the view's width, for 5 s of play (`Game.CHAT_MS`); a new
  line replaces it (the user). The speaker's portrait (redrawn ones too) in its left square, the
  quote (without "Name:") in the small font, as big as fits (5x down to 2x). Enhanced graphics
  only, classic and wide layouts; hidden under the inventory, a letter, the camp or a dialog
  (its time runs on); without the picture, no box. Every line still goes to the log.
- `ScriptRunner.speaker`: who `%s` named; `Game.character_said(index, text)`; `game.chat`
  (who, quote, ms left); `EnhancedRenderer._chat_box` / `_chat_text`.
- **A crash clicking Darkmoon's first door** (levels 4-6): the door button's place used EOB1's
  sliding-door offset (`T.DOOR_XE`, EOB1's levels 4-6) for EOB2 too. Now only on the levels in
  `T.SLIDING_DOOR_LEVELS` (EOB1: 4, 5, 6; EOB2: none - clickedDoorSwitch is EOB1-only there).
  Checked every table name the code reads against EOB2's: the rest are on EOB1-only paths.

### Step 77: what a bug hunt through EOB2 found (30 Nov; tests/test_eob2_hunt.py)
- **A save made on a sub-level** (1b, 7b, 8b, 11b) crashed once monsters moved: their kinds came
  only from that sub-level's .INF. Now `Game._monster_props`: each sub-level's props over the one
  before, up to this one (the original's single _monsterProps table, filled in turn).
- **Changing level with items in the air**: a landing script (EOB2's stairs) can move the other
  flights; `change_level` skips ones already gone (as `_step_flights` does).
- **Cursed (0x20) items** stay only in the hands in EOB2 (validateInventorySlotForItem: slot < 2),
  a weapon saying so ("... cannot release the weapon!  It is cursed!"); the horns and red rings
  aren't for ring slots (ScummVM's workaround). EOB1 unchanged.
- **`--game eob2 --level N`**: the stairs sandbox tolerates scripts that need the game's items and
  takes EOB2's sub-level argument; `find_start` and main use `GameDef.start`; `jump_level` goes to
  `num_levels`.
- **Rest refused where a script forbids it** ("You do not feel it is safe to rest here."), and
  the script's word holds from level to level (as EoBInfProcessor's _preventRest).
- **Forcing EOB2's stuck door** (wall 51, `T.PRY_DOOR_WALL`) makes it door 8, with EOB2's lines.
- **EOB2's own wording** (`games.text(name, default)` with `T.TEXT`): rotten food, the defeat
  message, resting while poisoned, a level gained, the high-AC warning, the camp's "no mage /
  cleric" and "nobody capable" lines, save failure, forcing doors.

### Step 78: Insal's letter, what he took, Khelben's coin, the encounter melodies (1 Dec; tests/test_eob2_dec1.py, tests/test_eob2_melodies.py)
- **Insal's letter** showed the woman at Darkmoon's door: EOB2's displayParchment reads TEXT.DAT
  one entry on from the item's value (ScummVM's `id++`). `T.PARCHMENT_TEXT_OFFSET` (EOB2: 1) in
  `actions.read_parchment`; EOB1 and the finale's `parchment_text(game, 51)` unchanged.
- **What Insal took** (our addition): `npc.strip_party_items(..., taken)` collects the names;
  `rest_npc` logs "Stolen: a, b, c." The two original messages are as before.
- **Khelben's coin** (our addition): Darkmoon's clerics at the entrance (level 5, TEXT.DAT 22) and
  the priest up the first steps (level 6, 28) get a "show coin" button while the coin (type 46,
  value 4) is in a pack or the hand; the script takes it as their "attack" button (2).
  `T.COIN_DIALOGUES` / `COIN_ITEM` / `COIN_LABEL`; `Game._coin_choice`, `Game._carries`. With four
  buttons the fourth goes on a second row (runDialogue's own layout).
- **Encounter melodies pause the music** (our addition): sounds 52-67 that are a level group's
  melody (`amiga.encounter_melodies(T.AMIGA, level)`, snd_loadAmigaSounds' layout; both AdLib and
  Amiga) pause the streamed music files and the original's music channel for the melody's length
  (`Player.pause_music`; `update` resumes; `stop_sfx` resumes at once). A music file
  `encounter_<name>` (hires/eob2/music, enhanced only) plays in a melody's place on channel 11.
  `play_sfx` now splits into `_adlib_sfx` / `_amiga_sfx`, each returning the seconds it plays.

### Step 79: EOB2's map letters; the Amiga sound found on Linux / the Steam Deck (1 Dec; tests/test_eob2_dec1.py, tests/test_amiga_folder.py)
- **The map letters** (values -1, -2, -3: on levels 1, 8 and 12): displayParchment's bitmap
  branch - MAP.CPS's part at (0, 0), (160, 0) or (0, 96), 160 x 96, in the view's BORDER frame
  (drawSequenceBitmap("MAP", 0, x, y, 0)) until a click or a key. `scriptdialog.map_letter`,
  `PictureView` (the picture only, no dialogue box; the wide layout treats it as a view picture);
  `T.PARCHMENT_MAPS`. Every EOB2 text letter checked against its text (values 9-11, 26, 37, 61, 104).
- **The Amiga choice missing on the Steam Deck**: the launcher checked the folder remembered in
  the settings only; a game folder found next to the program (as `find_data_dir` does) had none,
  so no Amiga. Now `launcher.game_status` asks of the folder the game will be played from, and
  `game.main` resolves the folder the same way. The amiga folder's name matches in any case
  (`assets.amiga_folders`). When the Amiga sound isn't there the console says why
  (`AmigaSound.missing`: no amiga folder, or which files are missing).

### Step 80: performance - the enhanced view, and EOB2's sounds made ready ahead (1 Dec; tests/test_eob2_sound_prep.py, tests/test_hires_prepare.py)
Measured headless (this container; the Deck is slower, the ratios hold):
- **The enhanced graphics redrawing the view** (each step or turn): 43-50 ms -> 16-20 ms. At 6x
  every view layer is a 1056 x 720 RGBA picture, alpha-blended whole though mostly see-through,
  plus full-screen pictures blended though opaque. Now `hires.Compositor._put` draws each cached
  picture from a form prepared once (`PygameBackend.prepare`): cut to the part that shows
  (get_bounding_rect), opaque ones without alpha, in the screen's format. The layout pictures
  are flattened the same way (`flatten`), and the wide layout's pieces drawn from the frame
  without a copy (`view`). Pixel-identical (tests/test_hires_prepare.py: set EOB_HIRES for the
  whole-frame check).
- **The pause before an encounter** was the sound: an EOB2 AdLib sound was rendered (Python OPL)
  only when first played - an encounter melody 2-9 s, every other effect 0.1-0.5 s the first
  time; the Amiga's themes (SMUS) 1-2 s, as the background preparation skipped them. Now:
  loading a level's .ADL file renders all its sounds ahead (melodies first) in a renderer
  process (`audio._render_pool`: ProcessPoolExecutor, 2 workers, spawn; thread fallback), and a
  sound asked for while being rendered waits for that render. The Amiga's in-game themes are
  rendered there too, from copies taken before they play (identical output). `eob.py` calls
  `multiprocessing.freeze_support()` for the packaged game. A whole file: ~17 s, unseen.
- Frames otherwise the same in both games (idle ~3 ms; the original look ~4 ms a redraw); the
  encounter picture's first enhanced frame ~0.1 s once.

### Step 81: encounter themes whole, talking to the clerics again, ranged gambits by lane, breakables (2 Dec; tests/test_eob2_dec2.py, tests/test_eob2_melodies.py)
- **The Amiga's encounter themes played as one fading note** (0.6-5 s): `amiga.render_effect`
  started a song as an effect - without `prepare()` (tracks to their start) or the driver's tempo
  (`sync_song`), which `bank.link` does for a song. Now it does; the themes match `SongPlayer`
  (2Cleric 19 s, Insal 21 s, 2Guards 3.5 s). The AdLib melodies were whole already (to ~16 s).
- **The music waits while an encounter is on screen**, not just for the melody's length:
  `audio.hold_music`, set every frame by `Game.update` (`_in_encounter`: an NpcDialog or a
  ScriptDialog). Only music an encounter's melody paused is held; no melody, no pause.
- **Darkmoon's door clerics talk again** (our addition): walking into them (forward, the pad's
  up) or clicking them while none is hostile (monster flag 1, set by "attack") clears level
  flag 0 and runs block 301's script - their conversation, Khelben's coin button and all.
  `T.TALK_AGAIN = {5: (269, 301, 0)}`, `Game.talk_ahead`.
- **Ranged gambits hold fire with no foe in their lane** (our addition): a missile flies down its
  side of each square (the flight table from `_launch_pos`) and hits only monsters there or
  filling the square; monsters don't close up when a partner dies. `gambits.shot_lane`,
  `foe_in_lane`; `_hand_attack` (bows, slings, thrown) checks it. Verified against real flights.
- **Breakables** - EOB2 has no 0xFF walls: its windows, barrels, statues, hive pods, cracked walls
  answer to the script event 0x100 that using a hand item sends the square ahead
  (gui_processWeaponSlotClickRight: runLevelScript(ahead, 0x100), _lastUsedItem; not EOB1, not a
  melee weapon from the ranks behind). `actions.use_hand` -> `script.ON_ITEM_USED`. Swept every
  such square in levels 1-16: barrels (L1) smash, four of five holding items; Darkmoon's windows
  (L5, L6) break, L5's bringing the temple's response; L6's statue crumbles, its statuettes
  break; L7's hive pods; L8's illusory wall; L2's cracked walls, L11's wall of souls and L12's
  guardian walls answer; L9/L13 and two others want a particular item. Using Khelben's coin at
  the clerics (block 269 listens) is the original's own way of showing it.

### Step 82: thrown items and stairs/pits, the dart traps restocked, cone of cold's vortex, magic gambits by level (3 Dec; tests/test_dec3.py)
- **Thrown items and stairs**: swept every stairs/pit square of both games (a dagger thrown in from
  each open side). EOB1's stairs scripts hand the item back in front; EOB2's send it down the
  stairs, where it flies on a few squares from the arrival (the original's - not lost). The one
  real loss: a pit (EOB1 level 7, block 496) kept what fell in, out of reach. Now an item come
  to rest in a square whose script takes the party to another level goes where they would
  (`Game._fall_through`, `level_exit`: the -20 op's destination read from the square's script;
  cached on the level). Sweep after: nothing lost in either game.
- **The dart traps** (EOB1; our addition): level 8's twelve dart holes take darts (type 15 or 4)
  from the hand; the darts come from level 6's (the kenku's) traps, whose two big ones (blocks
  445, 357) fire four darts once each (level flags 0, 1). Stepping on a spent one arms it again
  when the darts about (floors of any level, packs, quivers, the hand, the air) are fewer than
  the holes still empty (level 8's walls, kept or as loaded). `T.DART_RESTOCK`,
  `Game._restock_darts` (from `run_script` on entering).
- **Cone of cold's vortex**: spellCallback_start_coneOfCold draws drawVortex(150, 50, 10, 1, 100,
  coneOfColdGfxTbl) - 150 points swirling in on the view's middle through white and blues - and
  only then hits the cone's monsters. `magic.Vortex` (stepped like the explosions, ~5.9 ms a
  step, ~1 s; drawn by both renderers), `freezes`: `Game._update` waits for it; `on_done` deals
  the damage. (The original also hides points behind the nearest scenery: not done.)
- **Magic gambits** (our addition): "Offense, low-high / high-low", "Protect, low-high / high-low"
  for mages, clerics, paladins and their multi-classes - the first attack spell (protection)
  memorised and castable, by spell level (MAGE_LEVELS / CLERIC_LEVELS) from the weakest or the
  strongest; protections already on (the effect flag on the target or the party, the spell's
  timer running on the target, Stoneskin's charges) are passed over. By the lists' spell names:
  `gambits.OFFENSE_SPELLS`, `PROTECT_SPELLS`, `MAGIC_ACTIONS`, `magic_order`, `_already_on`.
- (Asked) No spell does damage over time in either game: Melf's Acid Arrow is one hit, 2d4 per
  three caster levels (spellCallback_end_melfsAcidArrow). Poison on the party is the only one.

### Step 83: smooth movement - a trial (3 Dec; transitions.py, tests/test_transitions.py)
Our addition, OFF by default; a trial of the cheap kinds (no 3D, the views as drawn):
- A turn or a sidestep pans the view from the old to the new (150 ms); a step forward zooms the
  old view into the vanishing point (x1.6 - a square's depth - about (88, 48)) while the new
  fades in (170 ms); a step back the reverse. Eased (quick start, gentle stop).
- Only a picture: the party has moved already; a move during a slide starts the next from what
  shows; the new view is live (monsters move). Not across a level, a teleporter, stairs, a turn
  about, nor while the camp, a letter or defeat covers the view.
- One call: the main loop's `slides.after_draw(screen, renderer.view_rect(), game, ticks)` after
  `renderer.draw`; the loop runs at 60 frames a second while a slide is on (else 30). Renderers'
  `view_rect()`: the original look's (0, 0, 176, 120) scaled; the wide layout's W.VIEW less the
  16:9 crop, 2 px in from each side (the frame's edge lines). A slide frame: 2-10 ms.
- Switch: settings "smooth_moves" - the launcher's Movement (Instant / Smooth), the camp's
  Preferences "Movement: ...". To take it out: revert this step's commit (the module, the hook,
  the two settings rows, the spec line).

### Step 84: smooth movement by depth (3 Dec; transitions.py, scene.render_layer, tests/test_view_layers.py)
Step 83's trial (zoom and pan of the whole view) replaced by the view's pieces moving by depth:
- **The view in layers**: `scene.SceneBuilder.render_layer(x, y, facing, which)` - `LAYERS` =
  ("back", 3, 2, 1, 0): the floor and ceiling, then each depth's walls (the grid cells that
  depth wrote last: build_grid notes `_cell_depth`, so a nearer see-through tile still hides
  what's behind it) and what's in its squares (_draw_shapes filtered by SLOTS' depth; drawn on
  two grounds, where they agree something was drawn). Laid over each other they make
  `render()` exactly (tests/test_view_layers.py). With a drawlist recording, only the layer's
  pieces are noted.
- **The renderers**: `view_layers(game, (x, y, facing))` - the original look: palette pixels and
  mask -> RGBA by bytes.translate, scaled; the enhanced graphics: each layer's noted pieces
  composed on a see-through picture (`Compositor.compose(clear=True)`), with the box its pieces
  cover (`_ops_box`). `view_overlays()`: what goes back over the view - the playfield's view
  frame (enhanced), and the wide layout's frame round it (what the trial slid across).
- **The moves** (`transitions.draw`): FRONT holds the front wall's rectangle at each depth
  (3: 64,24-112,64; 2: 48,16-128,80; 1: 24,8-152,104; 0, -1 and 4 carried on). A step
  forward moves the old layer at depth d and the new at d - 1 (the same square) together from
  FRONT[d] to FRONT[d - 1], far to near; the old fades out over the second half, the new in
  over the first (both full at the middle: no see-through). A step back the reverse; a
  sidestep slides each depth by its square's width; a turn pans the views laid flat. The
  floor and ceiling cross-fade. Eased (smoothstep): turn 150 ms, sidestep 160, step 200.
- **Cost**: a pose's layers are made once (`prepare`: cut to their boxes, in the screen's
  format) and kept - a move's new layers are the next one's old. Enhanced: ~20 ms to make,
  ~8 to prepare, 15-26 ms a step's frame, 2 a turn's; the original look 5-6 ms a frame.
- The main loop calls `slides.after_draw(screen, renderer, game, ticks)`. Still off by default
  (Movement: Instant / Smooth).

### Step 85: EOB3 E3-1 - reading EYE.RES, the AESOP interpreter, the speed check (4 Dec; aesop/, tests/test_aesop_*.py)
EOB3 is John Miles' AESOP engine: the game is compiled SOP bytecode in `EYE.RES`. The plan is
the hybrid (docs/superpowers/specs/2026-12-04-eob3-design.md): our own AESOP interpreter runs the
original scripts, our extras hook its built-ins later. This step is the engine's core, in a new
package `aesop/` (standard library only, no pygame), ported from Thirdeye (GPLv3):
- `res`: the resource file - 2,449 entries, the five name tables (`find`, `message_names`,
  `runtime_functions`, `code_objects()` = 376 classes); a damaged file is a `ResError`.
- `code` / `opcodes` / `dasm`: a class's header, imports (built-ins, externs), exports (handlers,
  public statics, N:PARENT), the 88 instructions, a disassembler (DAESOP's walk).
- `bitmap` / `palette`: the "1.10" picture sets (pixels + mask) and the palettes (fades).
- `vm` / `objects`: the interpreter (top slot = accumulator, frames in one byte area, operand
  stack a list; permissive statics like the DOS engine) and AESOP's objects - base-class-first
  statics, SEND to the lowest handler, PASS to the parent, externs.
- `stub` / `boot`: start-up with stand-in built-ins: the `start` object, boot mode "INTR", runs
  the original's opening (sound, graphics, interface, Title palette, main menu) and stops at its
  op budget in the menu's event loop. 20 built-ins used so far (the list is in the ledger).
- `bench`: **`EOB --aesop-bench [EOB3 folder]`** (or `python eob.py --aesop-bench ...`): the speed
  report, also saved as saves/aesop_bench.txt. Here (container): ~2.9 M ops/s for a bytecode
  loop, ~3.3 M for the start-up code; ~17 ms per 50,000 ops (a guess at one dungeon redraw).
- Checked against Thirdeye's own tools (tools/eob3_ref: DAESOP + its bitmap decoder, built by
  build.sh; make_fixtures.py keeps only hashes in tests/fixtures/eob3_ref.json): every class's
  instructions match DAESOP's, all 3,528 pictures match Thirdeye's decoder.
- Tests: `EOB3_DATA` = the folder with EYE.RES (skip without it).

### Step 86: EOB3 E3-2 - the title menu in our window (4 Dec; aesop/font, screen, events, runtime, host; tests/test_aesop_{screen,events,menu,host}.py)
EOB3's title menu now runs from its own scripts in our window: **`EOB --eob3 [EOB3 folder]`**
(or `python eob.py --eob3 ...`; without a folder it looks as `--aesop-bench` does).
- `aesop/font`, `aesop/screen`: the "2." fonts (8x8, 6x8, Ornate) and a 320x200 screen of palette
  indices (the palette applied when presented, as the VGA DAC did): pictures with mask, mirror,
  scale and a window's clip; fills, lines, outlines, hash patterns; palettes by region (0x00,
  0xB0, 0xC0, 0xE0); numbered text windows (wrap, clip, scroll, justify) and vsprint's printf.
- `aesop/events`: EVENT.C's queue and notify list (system events wait behind application events;
  timers fire when the heartbeat reaches them) and INTRFACE.C's window table and mouse regions.
- `aesop/runtime`: the built-ins the menu uses (windows, drawing, text, events, strings, maths,
  objects, memory); sound is quiet until E3-5. Too few arguments: 0, noted in `.unknown`.
- `aesop/host`: the seam - inside dispatch_event/peek_event/getkey it reads the window (pointer
  in 320x200 pixels, keys as BIOS codes; F11 full screen), keeps the heartbeat, presents at 30 fps
  through our Display, sleeps when idle. `run()` is the DOS program chain (launch() -> Relaunch).
- The menu: Abandon the Quest quits; Introduction skips the cinematic (E3-7) and comes back;
  Gather a New Party comes back to the menu (E3-6); Continue the Quest opens the save picker, which
  waits for the save built-ins (E3-4); Summon the Heroes waits for the party import (E3-6).
- Cost: idle in the menu ~30 ops a frame, the highlight's redraw ~1,200 - nothing for the speed.
  The in-game screen and a real dungeon redraw's cost come with E3-3.

### Step 87: EOB3 E3-3 - into the dungeon (4 Dec; aesop/savefiles, eye, headless; tests/test_aesop_{savefiles,eye,play,levels}.py)
EOB3 plays: **`EOB --eob3 [EOB3 folder]`** -> Continue the Quest -> "Quick Start Party" -> the
graveyard (level 3). Moving: W/up forward, S/down back, A/left and D/right sidestep, Q/home and
E/page up turn; C the camp menu; the mouse for everything else (as the original).
- `aesop/savefiles`: SAVEGAME's files are AESOP save_range dumps (0x1A, then per slot
  {u16 slot, u32 class, u16 size} + statics; ITEMS = objects 0-999 - the kernel at 0 with the
  party's place, the party, every item - LVLnn = 1000-1999) and SAVEGAME.DIR (the slot names).
  Read and written byte for byte. **The game works in our copy**: saves/eob3/SAVEGAME, copied from
  the install the first time; the install's folder is never written.
- `aesop/eye`: EYE.EXE's own built-ins - resume_items/resume_level/restore_items/
  restore_level_objects (restore_range: each record back in its slot with its statics, then
  "restore" to each), change_level (the old level saved to its TMP, the new one restored),
  suspend_game, the save picker's list (read_save_directory, savegame_title), load_resource,
  string_compare, the maze steps (step_X/Y, step_square_X/Y, step_region, step_FDIR, distance,
  seek_direction), spell_request/spell_list, magic_field.
- `aesop/headless`: a windowless host (simulated heartbeat, scripted input) for tests: the kernel
  draws the view and party on timer ticks.
- Checked: every level 1-14 loads and draws (tests/_out/levels/); the graveyard's trail walked and
  answered "Yes" -> the forest (the scripts' own change_level); Florin Falconhand's encounter
  fires at (8,24); the mists fight a party that stands still.
- **Cost**: loading the game ~190,000 ops (once); a dungeon redraw after a move 9,000-12,000 ops,
  8-10 ms CPU here (a frame at 30 fps has 33 ms); idle ~24 ops a frame.
- Missing still: saving (camp menu Save) E3-4, sound E3-5, a new party / Summon the Heroes E3-6,
  the cinematics E3-7, our extras E3-8. do_dots/do_ice (fireball, cone of cold) not ported yet:
  they'll show as unknown until then.

### Step 88: EOB3 E3-4 - saving (5 Dec; aesop/eye save_game, write_save_directory; savefiles.Staged; tests/test_aesop_save*.py)
Camp (C or the CAMP button) -> Save Game -> a slot -> type a name -> Enter: 'Saving "..." . . . Done.'
Restore Game in camp, or Continue the Quest on the title menu, loads it again.
- `save_game(slot, level)`: ITEMS_nn.BIN (objects 0-999), LVLll_nn.BIN (the live level) and every
  other level's LVLxx.TMP copied to LVLxx_nn.BIN - written as .new files and put in place only
  when all landed (`savefiles.Staged`; each old file moves aside to .bak first and comes back if
  any step fails - a locked file mid-way included); a failed save replaces nothing, takes back
  the slot's new name, and the game says "Failed!". Slot 0 (the new game's files) refused, as EYE.C.
- Restoring copies the slot's party, then its levels, each as one commit; if the party's copy
  fails the levels aren't touched (no mixing the current party with the slot's world).
- `write_save_directory`: the names the scripts typed (savegame_title's buffer) -> SAVEGAME.DIR.
  The game's own entry stops at 26 characters.
- suspend_game writes ITEMS.TMP and the level's TMP in one commit; restore_items /
  restore_level_objects check the slot's files before touching anything.
- Typing: in a menu the window's typed character goes in as typed (capitals, digits,
  punctuation); Backspace, Return, Escape as keys. Break Camp (not C) closes the camp menu.
- All in our working copy (saves/eob3/SAVEGAME); the install's folder is never written.

### Step 89: EOB3 E3-5 - sound (5 Dec; aesop/sound, xmidi, miles_adlib, music; host voices; tests/test_aesop_{sound,music,music_play}.py)
- **Effects**: the scripts load banks of 8-bit 8 kHz clips (load_sound_block: a NUL-ended table of
  resource numbers; COMMON at 0, the level's from 50) and play them by number (sound_effect) -
  e.g. a sword swing on a right click. At most 4 at once (the rest dropped, as the original); the
  game's "Turn Sounds Off" (set_sound_status) and our settings' sound "off" silence them.
- **Music**: EOB3 has no background music in the dungeon. It plays cues of 8-30 s when you travel
  between areas and at a few places (20 of them; play_sequence(MT-32, AdLib, PC speaker) from the
  level transitions). We play the AdLib one as ADLIB.ADV did: XMIDI (`aesop/xmidi`) through AIL's
  AdLib driver (`aesop/miles_adlib`, ported from ScummVM's miles_adlib.cpp, OPL2) on our own OPL2
  chip (`opl.py`, as EOB1/2), with the instruments from **STDPATCH.AD** in the EOB3 folder.
  Rendered a quarter second ahead on a thread (about 0.15x real time here); a new cue replaces
  the playing one; our music volume applies (0 = none). No STDPATCH.AD: no music, one log line.
- The character creation theme (CHGE) loops forever; it'll be heard with E3-6. MT-32 not planned.

### Step 90: EOB3 in the launcher (5 Dec; games/eob3, launcher.py, game.py, aesop/host.display_prefs; tests/test_launcher_eob3.py)
- Pulled ahead of E3-8 so EOB3 can be played from the Steam Deck: **Game** now cycles EOB 1 -> EOB 2
  -> EOB 3. `games/eob3` is a GameDef with `engine="aesop"` (recognised by EYE.RES); its engine
  fields are placeholders this engine never reads. EOB1/EOB2 are `engine="eob"`.
- On EOB 3 only Game, Sound (AdLib / Off), Screen, Scaling and Launcher apply; the rest show "-"
  greyed and can't be changed, and the Start choices are greyed (EOB3 has its own title menu).
  Nothing is reset, so EOB1/2 keep their settings.
- EOB3's folder has no fonts the launcher can use, so it draws with EOB1's or EOB2's. With neither
  found, PLAY is implied: the launcher is skipped and EOB3 starts.
- PLAY on EOB 3 (or `--game eob3`, or the last game played with the launcher skipped) closes the
  launcher's pygame and runs `aesop.host.run(folder)` with the remembered Screen and Scaling.
- Note: EOB3 has no game-controller support yet; on the Deck it is played with the trackpad as
  a mouse (left / right click).

### Step 91: EOB3 E3-6 - the party (5 Dec; eob3_faces, eob3_party, aesop/transfer; faces/hud/chargen/saveload; host; tests/test_eob3_faces, test_aesop_transfer, test_eob3_party, test_aesop_party_play)
- **Faces, all three games** (the user's choice): with an EOB3 folder known (`eob3_faces.find_eye_res`),
  EOB1/2 draw EOB3's redrawn portraits for the pool's 0-52 (EOB1's NPCs Anya..Keirgar are its
  44-52) and offer EOB3's new 53-68, converted to the colours the game's own faces use. The pool
  is 0-68 (`faces.POOL_SIZE` 69); on offer 0-43 and 53-68 (60); 44-52 and 69-81 locked out; no sex
  filter (the default face is the next free one). Enhanced graphics keep the hi-res portraits;
  53-68 have none and show enlarged. EOB1's record can't hold 44-68: a stand-in (53-68: face 0)
  and the extras keep the face (`T.RECORD_FACES`: EOB1 44, EOB2 69). No EOB3 folder: the originals.
- **The party transfer** (`aesop/transfer.py`): EYE.RES's xfer object reads a file in EOB2's
  save layout through player_attrib / item_attrib (offsets and the item type -> class table and
  body placement from Thirdeye). open_transfer_file brings the world's items to life from
  ITEMS_00.BIN first (xfer takes the free item slots it sees); write_initial_tempfiles writes
  ITEMS.TMP as the new game's file with the live party and items in it (slots 0-31 - the kernel,
  made after - and the NPCs 36-41 as the new game has them; the default party 32-35 and its
  things gone) and LVLnn_00.BIN -> LVLnn.TMP.
- **Gather a New Party**: the chgen relaunch opens our EOB2 character creation in the EOB3 window
  (needs the EOB2 folder), EOB3's CHGE theme playing; every class at level 11 by EOB3's own
  experience tables (CHGEN.EXE's: fighter 750,000, mage 375,000, cleric 675,000, thief 220,000,
  paladin/ranger 900,000), hit points rolled level by level; EOB2's starting kit. Then the new
  party boot: the party in the graveyard. Esc: the menu.
- **Summon the Heroes of Darkmoon**: a list of our EOB2 slots and the EOB2 folder's EOBDATA0-5.SAV;
  then the game's own "Do you wish to proceed?"; the save's first four come across.
- No EOB2 folder: a log line and the menu (both options).

### Step 92: EOB3 E3-7 - the films (6 Dec; aesop/gff, aesop/acf, aesop/cine, host.play_film; docs/eob3/cine_acf.md; tests/test_aesop_gff, _acf, _cine, _film_play)
- EOB3's four films play instead of being skipped: INTRO (the title menu's Introduction), LICH,
  DARK (mid-game), FINALE. The scripts launch `cine.exe` with argv-style arguments
  ("cine.exe", "1", "1"): the first number is the film, in CINE.EXE's order 1 INTRO, 2 LICH,
  3 DARK, 4 FINALE (`host.film_name`).
- `aesop/gff.py`: the GFFI container; BMP/BMA chunks are bitmap files back to back, pictures
  in Thirdeye's run-length format (a mask: animation frames are deltas).
- `aesop/acf.py` + `docs/eob3/cine_acf.md`: the films' ACF scripts, opcodes read from CINE.EXE
  (16-bit Borland C++ DOS; its jump table, its routines, its own routine names). The clock is
  the film's music: a tick per XMIDI callback (controller 119 = 127) - CINE.EXE's callback
  counts them; each film's AdLib song has them throughout.
- `aesop/cine.py`: Film runs the scripts in CINE.EXE's per-film order (INTRO's 7 before 6) on
  two pages: palettes colour by colour, LoadBitmap/DrawBitmap/ShowBitmaps, NextFrame (deltas),
  waits, fill, fades to a colour or a PAL chunk, the dissolve (Pixelate: CINE.EXE's 17-bit
  pixel order), three wipes, INTRO's parallax pan. Pictures end with the last script and the
  song is cut, as CINE.EXE does: INTRO 90 s, LICH 24 s, DARK 24 s, FINALE 104 s.
- The host plays a film on its canvas with its song on the music channel; a key, click or pad
  button after the first frame skips it (all four - the original let only the Introduction be
  skipped); a closed window quits; a missing film: a log line and the game goes on. Movies on
  Enhanced plays hires/eob3/video/<Intro|Lich|Dark|Finale>.mkv/.mp4/.webm instead when there
  is one; the launcher's Movies option applies to EOB 3 now.

### Step 93: EOB3 E3-8a - controller support (6 Dec; eob3_pad, aesop/events.live_regions, host; tests/test_eob3_pad, test_eob3_pad_play)
- E3-8 split by the user: 8a controllers, 8b widescreen, 8c full launcher support, 8d gambits,
  8e chat boxes and smooth movement.
- A pad plays EOB3 as EOB1/2's (the user's choice: consistent): gamepad.Pad and the shared
  controllers unchanged; `eob3_pad.Mapper` turns their actions into the keys and clicks a
  player would make on EOB3's screens (positions from the scripts' own click regions).
  Dungeon: stick/D-pad walk and turn (EOB3's Home/PgUp), L1/R1 sidestep (its left/right arrows), X/Y/A/B the row's hands (tap a right
  click, hold a held left click), L2 the next row with someone in it (the NPC row when its box
  is drawn), Start the chosen character's inventory, Back CAMP, right-stick flicks into the
  view. Inventory (its header region is listened to only while open): the stick between
  slots, plate, arrows and page corner with a yellow frame; face tap/hold on the slot; L2/R2
  the previous/next character; L1/R1 the page; Start/Back close. Spell panel (a book or holy
  symbol tapped; its region (0,120,116,175) is listened to): the D-pad/stick steps a frame over
  the nine level tabs, six spell lines and ABORT SPELL, A/Start clicks, B/Back aborts.
  Menus (the game's own "menu up" - camp, dialogs, save/restore, the title): EOB3's menus take keys, so the
  stick/D-pad are arrow keys, A Enter, B/Back Esc (the game highlights its choice).
- A hold is released when its button comes up, the screen changes, another pad action comes,
  or the pad is unplugged. A tap is one click (down, up two frames on); the host's button
  state never keeps a pad tap's right button. The shared controllers re-open after the
  launcher's pygame.quit() (controllers.shared checks the subsystem).
  The frame shows once the pad is used and hides when the mouse moves. Character creation
  and Summon (our EOB2 screens) keep EOB2's pad controls, now that the host opens the pads.

### Step 94: EOB3 E3-8b - the wide view (6 Dec; widescreen.py EOB3 section, aesop/wide.py, host; tests/test_widescreen_eob3, test_aesop_messages, test_aesop_wide, test_eob3_wide_play)
- EOB3 in EOB1/2's wide layout (settings `layout` wide / wide_16_9 / original, default wide;
  `--layout`; the launcher's Layout now offered for EOB3). widescreen.py keeps the one layout:
  EOB3's source rectangles (SRC3_*), `State3`, `pieces3`, `whole_frame`, and `to_game_in` /
  `to_screen_in` (EOB1/2's `to_game`/`to_screen` call them, unchanged).
- Pieces: the view, the party boxes (the NPC row when drawn), the arrows and CAMP under the
  view, the compass - and the spell panel that replaces it - bottom right where EOB1/2's
  spellbook opens; the inventory over the right column, the left column as last seen.
- The message strip isn't shown as pixels: aesop.wide.MessageLog keeps what the scripts print
  into it (Screen.on_print; messages come in parts, each starting with "\n") and the message
  box shows the latest lines (TrueType ui/fonts/FONT6 when there is one, white).
- Never a hole: off the playfield (the arrows not listened to: title, menus before the game)
  or with any live click region outside the known areas (view, party panel, compass, arrows,
  CAMP), the whole 320x200 frame is fitted and centred instead.
- aesop.wide.WideView composes at the window's size (no 1920x1200 picture shrunk; ~2-3 ms a
  frame at 1280x800), pictures ui/layout/background, view_frame, message_box, map_box from
  the hi-res folders (plain colours without). The pointer: the game's shape (arrow or held
  item) at the real mouse, 6x the layout's size; over the background the game isn't told of
  the move and a press does nothing. The pad's frame is mapped through the pieces.
- Character creation, Summon and the films swap back to the classic 320x200 canvas while
  they run (Host._classic).
- The automap (map box empty for now) is its own step after E3-8e (the user's choice).

### Step 95: the pad's swap, all three games (6 Dec; gamepad, actions, game, renderer, eob3_pad, aesop/host; tests/test_pad_swap, test_gamepad, test_eob3_pad, test_eob3_pad_play)
- L2/R2 now act when let go (all their uses: rows, the inventory's characters, EOB3's rows);
  both held together SWAP_HOLD_MS (2 s, counted from the second) give ("swap",) once, and
  neither acts when let go (gamepad.Pad).
- Swap mode, dungeon only: a highlight on a character (EOB1/2: the spell-target highlight,
  gamepad.target_shown; EOB3: the pad frame round the box, eob3_pad.BOXES3); D-pad / stick
  move it over present characters; A picks (EOB1/2: actions.name_clicked; EOB3: a right-click
  on the name, the game's own swap with "Swapping. . ."); the second pick swaps and ends it;
  B / Back lets go (the first pick too); the inventory or camp ends it.
- Logged for mouse and pad alike: "Swapping <name>..." then "...with <name>"; nothing on a
  cancel (the same character twice). EOB1/2: game.show in name_clicked; a swap finished or let
  go by the mouse or Esc ends the pad's mode; no swap mode over the spellbook. EOB3: the host
  keeps the names printed in the boxes (on_print); the game's own "Swapping. . ." in a box is
  the first pick, that box's name printed again means EOB3 let go, and a right-click on
  another name (not in the inventory; in the camp too, where EOB3 allows it) is the second;
  the lines go into the game's message strip (window 0), so the classic strip and the wide
  history both show them. EOB3 keeps its swap across the inventory and the camp, so do we.

### Step 96: EOB3 in the export tool (6 Dec; export_eob3.py, export_assets.py; tests/test_export_eob3)
- `python export_assets.py --game eob3 --data-dir <EOB3> --out eob3_assets [--zip]`: every
  EYE.RES shape (3528 pictures in 312 tables), the 55 palettes (swatch + colours), the fonts
  (reference sheets) and every picture of the four films (696), as RGBA PNG with a
  pictures.json / film.json per folder (resource, shape, size, hot spot, palette).
- The shared faces (pool 0-68) under the exact keys EOB1/2 read (faces.hires_key or
  portraits/characters/portraitNN, spaces kept) in common/, 32x32 padded as
  eob3_faces.to_indexed: the master copies (README). EOB3's NPC portraits (69-81) in
  eob3/portraits/npcs/. Everything else under eob3/<kind>/ with sanitised names.
- Colours as the game shows them: Fixed (Title / Reward) with the band palettes laid in as
  aesop.screen.set_palette does - a region palette at 0xB0, a monster's at 0xC0 or 0xE0 (by
  its pictures' indices), a scene's at 0xB0-0xFF (measured from a run and from the
  pictures). Pictures whose colours lie below 0xB0 are exact. The Temple's sets and a few
  others (no level of theirs reached) are "(guessed)" and listed in the README.
- Films: each picture in the palette its own colours are brightest in within 5 s of its
  first draw (the films fade in). Animation frames after the first are only the changes
  (as stored); composed/ has each built up in full, for reference (not in hires_names).
- Zips: eob3_walls, eob3_monsters, eob3_ui_items, eob3_portraits (with common/),
  eob3_scenes, eob3_films. EOB1/2's export unchanged.

### Step 97: EOB2 fixes and Identify (7 Dec; items, assets, games/eob2/tables, script, game, spells, camp, saveload, transfer; tests/test_eob2_fixes)
- Spell weapons (items 11-16 made by Flame Blade, Shocking Grasp, Vampiric Touch) are named
  after their spell (by icon, items.SPELL_WEAPON_NAMES) - name 0 was EOB2's "Mouse Pointer".
- EOB2's flying spells drawn: MAGIC_OBJECTS asks for THROWN.CPS sprites 9-12, which live in
  larger cells beside the 9 item sprites (T.THROWN_SPELL_CELLS: fireball, lightning bolt, ice
  storm, magic missile at x 64, 64x32 each, all colours), smaller sizes shrunk as the items'.
- The automap's "something to do" marks: EOB2's scripts are read with EOB2's own condition
  codes (script._tests_item_v2: item last used, in hand, on a square, carried, an item used
  here) - EOB1's codes took EOB2's "wall on a side" for "items on a square", so the
  breakable braziers looked like locks; tests for "any item used" or "a melee weapon" (barrels,
  windows, statues, frail walls: secrets) don't count. A lock is marked done when its script
  changes a wall or uses up the key in hand (level 9's four keyholes change no wall).
  EOB1's marks unchanged.
- Identify in EOB2 as EOB1's: a 1st level spell every mage knows (mage list 33, spell 70),
  everything the target carries. Improved Identify: everything the whole party carries.
  camp's memorise page reaches past list 32; saveload's Identify number follows the game; the
  original-format record keeps no Identify (in our extras, as EOB1's).
- A transferred EOB1 item with a name of its own EOB2 hasn't got (the Plate Mail of Great
  Beauty, -3: "cursed" is right) keeps it (transfer._keep_own_names, EOB1's ITEM.DAT names
  from the settings' EOB1 folder) in items.own_names - the record keeps EOB2's name for its
  kind (the original save stays valid), our extras the own name (item_names).

### Fix (2026-12-17): EOB2 Amiga, level 9's floaters are silent
- Wisps, beholders and gas spores played the teleporter's sample: the `("L9", 36/37)` substitute in
  `games/eob2/substitutes.py` (their walk slots are empty on the Amiga). Now `""` = quiet on purpose
  (`named_effect` returns None for it); test in `tests/test_eob2_sound.py`.
- Not done: AdLib's wisp sound isn't borrowed for the Amiga option (each option plays its own files).
  Open: the floaters' attack (39) falls back to slot 38 (`Magick`) on level 9 - say if that is wrong too.

### Change (2026-12-19): EOB1's NPC encounters can use a redrawn picture
- `hires/eob1/screens/<Name>.webp` (any picture format) replaces the whole scene (the 176x120 view, so 1056x720
  at 6x) instead of the sprite: Shindia first (`npc.NPC_SCENE_PICTURES`: Taghor, Armun, DwarfCleric, DrowPatrol,
  Shindia, Xanathar, DarkRobedFigure, Keirgar). `NpcView.draw` notes it as an image after the original's pixels,
  so with no picture made nothing changes. Static for now (no animation). EOB1 only. `tests/test_npc_picture.py`.
- Also (same day): `screens/DwarfKing` (the king woken, beside Armun), the six raised beside the cleric
  (`Anya`, `Beohram`, `Kirath`, `Ileria`, `Tyrra`, `TodUphill`), and `screens/KeirgarReturned` for the two pages
  as the prince is given back (the original draws no new scene there: Armun's stays, so the picture is ours).
  `npc.scene_picture(index, sub)`.

### Change (2026-12-20): EOB1's Music: Enhanced / Sega CD
- The launcher's new Music row (EOB1, with the disc in place): Enhanced (the music files, as before) or Sega CD.
  `segacd.py` reads the player's US Sega CD disc - its .cue and .bin tracks in `<EOB1 folder>\segacd\` (or one
  folder down; with more than one .cue, the USA one) - and streams a track to Pygame's music player as a WAV
  (44.1 kHz 16-bit stereo, from INDEX 01). Nothing is converted. Settings: `"music": "enhanced" | "segacd"`.
- Which track when (ScummVM): title 2 (also under our PC intro's four cues, once), character creation 8, camp 11
  (looping; back to the level's track when the camp closes), levels 1-3 track 7, 4-6 track 6, 7-9 track 4,
  10-11 track 5, 12 track 10 (the boss fight too); level 5's dwarves' area (x 14-19, y 7-14 but (14,14); and
  (17,6)) track 12, changing as the party moves (`audio.party_moved`). The ending keeps the original's music.
- `camp` joined `music.OWN_CUES` (with music files and none named camp, nothing changes). `level_music` takes the
  party's block. Sega CD music works with any graphics; with no disc found, a log line and the music files.
- Tests: `tests/test_segacd_music.py` (a stand-in disc; your disc if it's in place: 55 tracks, little-endian).
  `test_launcher_games` 'opened on EOB1' fails with or without this change (not looked into).
- Regions (checked 2026-12-20): US = Europe in data (the program files differ: PAL) and audio (rips offset ~2 s);
  Japan differs in text, fonts, levels, faces, cutscene data and audio track 18. US only, by the user's choice.

## 2026-12-20 - Launcher redesign (1280x800, art, dropdowns, controller + mouse)
- The launcher is now drawn with Pygame at 1280x800 (scaled to the window, letterboxed) in `launcher_ui.py`, from one
  layout (`launcher_layout.py`: `Item` rects, the open dropdown, `hit`) that drawing, mouse and focus all share.
  `launcher.py` keeps the state and input (`Launcher.send(Event)`, `items()`, `choose_game`, `set_data_dir`,
  `find_data_dir`, `game_status`, `run(cfg)` - unchanged contract; `game.py` untouched).
- **Adding an option = one `Option(...)` in `launcher_options.py`** (key, label, page front/display/advanced, choices,
  and optionally applies / hint / unavailable(ui, value) -> reason / testing). It then appears, steps, scrolls and
  saves. Unavailable choices show greyed with their reason in the hint bar (Sega CD without the disc, Continue with
  no save). `Launcher.choices()` = pickable ones; `all_choices()` = all.
- Screen: three game cards (selected one lifted, gold outline), the game's logo, Start / Sound / Music / Movies,
  links to the Display and Advanced pages, the Files box (path shown with `/`), Play / Quit, a hint bar.
  Two-choice options flip on click/Enter; others open a list (8 rows then scroll; wheel too). Enter on a game plays.
  Keys: arrows/Tab, Enter/Space, Esc (back, then quit). Pad: D-pad, A, B = back (never quits), Start = play
  (`pad_keys` now gives "back" and "play"). Mouse: hover focuses, click, right-click closes/steps back, wheel.
- Art: `launcher_art/` (made by `tools/make_launcher_art.py <source> <out>` from the covers/logos in
  `F:\Projects\EOB\Launcher`: covers 480 px tall, logos 800 px wide, blurred backdrops 1280x800; ~0.85 MB) and the
  font `launcher.ttf` (= `hires/common/ui/fonts/font8.ttf`, the same as font6). The font has no arrow/tick glyphs
  (drawn as shapes) and its backslash looks like a bar (paths use `/`). Missing art/font: plain text cards.
  `EOB.spec` bundles `launcher_art` and now lists `launcher_options/layout/ui` and `segacd` (it was missing from the
  frozen build's module list).
- The launcher no longer needs any game's files to draw: an EOB3-only install opens it too (it used to skip straight in).
- Tests: `test_launcher_art/options/nav/ui/run` (new), `test_launcher`, `_games`, `_eob3` ported to real Pygame (dummy
  drivers; `tests/_pgquit.py` ends a `run()` loop). `test_launcher_games` pinned: it no longer lets `run()` search
  near the program (which found the real EOB2 folder - the old 'opened on EOB1' failure). `test_launcher_eob3`'s
  'EOB3's folder for the AESOP engine' still finds the real EOB3 folder next to the program when one lies near it.

## 2026-12-20 - Portraits option (Original / Sega CD / Enhanced)
- Setting `portraits` (default `enhanced`), front page of the launcher after Music. Design: `docs/superpowers/specs/2026-12-20-portraits-design.md`.
  `enhanced` = today's (redrawn faces and b/c variants in the Enhanced view); `original` = PC faces only, no redraws or variants, any View;
  `segacd` = the US disc's faces in any View (greyed until the disc is in `<EOB1 folder>/segacd`; missing/damaged disc: falls back to enhanced, log line).
  All three games share it (the face pool is shared). EOB3's own 53-68 faces have no Sega version and stay. Saves unchanged.
- `segacd.read_file(disc, name)` reads ISO9660 files straight from the data track (no extracted folder needed); `segacd.faces(disc)` decodes
  FACE (53 x 32x32, 4 bpp, 16 tiles column-major) with the palette table in MPROG at 0x3E2C (palette 7; 16 big-endian words, R bits 1-3, G 5-7, B 9-11).
- `hud.FACE_STYLE` / `hud.FACE_DISC` (set by `game.py` from the setting); `_apply_face_style` maps the disc faces into the game's palette
  (`eob3_faces.to_indexed`) and clears redraw keys. EOB3's AESOP screens: `hud.segacd_face_folder()` writes the faces once as 192x192 PNGs
  (`<saves>/segacd_faces/portraits/...`, named as the redraws) and `aesop/host.py` puts it first in the enhanced view's folders;
  `Replacements.faces = False` (Original) drops all `portraits/` pictures. In EOB3's Original View the same faces are patched into the loaded resource
  (`eob3_faces.use_segacd_faces(res)`: Portrait 0-52, 31x32, each pixel to the nearest colour the original faces use; `ResFile.patch`,
  in memory only), so the Sega faces show in every View of all three games.
- Tests: `test_segacd_faces`, `test_portraits` (new, in SUITE); `test_launcher_options/_nav`, `test_movies` updated for the new front-page row.

## 2026-12-20 - Sega CD cutscenes, step 1 (scene loader + interpreter)
- Design: `docs/superpowers/specs/2026-12-20-segacd-cutscenes-design.md` (native player, a port of ScummVM's SegaSequencePlayer; US disc only).
- `segaseq.py`: `load_scene(visual_bytes, n)` (VISUAL is read from the ISO by `segacd.read_file`; scene n at (n-1)*0x3C000, minus 0x8000 from 54
  and 0x18000 more from 55; 53 is 0x34000, 54 is 0x24000; 53 chains into 54), `decode_frames` (u16 size, u16 time in 1/60 s, u16 opcode, args;
  a command may read past its size, as in the original, so frames keep 24 spare bytes), `Interpreter(scene, backend).tick(now_ms, fast)`.
  The backend (display, audio) gets begin_scene / fill_rect / load_vram / init_sprite / move_* / fades / scroll / palettes / text / play_track /
  stop_track / orb_zoom / frame. Text on this disc is Shift-JIS full-width Latin. `segaseq_tables.py` = ScummVM's tables for the disc.
- All 56 scenes decode and run to their end (fast mode) in `test_segaseq`; 36 of the 40 commands are used. Next: `segavdp.py` (the display).

## Sega CD cutscenes, step 2: the display (2026-12-20)

- `segavdp.py` emulates just enough of the Mega Drive VDP to show the scenes: 64x64-tile planes A and B and the window plane (the subtitle bar), 80 sprites, four fading palettes, scroll timers and the intro's orb zoom. Planes are cached as pre-composited 8-bit surfaces and only dirty cells are redrawn; a frame is skipped when nothing changed (about 100 s of scene in 8 s of CPU, pure pygame, no numpy).
- `segatext.py` draws subtitles with the disc's own font (FONTK12, 12x12 Shift-JIS glyphs and table widths) into the 38x6-tile text box.
- Gotchas: draw on an identity-palette canvas and show a copy with the real 64-colour palette (blitting after `set_palette` remaps indices). The orb-zoom source surface needs the identity palette too. `fade_to_*` and `wait_for_palette_fade` block the script, so `VDP.busy()` gates the Interpreter.
- `tools/segaseq_view.py <EYE folder> <scene> <outdir> [seconds...]` writes PNG stills. Scenes 53/54 (intro), 20, 55 and 56 (endings) were checked by eye.
- Tests: `test_segavdp` (tiles, flips, priority, sprites, scroll, window, palettes, fades, subtitles, scenes on the display) and `test_segaseq`; both are in SUITE. New modules are in `EOB.spec`.
- Next: step 4 (Movies option).

## Sega CD cutscenes, step 3: the player (2026-12-20)

- `segaplayer.play(clock, source, scene, muted=False)` runs a scene (53 chains into 54) in real time at 60 Hz, drawn at 640x448 for the display to scale; it returns True (ended or skipped), False (window closed) or None (no disc / can't play: the caller shows the original), as `movies.play` does. `source` is a Disc, a .cue or the EYE folder; the disc's files are cached.
- Music is the disc's CD tracks through pygame's music channel (`Music`), started by the script's own play_cd commands (the endings start track 2). Sound effects are ignored.
- A key, click or pad button skips it after `SKIP_LOCKOUT` = 3 s, as for the other movies. A skip ends the whole cutscene (both halves of the intro).
- Not done: pause. `now`, `events` and `show` can be injected for tests (fake clock; `test_segaplayer`, in SUITE and `EOB.spec`).

## Sega CD scene viewer (2026-12-20)

- Scenes 1-52 aren't mapped to game moments yet, so `segaviewer.py` plays any scene 1-56 on request with its number in the corner: launcher Start list "Sega CD scenes" (greyed without the disc in EOB1's segacd folder) or `--sega-scenes`. Left/Right (or d-pad) change the scene, Up/Down by 10, Enter/A plays, a key or button ends the scene (0.3 s lockout here), Esc/B leaves (the game then exits).
- `segaplayer.play` gained `screen`, `lockout` and `label`. Tests: `test_segaviewer`.
- Decided with the user: Movies becomes four choices (Original, Enhanced, Sega CD, Enhanced Sega CD); Music stays its own Enhanced / Sega CD setting. Step 4 waits for the user's list of where scenes 1-52 belong.

## Sega CD cutscenes, step 4: the Movies choices (2026-12-20)

- Movies has four choices for EOB1 (two for the other games, which treat the Sega CD ones as Original / Enhanced): Original, Enhanced, Sega CD, Enhanced Sega CD. The Sega CD ones are greyed out without the disc in EOB1's segacd folder (then they're Original / Enhanced). Music stays its own setting. `segacut.configure` decides what applies; `game.py` passes the result on as `args.movies`.
- Where the scenes go (from the user's list, checked against ScummVM's EoBEngine::runNpcDialogue): the intro is 53 (runs on into 54); the ending is 55 when Xanathar was crushed in the trap (`Game.xdth`, set when his death sequence runs) and 56 when he died any other way; and in a conversation the scene whose number is the *text number* replaces that text (Shindia's first speech is text 14 and scene 14). So scenes 1-45 are reached through `npc.py` alone: `Context.txt`, `run_dialogue`, `npc_join_dialogue` check `sega_active()` and play `segacut.play_scene(n)`; the buttons follow the scene. The Armun duplicates (17, 26, 29-31, 46-52) are simply never asked for. Scenes 29/30 and 44/45 are the PC texts for the JOIN macro, which the Sega CD skips (a plain "X joins the party"); 44 is Armun's goodbye. The user's list skipped 38: the raised adventurers are 32+2n (resurrected) and 33+2n (refused), n = 0..5, so 38 is Illeria resurrected (the long ones, 30-40 s, and the refusals, 6-10 s, alternate: that's how it was checked).
- Sega CD buttons: where ScummVM's DLG macros have the repeat flag (and every join question) a "Repeat" button plays the scene again; MORE after a TXT scene comes with Repeat, TXTNB scenes have no button. The PC-only lines (texts 17, 26, 31) are skipped, as there.
- Enhanced Sega CD: an encounter with a redrawn picture (hires/eob1/screens/...) and an enhanced View shows the picture and the PC text as Enhanced does; the others get the disc's scene. Enhanced Sega CD's intro / ending: our movie if there is one, else the disc's scene.
- The scene is played fullscreen by `segaplayer.play` (a 640x448 canvas through the display, the game's own canvas put back after), a key or button ends it after 0.5 s (3 s for the intro and ending), the level's music resumes after. The disc's credits and stats after the ending are not done: the ending scene is followed by the usual menu.
- Not tried in a real window or on a controller yet (the tests record the scenes and fake the clock): `test_npc_sega`, `test_segaplayer`.

### Sega CD conversations: the held picture, numbered pictures (2026-12-20, the user)
- After a scene the buttons used to show the sprite again. Now the scene's last full-colour picture (`segaplayer.last_frame`: the last frame shown with no fade on it, so not the black it ends in) stays in the view: in an enhanced View it is saved under `<saves>/segacd_scenes/` and found by key through `hires.DYNAMIC` (a Pack checks it after its folders); in the original View it is pasted into the page in the page's colours.
- Redrawn pictures can now be named by the scene/text number: `hires/eob1/screens/14-Shindia.webp` (the text number, as scene 14) and `15-Shindia.webp` for when she goes on. Any name after `<n>-`. `Context.pick_picture(n)` shows it when that text comes up, in every Movies choice with an enhanced View; the older whole-encounter names (screens/Shindia) still work in Original and Enhanced, and are no longer used by Enhanced Sega CD.
- Enhanced Sega CD: a text with a numbered picture shows it with the PC text and the *disc's voice* (every scene 1-52 starts one CD track: 13 for scene 1, 55 for 14, 56 for 15 ...; `segacut.scene_track` finds it by running the scene's script); a text without one plays the disc's scene. The voice stops and the level's music comes back when the conversation ends.
- Voice cut off (the user, 2026-12-20): the voice played under 14-Shindia in tests but not in the game. Walking onto the encounter's block opens the dialogue and then, in the same step, `Game.update_music` / `audio.party_moved` start the level's music over it (they load into the same mixer.music channel). Both now wait while `segacut.voice_active()`; `end_voice` brings the music back. Could not be reproduced without the move, so this is the likely cause rather than a seen one.
- Scenes 11 (the cleric) and 44 (Armun) have no words at all, they are the idle blinks the Sega CD showed while choosing; the user's call: not used (`segacut.SILENT`), the PC text takes their place (the cleric's "already used" line, Armun's parting line). Checked by running the scripts: 43 is Tod Uphill refused ("Your loss...fools."), 44 is silent Armun, 45 is Armun's first speech (a duplicate, unused). So the user's list from 39 on was one out, as noted above.

### Sega CD ending extras, and the test-suite pass (2026-12-20)

- `segaending.py`: after the ending scene (55 the trap, 56 otherwise) `segacut.play_ending` rolls the disc's credits
  (`kEoB1CreditsStrings2`, the US text, in FONTK12, scrolling ~31 px/s as the disc) and then the "Search results"
  screen (ScummVM `seq_segaFinalCredits` / `seq_segaShowStats`). A key or click skips a part (0.5 s lockout).
  Not ported: the credits' decorative tile frame, the closing picture, the Beholder-bonus password, and the arrows and
  special-searches lines (we keep no such counts). `Game.total_steps`, `total_kills` and `play_ms` are new, saved in
  the slot's extras ("totals"). `segatext.SegaFont.rows` sets the drawing height (the subtitle box by default).
- The launcher's Start list shows "Sega CD scenes" for EOB1 only (it was in EOB2/3's list as well).
- Tests: `test_segaending` is new; `test_npc_sega` stubs the credits. Test fixes (not code): `test_eob2_hunt` (an f-string
  with nested double quotes: Python 3.12 only), `test_eob3_party` (looked up the real EOB2 folder), `test_launcher_eob3`
  (found an EOB3 folder beside the project instead of the remembered 'F').
- Still open: `test_faces` (EOB2's CHARGENA portraits 44-47 differ from EOB1's by 5-9% of pixels with these assets; 50 is
  identical - assets, not code, as far as I can tell) and `test_aesop_host` / `test_eob3_pad_play` (never finish in the
  Linux sandbox: stuck in the character-creation loop with the dummy video driver; run them on the PC).

### Status icons on the portraits (2026-12-20)

- Assets/Icons.webp is cut into 18 icons: `hires/common/ui/status/64/<name>.webp` (128 px masters in `128/`).
- `statusicons.py`: which icons a character shows - debuffs first (poisoned, paralyzed, petrified, starving at 0 food,
  unconscious, cursed = an equipped cursed item), then buffs by kind of bonus, as Spells.xlsx groups them: `ac`
  (Armor, Shield, Protection from Evil, Vestment), `hit_roll` (Bless, Prayer, Aid), `haste`, `stoneskin` (while it has
  hits). Dead: none. Fear, blind, slowed, charmed, energy drain, diseased: pictures only, the game has no such states.
- `hud.draw_character_box` records them as 6x6 game-pixel images (32 px in the enhanced view at 5x) in a row
  from the portrait's bottom left corner (flush, past the hidden left trim), at most four; enhanced graphics only (layout key `status_icons`, default on). The
  renderer's cache key gained the party effects and the stoneskin/aid counters. EOB3's AESOP HUD has none yet.
- Test: `test_statusicons`.

### Starting spells, and the rest's audio (2026-12-21)

- `party.give_starting_spells`: a cleric has Cure Light Wounds and a mage Magic Missile memorised and ready (a positive
  slot number, first level) - in a new party (`start_party`: EOB1, EOB2 and EOB3's creation), in a party carried from
  the game before (`transfer.convert_stats`, EOB1 -> EOB2) and in an EOB2 party summoned into EOB3
  (`eob3_party.with_starting_spells` patches the spell slots of the save's bytes). Only when the character has no spells
  memorised or waiting; none for paladins and rangers; one spell, whatever the level. EOB2's original starting book has
  no Magic Missile, so it goes into the mage's book (the chargen test expects 0x81CB6 | 8).
- Rest (camp > Rest, EOB1/EOB2): `audio.rest_begin` silences every sound effect (play_sfx, environmental sounds) and plays
  camp.ogg from the music folders, else the character creation music (chargen.ogg, or the game's own song);
  `rest_end` brings the effects back and the music ends (the level's music returns via `Game.update_music`; camp.ogg
  goes on, as it already does when the camp opens). Sega CD music: unchanged (the effects are still quiet).
  `Camp.rest_party` wraps `_rest_party`, so every way out of a rest ends it. Not done: EOB3's own camp (the rest is a
  script inside EYE.RES: messages 294 "rest", 308 "sleep", 310 "attempt to rest", 285 "interrupt resting").
- Tests: `test_start_and_rest` (new); `test_transfer` and `test_eob2_chargen` expectations updated.
- Fix (2026-12-21): with the Amiga sounds on, the rest's music switched the Amiga sound set (intro, then back to
  in-game): `select_set` flushes the bank and the render cache, so every effect and EOB2's encounter themes were
  rendered again in the background after each rest - the smooth movement slowed down until they were done (an
  interrupted rest soonest). The song is now read from the intro set in place (`Player._rest_song`); the set is never
  changed.

### Launcher: the Amiga sound choice survives a game without it (2026-12-21)

Switching to a game with no Amiga sound (EOB3, or a folder without the files) made the sound AdLib for good. The launcher
now keeps the wish (`sound_wish`, saved with the settings) and gives Amiga back on the next game that has it; choosing a
sound by hand clears the wish. `Launcher._fit_sound`; tested in `test_launcher_games`.

### Spell changes, the drow before Shindia (2026-12-21, the user's design)

A "turn" is one of the monster's own turns (its unit's timer, ~1.4 s on most levels), as the hold spells count.
- **Cures** (light/serious/critical): + caster level x spell level (1/4/5) - `spells.cure_bonus`; the healers of a long
  rest too. Scrolls cast at 9; paladins at level - 8. Heal and Lay on Hands as they were.
- **Ice storm**: only the square it reaches (not the four around). The party's own stays there - `magic.IceStorm`,
  `Game.ice_storms` - for 5 turns of 25 ticks: a hit (1d6 x level, save for half) on landing or on coming in, then once a
  turn while they stay; the party too. With nobody hit it settles where its flight ends. Cast at a wall right ahead it
  strikes the party once, as it always did, and doesn't stay; a monster's own storm strikes once and doesn't stay.
  Drawn as the flying spell (`scene._draw_flying`) with a burst each turn. Gone on leaving the level, resting or loading.
- **Cone of cold**: 25% for each monster it hurts to be frozen 5 turns (`spells.freeze_monster`: mode 10). One that evades
  the spell isn't; nor EOB2's hold-immune kinds.
- **Melf's acid arrow**: 1d4 on each of the monster's next 3 turns (`Monster.acid_turns`, `magic.acid_turn`); another
  arrow starts the three again. Not saved.
- **EOB3**: the same, in `aesop/spells3.py`, around EOB3's messages (cast cleric/mage spell, heal, roll for damage, missile
  spell damage, damage all in square, my turn). Its ice storm keeps its own 3d10. `do_dots` (explosions) is ported at
  last, as an overlay that doesn't stop the game (`Host.dots`, `magic.burst`): fireballs etc. show too. do_ice (the cone's
  vortex) still isn't. "explosion effect" leaves the view cleared: draw it again after.
- **Level 10 (EOB1)**: four drow (type 12, as level 7's) at (21, 23) and (21, 24), the corridor to Shindia's door -
  `EXTRA_MONSTERS`: a third monster sheet (shape 2; a save writes 0 and `_attach_monsters` puts it back). Only on a level
  not yet visited. Shindia (type 11, made by the script at (21, 25)): hit points x3 (`MONSTER_HP_TIMES`).
- Tests: `test_spell_changes`, `test_eob3_spell_changes`; `test_eob2_spells`' scroll expectation updated.

### The party's remarks in EOB1 (2026-12-21; speech.py, games/eob1/speech_data.py, tests/test_speech)

EOB1's characters speak now and then, in EOB2's chat box (`Game.character_said`; the log has the line too). The lines are
the user's, one `speech.Line` each: where (squares, maybe a facing; an item still lying there; a new game's start), who
(anyone, or an ability of at least N), what stops it (a level or global script flag). Said once a game (`Game.said`, in a
save's extras); with nobody able to, it waits. Long lines stay longer (65 ms a letter, at least the box's 5 s).
Level 1: the start; the halfling bones (14, 14), from the square or beside it, wisdom 15+; the first of the four hidden
buttons (wall 60: the script's own "one kind", level flag 5), dexterity 15+; the special quest's niche, from (12, 25)
looking at it, until global flag 1. To add a level's: more lines in speech_data. A decorated face in the level data is the
wall block's, seen from the square in front (render it to be sure).

### The party's remarks, levels 2-12 (2026-12-22; games/eob1/speech_data, tests/test_speech_levels)

The user's lines for the rest of EOB1. `speech.Line` gained: who - an ability at most N, a class (below a level in it), a
race; when - an item carried or lying somewhere, the wall right ahead, a square free of monsters, a journal fact, flags
needed, and something that just happened (`speech.happened`: a script turned the party or showed a message; a global flag
newly set) - news for 6 s of play, so a loaded game's old flags aren't. The speaker is anyone who fits, at random.
- The runes of passage are wall 67, on level 5 only (level 4's walk-through wall at (5, 4) is blank).
- "The eggs we keep finding" needs an egg carried, and the nest's guards gone.
- Shindia's room: only if she was heard out (`potion_told`); let go unheard, she never named it.
- `tools/eob1_scripts.py <level>` prints a level's scripts as text.

### Templates for painting EOB1's walls (2026-12-22; tools/wall_templates.py, tests/test_wall_templates)

`make` writes `Assets/wall_templates/<LOOK>`: for every picture `wall_variants.py` starts from (each set's d1_front, doors'
and buttons' size 0, each decoration's biggest front view) a layered .psd, a flat .png guide and the exact mask, from the
game's own files; `cut` turns a painting on one into the piece the game loads. README.txt there says how to use them.
- Sprites are drawn on even columns (EVEN_COLUMNS): one with an odd x stands 1 pixel further left than its number.
- Flags 0 and 1 in one chain: a left half, drawn again mirrored. door4 is the drow's strip door (walls 13-22).
- Assets/eob_walls' BRICK set04 and set05 .webp (the user's) are each other's: 04 opens at the bottom, 05 at the top.

### Redrawn walls from their fronts alone (2026-12-23; wallview.py, tests/test_wallview)

The enhanced view makes every side and distant view of a wall, wall decoration and door while playing, from the one
front-on picture (setNN_d1_front, a decoration's sprite 1, a door's size 0), in place of `wall_variants.py`'s files. Each
was fitted to the original's own little picture before, with its colours: seams, green sides, switches that moved.
- scene.py notes a piece's op with fx `("wall", view)`: where on which wall it is. `Compositor._wall_view` makes it
  (2-6 ms each at 6x, kept) if the front is in the pack; if not, the op is drawn as before. Scale 1 without a pack is
  still the original pixel for pixel.
- The original's perspective is exact: a wall h tall is 4/3 h wide, horizon y 40, h = 96, 60, 36, 24 at depths 1-4;
  240 behind the party (so just the far half of the wall beside you shows, as in the original).
- A right-hand wall isn't the left one mirrored any more: it's the wall you'd see turning to it (writing reads right).
- Light by the wall's height, the same rule for all pieces (`SIDE_LIGHT`, `FRONT_LIGHT`), no colour change.
- Decorations: a chain's halves both show from the side (the drain); one with no side sprite at all (a ladder) doesn't.
- `RECESSES`: BRICK's sets 4 and 5 (the ladders' shafts) step in from the side. `SIDE_SET`: stairs' sides are plain wall.
  EOB2's sets have no such entries yet: look at them when its walls are redrawn.
- Door frames further off are cut in three (`slices`): the original's opening isn't in proportion, and doors and
  monsters are clipped to it.
- Floor and ceiling holes (flag 4): distances 2 and 3 from size 1 (the pit's 114, the ceiling hole's 118; each distance
  is its own shape, so not from the bigger size 0). The party's own square (size 0: 113, 117): its own picture, else
  size 1's far edge moved a square nearer (`("under", ...)`). `wall_templates.py` has a template for both.
- NAME_own keeps a hand-painted smaller picture. All others are ignored once the front is there.

### Distant monsters too wide in the enhanced view (2026-12-24; tests/test_hires)

scaleShapeStep pads a shrunk sprite to whole 8-pixel columns (a 56 wide monster: 40, then 32, where 2/3 is 37.3 and 24.9),
and the redrawn picture was stretched over the blank too. `Shape.real_w` (set by `monsters.scale_step`) is the width it
really has; it goes with the op as fx's third item and the compositor leaves the blank clear.

### Things in flight turned by a script (2026-12-24; script.op_turn, tests/test_turned_flights)

Command -24 with -11 (oeob_changeDirection) turns whatever's flying in the script's square; only -15 (the party) was done.
EOB2 level 12 (Azure Tower 3): thrown things now come down on the pad the middle plates choose, not the last one; also
its four squares round (9, 23), and EOB1's levels 7, 9, 10 and 12, which use it too.

### The Medusa Shield's Reflect; scrolls given back on cancel (2026-12-26; reflect.py, tests/test_eob2_reflect)

Our change (EOB2). The Polished / Medusa Shield (item type 57), used from a hand: Reflect on everyone who can act,
12 s, 30 s cooldown shared by all the shields. A petrifying bite turns the monster to stone (no save), paralysis holds
it, poison is stopped, its spells fly back, a trap's spell is stopped. Anyone can hold it in the off hand, also beside
a two-handed weapon or a spellbook. Our fix: it now gives its AC there (the port left type 57 out).

The puzzle it's for is on LEVEL13 (Azure Tower 4): plates (9,16), (13,16), (11,14), (11,18), door (16,13). Any monster
holds a plate, so a stone medusa does. Petrification is the bite (it must hit and do damage; Stoneskin stops it).
Gambits leave stone monsters alone (a hit crumbles them).

Our change (all games): a scroll, magic dust or wand that asks "which character?" is used up when answered, not when
read; cancelling gives it back.

## EOB2's places by name in saves and the journal (2026-12-27, user's request)

- `games.place_name(level, sub)` / `short_place_name` (GameDef.places; EOB2's in
  games/eob2 PLACES, the cluebook's names). Level 3 sub 1 is Catacomb Level 4;
  6 is Temple Level 2; 14 the Frost Giant Prison. EOB1 keeps "Level N".
- A default save name is the place alone (19 letters: no room for the time;
  the two long towers say "Lvl"). Older default names are renamed only as listed
  (saveload.shown_name); names the player typed are untouched.
- Test: tests/test_eob2_levelnames.py. (Run test_games, test_save_dirs and
  test_menus from a fresh tests/_out: left-overs there fail them.)

## EOB2's added journal steps and map marks (2026-12-30, user's playthrough)

- games/eob2/journal_data.py: the new MAIN_QUESTS objectives; observe(game,
  journal) notes their facts (carried items, flags, puzzle walls); key_item()
  and places() feed Game.map_marks' blue. Marks show only once a square beside
  the thing has been visited (the user's choice). Game.note_used (script op -19
  on the hand) records where a ring was used.
- "Crystal Rings" = the crimson rings; "Crystal Shield" = the seal at (22,13)
  on level 6. The Talon is matched by name (a +4 long sword is also type 1
  value 4). Test: tests/test_eob2_marks.py.

## EOB3 play test 1 (2026-12-30, the user's playthrough)

- Summon the Heroes of Darkmoon: more than four in the EOB2 save opens EOB2's
  choose-four screen (transfer.choose_four), everyone picked to begin with;
  deselect to four. host.summon_from, eob3_party.summon_party / keep_only (the
  others lose their "present" flag; the gambits follow the chosen). Four or
  fewer: no screen. Test: tests/test_eob3_summon_pick.py.
- The controller's buttons on the chosen row's hands (host._draw_hand_buttons),
  as EOB1/2's; Preferences' "buttons" choice from EOB1/2 applies. Checked in
  tests/test_eob3_pad_play.py.
- Redrawn item icons replace the originals: Screen keeps what each icon pixel
  covered (under_pixels / under_owner), Composer.base() takes the old icon out
  of the frame shown. Icons only - the common arrows / CAMP overlay still needs
  the picture under it. Test: tests/test_eob3_icon_overlay.py.
- Known: tests/test_aesop_host.py hangs when EOB3_DATA has a SAVEGAME folder
  (it did before these changes too).

## EOB3 play test 2 (2026-12-30, the user's playthrough)

- Summon / Gather: every item keeps its EOB2 place (aesop/transfer.PLACE_OF). Thirdeye's sorting moved
  a held spell book or holy symbol to the belt, put a spare dagger in the hand, and dropped the last
  things when pack and belt were full. EOB2's own things (keys, gems, spheres, magic dust, the Medusa
  Shield, Khelben's coin) have no EOB3 item and stay behind.
- The off hand is inventory slot 20 (17 is a ring's): party3.HAND_SLOTS / acts3.HAND_SLOT said 17, so
  gambits never used an off-hand weapon, book or symbol.
- EOB3's scripts don't read memorised spells: the first spells (Cure Light Wounds / Magic Missile) are
  now given in the game (host._give_starting_spells).
- EOB2's joined characters (portrait -1..-6) had no face: now EOB3's portraits 44-49, drawn as them
  (eob3_faces.use_eob2_npcs; hi-res: hires/eob2/portraits/npcs). A party summoned before this keeps
  its blank faces: summon again.
- The pad as EOB1/2's: a "target" screen while EOB3 asks for a character (spells, "which mage?");
  R2 the row above; B leaves the inventory and the camp; an inventory tap uses books, symbols, potions,
  wands, food and takes / puts the rest; the spell panel: up / down the memorised spells, left / right
  the level, A shown by the line; memorise: A / Y add, X takes away; a save with no name typed gets
  "Level 3 30 Dec 18:12"; flicks know what lies on the floor (left / right the square ahead); rumble.
  The game's answers come through eob3_pad.Look (host.PadLook).
- The wide layout: the pad's inventory frame no longer drawn a second time on the party boxes.
- Tests: test_eob3_summon_play (new), test_eob3_pad, test_aesop_transfer, test_eob3_summon_pick.

### EOB1's additions EOB3 hasn't got yet (checked against the code, 2026-12-30)

1. (moved to the end: 17.)
2. (done, see below) Quick save / load, autosave.
3. (done, see below) Rest Until Healed, rest for spells only, the rest's music and quiet.
4. Combat log (steps 39-40).
5. Item descriptions on the inventory (step 43), damage per turn (step 35).
6. Status icons on the portraits (20 Dec).
7. (done, see below) Hands: the cooldown sweep and dimmed unusable hands (steps 18-19).
8. Automap "to do" marks (step 48; blue marks as EOB2's).
9. (done, see below) Stone camp and menu boxes (steps 20-26).
10. Preferences in the game: music volume, buttons, rumble, combat log (EOB3 uses what EOB1/2 set).
11. (done, see below) Replacement music files, level and boss music (steps 15, 17).
12. Extra lettered portraits, 38b... (step 47).
13. (done, see below) Thrown items returning to the hand.
14. The cone of cold's vortex (do_ice). (The dead skull is done.)
15. Art: no redrawn EOB3 walls, monsters, menus or own icons yet (91 icons are borrowed).
16. Picking locks with the picks still in the pack (step 37), experience for locks and forced doors
    (step 43), bows and slings adding their own damage (step 36), the party's spoken remarks (21 Dec):
    nothing of ours for these in aesop/; what EOB3's own scripts do instead isn't checked.
17. (done, see below) Journal: quests, side quests, the log tab (steps 8-10, 43).
Checked with the user's saves (Lv12 21 Dec, Start): every item EOB3 has a counterpart for arrives in its
EOB2 place; Giulia' opens her book and casts Magic Missile with the pad. Not tried with a real controller.

### EOB3's quick save and autosave (2026-12-30; aesop/saves3, savefiles, eye, host; tests/test_eob3_quicksave)

- F5 / F8 and the autosave on arriving at another level, as EOB1/2's. Ordinary EOB3 saves in SAVEGAME as
  slots 90 (quick) and 91 (auto), outside EOB3's twelve, with their gambits and automap; the launcher's
  Continue counts them (last_save.json: "Autosave (level 4)").
- Saving waits for the dungeon's own loop (gambits3.busy), up to a second for F5; an item held stays held.
- Loading: savefiles.slot_to_live puts the slot's files in place as the live TMP files, then LoadSave starts
  the program again in MODE_CINE (EOB3's own way back from a film) - from anywhere, the title included.
  eye.live_slot gives the slot's gambits and automap back after resume_items.
- EOB3's Restore Game list has QUICK and AUTO beside CANCEL when there are such saves: the mouse, or left /
  right then Enter / A.
- The Medusa Shield stays behind when a party is summoned (the user's choice).

### EOB3's thrown items, the inventory's side and its stone (2026-12-30; tests/test_eob3_thrown_stone)

- aesop/thrown3: an item an attack throws or shoots ("launch from inventory") is marked with its owner and
  slot; stepping onto its square gives it back - the hand, arrows to the quiver, else belt, else pack (EOB3
  refills the hand from the pack too); no room: it stays. Things thrown by clicking the view don't come back.
  Kept beside a save as THROWN_nn.json.
- The wide layout's inventory opens over its character's side (widescreen.State3.side; it was always right).
- The three pages (equipment, character, gambits) use common ui/layout/inventory and stats: hires.
  Composer._stone_inventory. EOB3 draws the equipment page as "Auxiliary display" 4 and the character page
  as a flat panel (colour 183) over it. Icons, the pad's frame and the face go onto the art's own places
  (STONE_SLOTS, measured from the art); the art's quiver is 12 pixels left of EOB3's, so clicks there are
  moved (Composer.to_theirs). Both layouts; Original graphics keep EOB3's own.

### EOB3's Rest Until Healed, and its dialogue as text (2026-12-30; tests/test_eob3_rest, test_export_dialogue_eob3)

- aesop/rest3: a line "Rest Until Healed" second in EOB3's camp menu (its "menu" object's arrays hold 16
  lines; the scripts are told the line's old number; the letters P, M, D, B, S, R, E keep their lines).
  It is EOB3's own rest with "Shall your healers aid the injured?" and "Do you wish to rest until all wounds
  are healed?" answered yes and the hours 8 times as quick. Rest answers both no: spells only; nobody with
  spells to learn: it says so. Poison and starving still ask; monsters, a key or a click still end it.
- While resting: no sound effects, and music/camp.ogg of the enhanced graphics (eob3's, else eob1's, else
  eob2's), else EOB3's character creation theme (host.rest_begin / rest_end).
- ObjectSystem.wrap: two of our parts around one message. slides3 and rest3 both watch "show"; with
  `around[...] =` the second put the first out.
- export_dialogue_eob3.py writes dialogue_eob3.txt: films (transcribed), conversations with their replies
  and branches, scrolls, remarks, plaques, by EYE.RES string number. The game reads EYE.RES, not this file.

### EOB3's story changed: the Bhaalspawn and the Nether Scroll (2026-12-31, the user's text; tests/test_eob3_story)

- The user's story: the stranger is a Bhaalspawn posing as a Harper, the artifact a Nether Scroll; Elminster
  speaks at the lich's death. dialogue_eob3.txt is the source; after an edit:
  `python import_dialogue_eob3.py --data-dir <EOB3> dialogue_eob3.txt` writes aesop/story3_text.py (only the
  lines that differ, each with a checksum of the original line: another EYE.RES keeps its own words).
  The unedited export gives empty tables: the original story.
- aesop/story3: runtime._string_resource and rt_load_string ask it for a string's words. The films' captions are
  part of their pictures (rows 122-199, colour 11 on 10): story3.caption redraws the strip in EYE.RES's "Ornate
  font" (185), which is the captions' own lettering, as cine decodes the pictures. A caption too long for its
  time (18 letters a second) makes the film stand still that much longer, once; the song plays on.
- The game wraps a reply over 320 pixels onto a second line; only the last of the replies has room for it.
- Left: the pictures (the user: later). The user's answers on the last old lines: #1223 says "Child of Murder",
  #1079 the Nether Scroll (and "scroll" for "tome"), #1214 stays; the lich is Acwellen everywhere.

### EOB3's off hand, spell panel and splats (2026-12-31, the user's play test; tests/test_eob3_hands_book)

- The off hand stuck after an attack: vm's RTS put a subroutine's result on the stack as one entry more, not
  over the top as a CALL's. Only the class PC uses a JSR's result inside an expression (4 places: a hand's
  recovery, L:timer[hand]): the 0 left over became the index, so the off hand's countdown went to the main
  hand and its own never ran. Saves hold such hands: party3.free_stuck_hands, once a second.
- The spell panel's level is the PC's B:sp_lvl (77 mage, 78 cleric; 1-9), not magic's static 68, which is the
  page of six: the pad's left / right always went to the second or ninth tab, and a gambit found only spells on
  the tab last looked at. acts3.cast now turns the panel to the spell's level and puts the tab back.
- Common stone (aesop.hires): the spell panel put together from ui/layout/window and button (there's no picture
  of a book, EOB1/2's isn't redrawn either); green and red splat, hand_slot for CAN'T REACH / NO AMMO, dead_face.
  The splats are see-through, so they take the original's place as the icons do. The words on them centred.
- Screen.hash_rect keeps the lines it hatches over (a resting book lost its spells' names in the common font).

### The rest of EOB3 in stone; EOB1/2's spell book in stone (2026-12-31; tests/test_eob3_stone_pages)

Only the enhanced looks: the original graphics are as they were.
- hud.draw_spellbook: the book's boxes through hud.stone, the chosen level, spell and ABORT SPELL red.
  The wide layout cut EOB2's book off by 3 pixels at the left and 1 below (it's not in EOB1's place):
  widescreen.State.book_src, renderer.WideRenderer._book_src.
- aesop.hires Composer._stone_pages: which page is up comes from host._stone_ui (the camp's and menus' statics:
  B0 the outtake open, B1 its box; menu byte 0 the choice, 5 their number, words from 6 their rows). The camp's
  pages: a panel, a button for each line, the words in the common font. Conversations, journeys, scrolls: the
  words flow again in the box, as large as fits, a button for each reply. Composer.to_theirs turns a click on a
  button into the row the game listens to.
- widescreen.State3.talk: "view" (a face in the view), "wide" (a picture across the top) or "none" (only words);
  the party stays beside it. The message box is empty meanwhile (the words' box lies over it).
- EOB3's hatching: Composer._unhatched gives the picture back and darkens it: a resting hand swept as EOB1/2's
  (host._resting), names that can't be chosen dimmed, an unconscious face darkened.
- Not done: the game's first menu and making characters (their pictures are EOB3's own; gap 15).

### EOB3's cooldowns: the spell panel, the book in the hand, a smooth sweep (2026-12-31; tests/test_eob3_stone_pages)

- The PC's L:timer has eleven places: 0, 1 the hands, 3, 4 the magic's rest (mage, cleric; B:m_stat, 65, says it's on).
  They count down once in about 6 of our frames, the last step at 0: a hand's rest is only five steps. host._to_go
  counts the time since the last step too (48 steps to a rest, as renderer.COOLDOWN_STEPS).
- host._resting: "hands", "books" (the hand with the spell book or holy symbol after a cast, which EOB3 doesn't
  mark at all) and "panel" (the open spell panel's). Composer._shades lie under the lines, _over over them (the panel).

### EOB3's journal (2026-12-31; aesop/journal3, games/eob3/journal_data; tests/test_eob3_journal)

- "Journal" in the camp's menu, after Scribe Scroll (rest3.OURS: the two lines of ours; thirteen in all). The page
  lies over the camp's: stone in the enhanced looks (Composer._journal), EOB3's own fonts else (Journal3.draw).
  Tabs Quests, Side Quests, Log. While it's open it takes every key, click and button.
- journal.Journal as EOB1/2's, with `content` (EOB3 runs whatever game is selected) and SideQuest.found (facts that
  write one down without its place being visited).
- The facts: every level's object (slots 1-14, class mauslvl1 .. templvl4: journal3.LEVEL_CLASSES) is always in
  memory and in ITEMS_nn, with named bytes for what happened there (journal_data.LEVEL_BYTES). Mind: not all start
  at 0 (mauslvl1's flar_clue is 255). Items used up are gone (statue arm 360, fountain piece 366); features' flags
  (bytes 10-11: 32768 taken away, the rest its state) tell the altars, beacons and bone levers. Levels only
  come in the story's order (journal_data.reached). So an old save reads right; for the levels left behind
  LVLnn.TMP is read once. The boss's death and two printed lines are watched for (Journal3._watch).
- Kept as JOURNAL_nn.json beside each slot, the quick save and autosave too.
- Our fix: Screen.print_text filled the line it scrolled in with one pixel's colour, which a letter could cover
  (the strip went white in the original graphics). Now the window's commonest colour.
- Not done: no "to do" marks on the map (gap 8). Not checked by playing: only Fflar's and the sage's scenes were
  run for real; the other facts are from reading the scripts.
- dialogue_eob3.txt isn't in the repository (.gitignore, as dialogue.txt): it holds the original's whole script.

### EOB3's music files (2026-12-31; aesop/tracks3; tests/test_eob3_tracks)

- The user's tracks, hires/eob3/music: one a level, the lich's fight, the Bhaalspawn's, a rest in camp, character
  creation. Found by the place's name (tracks3.NAMES, CUES); the number in front is only their order, NOT the
  level: "01. Burial Glen" is level 3, "02. Warriors Tomb 1" level 1. music.py's names work too (level01 ...).
- With the enhanced graphics only, as EOB1/2's. The volume and the camp's "Turn Sounds Off" apply.
- EOB3's own cues (load_music / play_sequence ... unload_music: its scenes) pause the level's track.
- A fight is on once the level's byte says it's begun (lich_encountered, god_encountered) and while its creature
  is on the level. Rest: rest_begin / rest_end; without a file, EOB1/2's camp track, else the CHGEA theme.
- Not covered by a track: the title menu, the films (they have their own songs).

### EOB3 play fixes: held items, throws, the hit flash, graves (2026-12-31, the user's play test; tests/test_eob3_play_fixes)

- With the controller, an item held in the inventory is drawn on the framed slot and goes with it (Host._pointer_at;
  in the dungeon at the view's foot, as EOB1/2's). The right stick picks up and drops at the view with the inventory
  open (eob3_pad._inventory). The mouse already did both.
- Gambits: any weapon with flag 4 (dagger, hammer, dart ...: party3.weapon_flags) is THROWN by "use" [weapons],
  from any row, at any distance. gambits3 took daggers and hammers for melee; now they need a foe in the thrower's
  lane, as a bow does. What's ahead also ends at a shut door, a tree or a statue (automap3.blocked).
- The hit flash: EOB3 draws a hurt monster in other colours, then plain at once: too quick to see here, and
  draw_bitmap's 8th and 9th arguments (fade table, level: 12 a hit, 13 none) weren't used. aesop.flash3 keeps the
  first picture for 3 frames. White, as EOB1/2's: OURS, for the original's table 12 is made by its own program and
  isn't in EYE.RES. Still ignored: the same levels for poisoned / paralysed portraits, items and niches.
- slides3 puts its own draw_bitmap over the screen's: a new argument has to go in both.
- The map asks each thing EOB3's own question ("report" 3000, impedance): graves and rubble are open, a cut tree or
  an opened wall too. An item just picked up (W:place 0xFFFE) no longer leaves its square light blue.

### EOB3's camp in pages, the load list, the title (2026-12-31, the user's play test; aesop/camp3; tests/test_eob3_camp_pages)

- The camp's menu as EOB1/2's: Camp / Preferences / Game Options, in the small font (6x8) with a heading. aesop.camp3
  has the menu now, rest3 only the rest. EOB3's one "menu" object is used: our lines in its statics while it shows,
  theirs put back (with their line number) whenever the scripts act on it. Its letters still work from any page.
  Esc: a page back, else Break Camp (EOB3's own went to its last line).
- Preferences: numbers (EOB3's bar_graphs), tunes, music volume (Enter louder, round to 0; left / right; right-click
  softer), sounds, rumble, buttons, movement, god mode. In settings.json, but god mode (this run) and the numbers
  (EOB3's save). "tunes" / "effects" are new keys, EOB3 only. A save with EOB3's own "Turn Sounds Off" reads both OFF;
  turning one on lifts it. No combat log line: EOB3 has none yet.
- EOB3 starts a hand's rest again each time it ends while the camp is up (PC "heartbeat"), so the sweep went round
  for ever. Hand and magic timers now stand still behind the menu (not in a rest).
- _pad_screen said "inventory" for a camp opened over the inventory: gambits acted behind the menu, and the
  controller had the wrong screen. It's "menu" whenever the camp is active.
- The load list: QUICK, CANCEL, AUTO as three buttons (Saves3.buttons -> Composer._camp_page).
- The map: an item keeps its last x, y when somebody takes it (thrown weapons coming back): automap3.taken.
- The title's picture has the menu's lines PAINTED IN, and EOB3 prints the same letters over them. With the common
  fonts the painted ones are taken out first (Composer._without_lines: EOB3's own glyphs, filled from round them).
- The journal always opens on Quests (it kept the last tab); a new game tells of its first quest.

### EOB3's title redrawn (2027-01-01, the user's picture: hires/eob3/ui/menu_shapes.png; tests/test_eob3_camp_pages)

- No menu lines painted in it, so Composer._without_lines is left for when there's no such picture. Its panel is taller:
  the five lines are shown at y 108, 9 apart (EOB3's: 103, 8 apart, fixed in its program); Composer.to_theirs puts the
  mouse back on EOB3's line, Host._pointer_at draws the pointer where the mouse is.
- The file is 1920x1088: 1080 and 8 rows of filling (a strip along the foot). Such a picture's last 8 rows aren't used.
- EOB3's own places for the mouse on the title are 4 dots below its words (windows at 107 + 8n, words at 103 + 8n), so the
  line above the pointer lit up. With the redrawn title each line answers where it shows; else it's as EOB3 has it.

### Gambits' spells out of sight, the chat box steady (2027-01-01, the user's play test and saves; tests/test_eob3_gambit_casts)

- A gambit's act (hand, potion, spell) isn't shown half done: Host.present waits while acts3.unseen is on (one frame at
  most, so a script that waits is still seen). The spell panel used to open and shut in view.
- acts3.cast looks at the caster's rest (M_STAT) first. It didn't: a resting mage's gambit tried every spell of its list,
  a panel each, four times a second. Turn Undead while resting said "cast" with nothing done.
- "On which character?" is camp "select character" [4], which returns the box: acts3.install answers it with the gambit's
  target (the caster, if it has none). The click on the portrait is gone.
- gambits3.running read a spell's recipient one byte off (it's W at 7), so "is it on them already?" was never true but for
  party spells. Right now, and any spell still on its target isn't cast again (EOB3 wastes it: "already under the influence").
- The chat box blinked: EOB3 shows frames in the middle of its scripts, where it was left out. It stays as at the last
  frame of the dungeon's own loop. Its words are one size (chat3.TEXT_ROWS); short lines grew to fill the box.

### EOB3: the combat log, item descriptions, damage per turn (2027-01-01; aesop/log3, aesop/iteminfo3; tests/test_eob3_log_items)

- log3 listens to what EOB3's scripts send each other (ObjectSystem.wrap) and rolls nothing itself; the words are
  combat.py's. Blows, misses, missiles by the item's name, monsters' blows, spells' damage (halved / resisted), kills
  with each character's share. Monsters have no names in EYE.RES: their classes' names, NAMES for the story's own.
  Preferences: "Combat log is ON" - the same setting as EOB1/2's (combat_log).
- iteminfo3: everything from an item's "report" (1 flags, 2005 classes, 2100-2105 dice, 2200 / 2201 armour) and the
  strength tables. W:itmflags 2048: magic not known yet - not told, as EOB3 leaves it off the name. A bow adds nothing
  to its arrow in EOB3. Shown over the message strip (original layout) or after the messages (wide), yellow.
- DMG PER TURN: after PC "show character screen", at y 131, a line EOB3 leaves empty. Thrown weapons go without strength.
- reach3, spells3 and thrown3 set ob.around[...] outright: on a restored game that threw out hooks put on before them.
  They chain now (ob.wrap).

### EOB3: the status icons on the portraits (2027-01-01; aesop/status3; tests/test_eob3_status)

- As EOB1/2's statusicons.py: its pictures, size, row (four at most) and order; enhanced graphics only. Composer._badges, drawn
  last; only where the portrait isn't covered (_face_seen). Looked at five times a second (Host._status_tick).
- Buffs from EOB3's running "spell" objects by (cleric's, number); potions are spells too, numbered 72-74 (speed,
  giant strength, invisibility). Cursed: an item in hand or worn with W:itmflags 1024. energy_drain: levels or strength
  lost (new: EOB1/2 have no such state). Not shown, as in Spells.xlsx: invisibility, blur, the resistances and protections
  from fire, cold, lightning, paralysis. EOB3's "gassed" (PCstat 16) has no icon.

### EOB3: EOB1/2's rule changes (2027-01-01; aesop/rules3; tests/test_eob3_rules)

- **Locks**: EOB3 never had them picked (its "You fail to pick the lock.", string 867, is used by nothing). A "user click" on
  a "locks" object with thieves' tools in hand, or nothing in hand + tools in any pack + a thief ("qualified class",
  "is given class"): 1 in 3, no breaking. Picked = what a fitting key does (set state 1, event 37, its sound) without
  "key used". Our click must "clear feature list" and "update" the lock as theirs does, or it can't be clicked again.
- `METAL`: the key kinds ("report" 2006) that can be picked: gold 4, iron 5, silver 7, brass 8, copper 9 - 11 of 28
  locks. Not holy 0, crystal 1, fire 2, frost 3, nor "keyhole"s sharing a square (the mage guild's four).
- **Experience**: a lock picked 200 (rules3.XP_PICK_LOCK; EOB1/2's is 60), a thing freed XP_FORCE_DOOR (30), x the level's number, by the kernel's "experience". No doors to force in
  EOB3: a stuck button or lever freed counts. Once each: `Host.freed3`, in RETURNING_xx.json as "freed".
- **Bows, slings**: arrows are 1d6 and rocks 1d4 in EOB3 already (the launcher's dice in EOB1/2); the launcher's bonus
  is added to "weapon damage" (EOB2's Bow +1, Sling +1 come over), and to iteminfo3's pages.
- **do_ice** ported: `Host.vortex` (magic.Vortex), for cone of cold (40), death spell (50), acid storm (60). The script
  waits for it (pump). "vortex effect" clears the view first: drawn again under it.
- Ice storm, the cone's freezing and the acid arrow's burn were done already (spells3, 2026-12-21).

### EOB3: "something left to do" on the map (2027-01-01; aesop/todo3, games/eob3/map_todo; tests/test_eob3_todo)

- EOB1/2's colours (blue; purple with an item on the floor): `Host.map_todo`, looked at with the map's things twice a second
  (5 ms). Once the party has been beside it; a thing in a wall marks the square it's seen from (statics 5: 1 N, 2 E,
  4 S, 8 W); nothing behind a secret wall, in a drawer or carried.
- Locks at state 0 and the door whose W:lock_num they are; `STUCK`: the four buttons and levers stuck from the start
  (flag 32768 at first - scripts stop others for good once they've worked).
- `map_todo.PUZZLES`, from reading each level's "feature clicked", "lever thrown", "item placed in niche" ...: solved by a
  feature's flags, the level's own bytes, the journal's facts, or the party having stood past it. Nothing of it is saved.
  Levels 3 and 4 have none (trees to cut: not marked).
- Key items: every key (not once all the level's locks of its kind are open), `KEY_CLASSES`, `KEY_ITEMS`; not those a solved
  puzzle was for, nor one lying where it belongs.
- Level 13's (16, 16) is the Heroes' Feast: a scene covers the map.
- A lock picked: 200 x the level in EOB3 (the user's wish; was 60).

### EOB3: character creation and the party selector in the redrawn pictures (2027-01-01; aesop/faces3; tests/test_eob3_chargen)

- `Host._eob2_screens` (around chargen.run, transfer.choose_save, choose_four): renderer.GRAPHICS is the View chosen, the
  pictures from hires/eob3, eob2, common (Sega CD faces first), hud.PORTRAIT_VARIANTS on offer; all put back after.
- The extra portraits (38b) go into the game: `Host.new_faces` (from creation, or eob3_party.chosen_faces) -> `face_alts`
  {object: [portrait, letter]} once the party's in, beside each save (RETURNING_xx.json "faces"). EOB3 draws a face by asking
  its tables "portrait resource": faces3 puts the letter in Screen.face_alts then; a stamp's shape is the letter.
- hires.ALSO: character creation's backdrop may be in screens/ as well as ui/sheets/ (the user put it in eob3/screens).
- Character creation's blue buttons (CHARGENB_CPS) have no redrawn picture, in any of the three games.

### Hit effects, all three games (2027-01-01; hitfx, aesop/hits3; tests/test_hitfx, test_eob3_hitfx)

- The user's idea: a slash as a character strikes (small, medium, large), the green splat with the damage on the monster.
  Off at first: "Hit effects" in the camp's Preferences (setting hit_effects, hitfx.ENABLED).
- hitfx.size_of: two hands or 10 and up on the dice - large; 4 or less - small; else medium. The off hand's the other way.
- The splat and its number are half the size they first had (the user's wish); the slashes as they were.
- Slashes are drawn by the module (slash_picture), or from ui/effects/slash_small / _medium / _large (one picture, or
  _1, _2 ... in turn) in any hi-res folder. Original graphics: pixels at the view's own size, each game's own splat.
- Melee: slash + number; arrows and thrown weapons: the number. Not spells. A monster not in the view (beside, behind): nothing.
- Where a monster is: SceneBuilder.drawn (id -> box) in EOB1/2; in EOB3 the picture after its "report" 1001 in "draw" [NPC].
- EOB1/2 draw it after the frame (ClassicRenderer.draw_hits, from the main loop), the view's frame back on top.
- (our fix) EOB2's red and green splats (THROWN.CPS at y 72, 96; EOB1's 144, 168) were blank in the original graphics.
- Ten Preferences lines (Amiga sounds there): 11 apart, not 12, to end above Exit.

### EOB3: Organise Party (2027-01-01; aesop/organise3; tests/test_eob3_organise)

- The user's idea: recruit everybody (ten at most: the four and six who join), six go on, the others wait. Camp: "Organise
  Party" after Scribe Scroll (ten lines now). The screen is transfer.TransferView's, for ten: six at most, four at least, one alive.
- Who waits: `Host.bench`, PC object ids, beside each save (THROWN_nn.json "bench"). EOB3 itself knows them as not in the
  party (PC_num 255, not in the kernel's `player`) - so all they own, spells, gambits (by object) stay with the object.
- `PC "join party"` with six in it: to the bench, and the screen at once - no Cancel, exactly six. Fewer than six: EOB3's own.
- `kernel "experience"`: shared among the six as ever; then each living one who waits gets half a member's part, on top.
- They don't heal, eat or learn spells while they wait (no heartbeat). Drop Character is EOB3's: gone for good.
- EOB3 offers each ally once: one declined in the talk is still lost.
- Without EOB2's folder the screen can't be drawn: the line says so, and a seventh joins EOB3's way (somebody dismissed).

### Launcher: the games' folders (2027-01-01; launcher.py; tests/test_launcher_run)

- (our fix) Browse for EOB3's folder stopped the program (it asked for the Amiga sound's tables; EOB3 has none).
- (our fix) A folder is looked for near the program for each game as it's chosen, not only the one the launcher opens with.
- (our fix) A folder chosen is remembered at once, not only with Play. Source and EOB.exe have their own saves/settings.json.

### EOB3: the right stick at the walls (2027-01-02, the user's play test; eob3_pad.Mapper._aim; tests/test_eob3_flicks)

- A flick clicked one fixed place (the wall's middle, 88, 75). EOB3 listens to each thing's own rectangle ("register feature
  rectangle": the kernel's lists at 156, objects, and 132, windows), and nearly all plaques, buttons, levers, keyholes and low
  buttons lie beside that. Now as EOB1/2's gamepad.wall_target: the thing nearest the flick's way (PadLook.features).
- A lever or button under a plaque: up is the lever, up-left / up-right the plaque. Down: a lock in the floor underfoot.
- Every thing on all 14 levels' walls, from every side it's seen from (3905 views), is under some flick.

### The sound effects as files (2027-01-02, the user's request; export_sounds.py)

- `python export_sounds.py --eob1 .. --eob2 .. --eob3 .. --out <folder>`: WAVs, sounds.html (each with a player, its use, and for
  EOB3's the Amiga's nearest), sounds.csv. The user's copy: Assets/sounds. Not in the repository: the games' own sounds.
- EOB3 has clips only (8 bits, 8 kHz, EYE.RES 389-505, named): 45 always loaded (index 0-44), 6-11 more a level (50 on); 106 of 117 are
  loaded. They are some 12 dB louder than the Amiga's. A monster's are its "report" 1013 / 1015 (moving) and 1014 (attacking); a spell's are in "cast mage / cleric spell".
- "Nearest" is by purpose, nobody has listened. To replace a clip in the game: aesop.sound.SoundBank (nothing does yet).
