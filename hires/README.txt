Redrawn pictures for the enhanced graphics go here (our addition).

Same names as export_assets.py's export, e.g.
    hires/monsters/KOBOLD/frame1.png
    hires/ui/hud/box.webp
    hires/ui/playfield/background.jpg
Any size (6x the original fits exactly - see hires_names.csv in the export).
Only redrawn pictures: everything missing is the original, enlarged.
A font: ui/fonts/FONT6.ttf (or .otf) replaces the small font.
Choose View: Enhanced in the launcher, or start with --enhanced.

Walls (EOB1 and EOB2): only the front, biggest pictures are needed - setNN_d1_front,
a decoration's biggest front sprite, a door's (and its button's) biggest size. The game
makes the side and distant views from them. To use a smaller picture of your own instead,
put _own after its name, e.g. set04_d1_side_own.png.
Pits and holes in the ceiling: the one a square ahead (BRICK2's sprite114, sprite118). The
closest view (sprite113, sprite117) is used if it's there.
