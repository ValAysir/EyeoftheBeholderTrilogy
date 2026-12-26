# CINE.EXE's ACF scripts (EOB3's films)

Worked out for step E3-7 from CINE.EXE (16-bit DOS, Borland C++ 1991; addresses below are
offsets in the image after its 0x2000-byte header, `ndisasm -b16`) and checked against the
four films' data (INTRO, FINALE, LICH, DARK.GFF). The data segment is at 0x16b70 (paragraph
0x16b7); far calls land at segment*16 + offset in the image.

## Form

An ACF chunk is little-endian 16-bit words. An instruction's first word is its length in
bytes (low byte) and its opcode (high byte); its arguments are the next (length-2)/2 words.
Opcode 0 ends it.

## The runner (0x3f4a, "ViewAnimation")

A film is its ACF scripts in CINE.EXE's own order (a switch on the film at 0x3cc6):
INTRO 1, 2, 3, 4, 5, **7, 6**; LICH 1, 2; DARK 1, 2, 3; FINALE 1, 2, 3, 4. ACF n animates
BMA n. After the last, TerminateViewer (0x4986) stops the song and frees everything - it
doesn't wait for the song's end (LICH's and DARK's pictures end at about 24 s, their songs
run 62 and 74 s). For each script:

1. **First pass**: opcode 1 lines declare the BMA's bitmap files, in order:
   `1 [number, frames, bytes]` (the frame count and byte size match the chunk's files).
2. **Second pass**: every instruction through a 128-entry jump table (0x3f40 + 0x946);
   an opcode with no handler (2, and 1 here) falls to the default, which only polls the
   keyboard (0x5019, "CheckEvent") and carries on. The run ends at opcode 0 or the end.

## The clock

Frames and waits count **ticks**. A tick is a callback from the film's music: the XMIDI
callback controller (119) with value 127 (handler 0xffe0: `inc word [155d:31]`). Each film's
AdLib song (FSEQ 1) has them throughout - INTRO 1001 over 157 s, FINALE 792 over 117 s,
LICH and DARK 401 each - so a film keeps time with its music. Waits that find more than one
tick passed add the excess to a "late" counter (no catching up).

## Pages

The drawing primitives are function pointers set at start-up into a display driver
(EOB3's MCGA.DLL): page 0 is the screen, page 1 the page being composed. Pictures draw
onto page 1 (0x1200); "show" (0x1290) copies page 1 to the screen.

## Opcodes

Names are CINE.EXE's own (its error table at DS 0x69e..0x77e, read one entry on - checked on
40, 41, 42, 60, 63, 80). Arguments are the instruction's words.

| op | name | arguments | what it does | evidence |
|---|---|---|---|---|
| 0 | (end) | - | ends the script | runner 0x487f |
| 1 | (declare) | number, frames, bytes | first pass only: the BMA's bitmap files and frame counts | 0x407d-0x411d |
| 2 | (none) | index, value | no handler: ignored (INTRO lists 66 "i, 14") | table entry 2 = default |
| 3 | InterruptOn | - | keyboard events queued from now (the film can be skipped) | 0x4f41 -> 0xdb3f sets [b53]; ISR 0xdab3 reads int 16h only then |
| 4 | InterruptOff | - | keyboard events no longer queued (DARK, LICH, FINALE start so) | 0x4f73 -> 0xdb61 |
| 5 | NextFrame | - | wait for a tick, draw the BMA's next frame (a delta) on page 1 and show it; past a file's frames, on to the next declared file | 0x4c81 |
| 6 | WaitFrame | n | wait n ticks | 0x4d96 |
| 7 | Repeat | - | rewind: frame and file counters, the clock to 0 | 0x4e03 |
| 8 | FloodFillPageOneAndWait | colour, n | fill page 1 with the colour, show it, wait n ticks | 0x4e53: [0x1298](1, colour), [0x1290](-1) |
| 20 | (palette entry) | index<<8 \| r, g<<8 \| b | one colour (6-bit) into the palette being built | 0x6192: buffer 14bb:index*3 |
| 21 | (set palette) | - | the built palette to the screen | 0x6205: c65:508(14bb:0, 0x100 colours) |
| 40 | LoadBitmap | slot (0-4), BMP | load BMP chunk into a slot; then wait until 2 ticks since the instruction began | 0x5076 |
| 41 | FreeBitmap | slot | free the slot | 0x51df |
| 42 | DrawBitmap | slot, x, y | draw the slot's picture on page 1 at x, y | 0x52df: [0x1200] |
| 43 | ShowBitmaps | - | show page 1 | 0x5424: [0x1290] |
| 60 | Pixelate | n | dissolve page 1 onto the screen pixel by pixel (17-bit LFSR, taps 0x12000: x = v & 0x1ff, y = v >> 9, 75000 steps), show, then wait until n ticks since it began | 0x560c |
| 63 | FadeSlotsToVal | first, last, r, g, b, n | every colour first..last stepped one unit (of 63) per refresh toward (r, g, b) until there, then wait until n ticks | 0x5ac8 |
| 64 | FadeToPaletteChunk | PAL, n | as 63, toward the PAL chunk's colours | 0x5df6 ('PAL ' load) |
| 88 | VerticalVenicianWipe | slats, n | page 1 onto the screen in vertical venetian-blind bands, over n ticks | 0x992e |
| 90 | HorizontalWipe | direction (1, 2), n | page 1 onto the screen, a horizontal wipe, over n ticks | 0x9f2a |
| 91 | VerticalWipe | direction (1, 2), n | page 1 onto the screen, a vertical wipe, over n ticks | 0xa13d (tests 1, 2) |
| 100 | PlaySong | n | start the film's song n (FSEQ n for AdLib) | 0x8419 |
| 127 | ParalaxBitmapsRight | bgA, bgB, fgA, fgB, x1, y1, x2, y2, distance, bg step, fg step, n | BMPs bgA/bgB (background) and fgA/fgB (foreground) loaded; scrolled right inside the rectangle (x1, y1)-(x2, y2): the background `distance` pixels in `bg step`s (one a tick), the foreground at fg step / bg step times that; then wait until n ticks | 0x7d6c: four 'BMP ' loads, clamps, 0x4f99 (step that divides the distance) |

Opcodes the films don't use (left out): 22-26 (palette: LoadPaletteChunk, RemapPalette,
AveragePalettes, ColorCycle, StopCycle and kin), 44, 61 (Boxelate), 62 (CrossFade), 80-87,
89, 92-94 (the other wipes: iris, rectangle, diamond, diagonal, from-centre, corner,
custom), 101-103 (FadeSongIn, FadeSongOut, SetSample), 121-126 (scrolls, ParalaxBitmapsLeft).

## Callbacks other than ticks

The music callback (0xffe0) also takes values 1-34 (sound triggers, through 122b:d36) and
0x23-0x4c (stored); the four films' AdLib songs use only 127.
