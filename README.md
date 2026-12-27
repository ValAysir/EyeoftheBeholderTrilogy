# Eye of the Beholder Trilogy

A Python/Pygame port of all three *Eye of the Beholder* games in one program, for Windows, Linux and the Steam Deck.
It plays from the original games' files, with the original look and rules, or with redrawn high-resolution graphics,
a widescreen layout, full controller support and a set of modern additions.

![The enhanced view in the wide layout](docs/screenshots/enhanced.webp)

**Watch it in action** (YouTube):

[![Watch the video on YouTube](https://img.youtube.com/vi/TEFjWsj76MU/hqdefault.jpg)](https://youtu.be/TEFjWsj76MU)

**You need your own copy of the games.** No original game files are included here. The Steam or GOG version is all you
need; see [Getting the game files](#getting-the-game-files).

- [What it does](#what-it-does)
- [Getting the game files](#getting-the-game-files)
- [Running it](#running-it)
- [Building it](#building-it)
- [Controls](#controls)
- [Adding your own hi-res art, music and movies](#adding-your-own-hi-res-art-music-and-movies)
- [For developers](#for-developers)
- [Credits and licence](#credits-and-licence)

## What it does

| Game | How it runs |
|---|---|
| Eye of the Beholder | Rebuilt engine, checked against ScummVM |
| Eye of the Beholder II: The Legend of Darkmoon | The same engine, with EOB2's own rules |
| Eye of the Beholder III: Assault on Myth Drannor | An interpreter that runs the game's own AESOP scripts |

All three start from one launcher, and a party can be transferred from each game to the next.

### Graphics and display

- **Enhanced view:** the play screen redrawn at 1920x1200 with hi-res art. Anything not redrawn yet shows the original,
  enlarged. The original look is always one setting away.
- **Wide layouts** in 16:10 and 16:9, with the message box and automap beside the view.
- **Smooth movement** between squares, as an option.
- **Walls in true perspective:** side and distant views of walls, switches and doors are made from one front picture
  while playing.
- **Choice of portraits:** original, Sega CD or enhanced, shared by all three games.
- **Status icons** on the portraits for poison, paralysis, haste and so on.

### Playing

- **Full controller support,** from the launcher to the camp menus. Designed with the Steam Deck in mind.
- **Automap** for all three games, and a **journal** of quests in EOB1 and EOB2.
- **Gambits:** "when this, do that" rules for each character, such as healing whoever is below half health.
- **Quick save and autosave,** plus loading saves made by the original games.
- **Combat log,** damage per turn on the stats page, and item descriptions.
- **Resting** goes on until everyone is healed, or just until the spells are back.
- **Party remarks:** characters speak up in EOB1 when something catches their eye.

### Sound and film

- **AdLib or Amiga** sound and music (the Amiga choice is for EOB1 and EOB2).
- **Sega CD** music, faces and cutscenes for EOB1, played straight from your disc's files.
- **Replacement music and movies,** if you add them to the `hires` folder.

### Changes to the rules

These are deliberate, and marked in the source as "(our addition)", "(our change)" or "(our fix)":

- Healing spells heal one point more for each level of the caster.
- Ice storm stays on its square for five turns and hurts whatever is in it, or walks into it.
- Cone of cold has a 25% chance to freeze each enemy it hits for five turns.
- Melf's acid arrow keeps burning for three more turns.
- In EOB1, four drow guard the corridor to Shindia, and she has three times the health.
- Spears and halberds reach from the back row.

## Getting the game files

Both stores sell the trilogy as **Forgotten Realms: The Archives - Collection One**:
[Steam](https://store.steampowered.com/app/1882240) or
[GOG](https://www.gog.com/en/game/forgotten_realms_the_archives_collection_one).

Install it, then find each game's data folder. The exact path depends on the store and language, so look for the folder
that holds these files:

| Game | Folder name | It's the one containing |
|---|---|---|
| EOB1 | `EYE` | `EOBDATA1.PAK` to `EOBDATA6.PAK`, `EYE.PAK` |
| EOB2 | `DARKMOON` | `LEVEL1.INF`, `DARKMOON.CPS` |
| EOB3 | often `EOB3` | `EYE.RES`, `INTRO.GFF` |

For example, EOB1 on Steam is usually somewhere under
`steamapps\common\Forgotten Realms The Archives - Collection One\games\Eye of the Beholder ENG\`.

Copy the three folders next to the program, or leave them where they are. The launcher searches near itself, asks if it
can't find one, and remembers the answer. You only need the games you want to play.

```
EOB.exe  (or the source folder)
EYE\            <- from EOB1
DARKMOON\       <- from EOB2
EOB3\           <- from EOB3
hires\          <- redrawn art and music (included here)
```

### Optional: Amiga sound and music (EOB1 and EOB2)

This needs the Amiga versions' disk images (`.adf`): three disks for EOB1, four for EOB2.

<!-- Add your link to the Amiga disk images here -->

Extract each game's disks, in order, into a folder called `amiga` inside that game's folder:

```
python tools/adf_extract.py EYE/amiga "EOB1 disk 1.adf" "EOB1 disk 2.adf" "EOB1 disk 3.adf"
python tools/adf_extract.py DARKMOON/amiga "EOB2 disk 1.adf" "EOB2 disk 2.adf" "EOB2 disk 3.adf" "EOB2 disk 4.adf"
```

"Amiga" then appears under Sound in the launcher.

### Optional: Sega CD music, portraits and cutscenes (EOB1)

This needs the **US** Sega CD version as a `.cue` file with its `.bin` tracks.

<!-- Add your link to the Sega CD version here -->

Put the whole disc folder in a folder called `segacd` inside EOB1's:

```
EYE\segacd\Eye of the Beholder (USA)\Eye of the Beholder (USA).cue
EYE\segacd\Eye of the Beholder (USA)\...(Track 01).bin and the rest
```

The launcher then offers Sega CD under Music, Portraits and Movies. The European and Japanese discs aren't supported.

## Running it

From the source, with Python 3.10 or later:

```
pip install -r requirements.txt
python eob.py
```

Saves, settings and a log (`eob.log`) go in a `saves` folder beside the program.

To see the redrawn art, open **Display** in the launcher and set **View** to **Enhanced**.

## Building it

[README_BUILD.txt](README_BUILD.txt) has the full instructions and troubleshooting.

**Windows:** install Python 3.10 or later from [python.org](https://www.python.org/downloads/) (tick "Add python.exe to
PATH"), then double-click `build_windows.bat`. It makes `dist\EOB.exe`, a single file. Copy the `hires` folder next to it
for the redrawn art.

**Linux and Steam Deck:** run `bash build_linux.sh`, or double-click `build_linux.bat` on Windows, which uses Docker
(recommended) or WSL. It makes `dist/EOB-linux.tar.gz`, with the `hires` folder and a guide to adding the game to Steam
on the Deck. Set `NO_HIRES=1` to leave the art out.

## Controls

| Key | Does | Controller (Xbox names) |
|---|---|---|
| W/S or Up/Down | Forward, back | Left stick |
| Q/E or Left/Right | Turn | Left stick |
| A/D | Sidestep | LB, RB |
| Space or mouse | Use the wall ahead, pick up, throw | Right stick flicks |
| Right-click a hand | Attack, cast or use | X/A and Y/B: the two characters' hands |
| | Next row of characters | LT |
| I, Tab | Inventory, next character | Start |
| Esc or C | Camp menu, or close what's open | Back/View |
| F5, F8 | Quick save, quick load | |
| F11 | Full screen | |

The mouse does everything it did in the originals.

## Adding your own hi-res art, music and movies

Redrawn files go in the `hires` folder. Each one replaces the original with the **same name**, and anything missing shows
the original instead, so you can work a picture at a time.

```
hires/
  common/     shared by all three games: interface, fonts, portraits
  eob1/       monsters, items, walls, screens, music, video
  eob2/       the same for EOB2
  eob3/       the same for EOB3
```

### 1. Export the originals

This writes every picture from your own copy as a PNG, under the name the game looks for:

```
python export_assets.py --data-dir EYE --out export_eob1
python export_assets.py --game eob2 --data-dir DARKMOON --out export_eob2 --eob1-data EYE
python export_assets.py --game eob3 --data-dir EOB3 --out export_eob3
```

`hires_names.csv` in the export lists each picture's name, its size, and the size to redraw it at.

EOB2's and EOB3's exports are already split into `common` and the game's own folder. EOB1's isn't: its `ui` and
`portraits` pictures go in `hires/common`, and the rest in `hires/eob1`.

### 2. Redraw

- Save as **PNG, WEBP or JPG**, using PNG or WEBP where the picture has see-through parts.
- Work at **6 times** the original size for a pixel-perfect fit. Other sizes are stretched to fit.
- Keep the original's proportions, so it lands in the same place.

### 3. Put it in `hires` under the same name

| What | Example |
|---|---|
| A monster's frame | `hires/eob1/monsters/KOBOLD/frame1.png` |
| An item's icon | `hires/eob1/items/icons/icon001.png` |
| A wall | `hires/eob1/walls/BRICK/set01_d1_front.png` |
| A switch, lever or niche | `hires/eob1/walls/BRICK/decorations/BRICK2/sprite124.png` |
| A portrait | `hires/common/portraits/characters/portrait12.webp` |
| A font | `hires/common/ui/fonts/FONT6.ttf` |

**Walls (EOB1 and EOB2)** only need the front, closest pictures: `setNN_d1_front`, a decoration's biggest front sprite, and
a door's `size0`. The game makes the side and distant views itself. Pits and ceiling holes come from the one a square
ahead (`sprite114` and `sprite118` in BRICK2). To use your own smaller picture instead, add `_own` to its name, as in
`set04_d1_side_own.png`.

**Portraits** 0 to 43 and 53 to 68 are offered in character creation. A letter after the number adds an extra choice, as
in `portrait38b.webp`. EOB1's joinable characters are in `hires/common/portraits/npcs`, and EOB3's own (69 to 81) in
`hires/eob3/portraits/npcs/portrait_69.webp` and up.

**Templates:** `python tools/wall_templates.py make --out templates` writes layered PSD templates for EOB1's walls, doors and switches,
showing where each piece sits (it needs `pip install numpy pillow opencv-python`, and `EOB_DATA` set to EOB1's folder).

### Music

Files in `hires/<game>/music`, as Opus, Ogg, MP3, FLAC or WAV:

| Name | Plays |
|---|---|
| `intro` (or `title`, `story`, `credits`, `waterdeep`) | The introduction |
| `menu`, `chargen`, `camp` | Main menu, character creation, resting |
| `level01`, `level02`... | That dungeon level |
| `dungeon` | Any level without its own file |
| `bossbattle`, `finale` | The last fight, the ending |

### Movies

Put `Intro` and `Ending` in `hires/<game>/video` as `.mp4`, `.mkv` or `.webm`, then set Movies to Enhanced. They aren't in
this repository because of their size.

## For developers

- [PROJECT_NOTES.md](PROJECT_NOTES.md) covers the structure, the conventions and a log of every step.
- [docs/TRILOGY_DESIGN.md](docs/TRILOGY_DESIGN.md) is the design of the three-game build.
- The tests need the original files. Set `EOB_DATA`, `EOB2_DATA` and `EOB3_DATA` to the three game folders, then:

  ```
  pip install pillow
  python tests/run_tests.py
  ```

- `export_dialogue.py` writes EOB1's dialogue to a text file, and `tools/eob1_scripts.py <level>` prints an EOB1
  level's scripts.

## Credits and licence

The code is released under the **GNU General Public License v3** ([LICENSE](LICENSE)). Parts of it are based on the kyra
engine of [ScummVM](https://www.scummvm.org), copyright the ScummVM team.

The redrawn art and music in `hires` were made for this project by its author. The Morris Roman font (`launcher.ttf`,
`font6.ttf`, `font8.ttf`) is by Dieter Steffmann, is not covered by the GPL, and keeps its own terms.

*Eye of the Beholder*, *Dungeons & Dragons* and *Forgotten Realms* belong to their owners. This is an unofficial fan
project, not affiliated with or endorsed by them. Please buy the games.
