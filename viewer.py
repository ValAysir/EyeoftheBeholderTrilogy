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

"""
viewer.py - Browse every full-screen image in the original game data.

Useful for finding which sprite sheet holds what, and which palette goes with
which image, before wiring graphics into the renderer.

Run:
    python viewer.py --data-dir path/to/EYE
    python viewer.py --data-dir path/to/EYE --export out_png   # save all as PNG

Controls:
    Left / Right    previous / next image
    Up / Down       cycle palettes
    Home            back to the image's default palette
    S               save the current view as a PNG
    Esc             quit
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pygame

from assets import Image, _library, default_palette_for, read_game_file
from formats import CPS_HEADER, SCREEN_H, SCREEN_W, decode_image, load_palette
from renderer import draw_fullscreen, image_to_surface

SKIP = {"EOBTITLE.CMP"}  # doesn't decode cleanly; the real title is TITLE-V.CMP


def list_images(data_dir: str) -> list[str]:
    """Names of all compressed 320x200 images in the archives, sorted."""
    names = set()
    for archive in _library(str(Path(data_dir).resolve())).archives:
        for name in archive.names():
            if not name.endswith((".CPS", ".CMP")) or name in SKIP:
                continue
            data = archive.read(name)
            if len(data) >= CPS_HEADER.size:
                _size, method, out_size, _pal = CPS_HEADER.unpack_from(data, 0)
                if method == 4 and out_size == SCREEN_W * SCREEN_H:
                    names.add(name)
    return sorted(names)


def list_palettes(data_dir: str) -> list[str]:
    names = set()
    for archive in _library(str(Path(data_dir).resolve())).archives:
        names.update(n for n in archive.names() if n.endswith((".COL", ".PAL")))
    return sorted(names)


def build(data_dir: str, image_name: str, palette_name: str) -> Image:
    pixels = decode_image(read_game_file(data_dir, image_name))
    palette = load_palette(read_game_file(data_dir, palette_name))
    return Image(image_name, SCREEN_W, SCREEN_H, pixels, palette)


def export_all(data_dir: str, out_dir: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    images = list_images(data_dir)
    for name in images:
        pal = default_palette_for(data_dir, name)
        surf = image_to_surface(build(data_dir, name, pal))
        pygame.image.save(surf, str(out / f"{Path(name).stem}.png"))
    print(f"Saved {len(images)} images to {out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="EOB asset viewer")
    parser.add_argument("--data-dir", required=True, help="the game folder with EOBDATA*.PAK")
    parser.add_argument("--export", metavar="DIR", help="save every image as PNG and exit")
    args = parser.parse_args()

    if args.export:
        export_all(args.data_dir, args.export)
        return

    images = list_images(args.data_dir)
    palettes = list_palettes(args.data_dir)
    if not images:
        print("No images found.")
        return

    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W * 3, SCREEN_H * 3 + 30))
    font = pygame.font.Font(None, 24)
    clock = pygame.time.Clock()

    index = 0
    pal_index = palettes.index(default_palette_for(args.data_dir, images[0]))
    surf = None
    dirty = True

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                key = event.key
                if key == pygame.K_ESCAPE:
                    running = False
                elif key in (pygame.K_RIGHT, pygame.K_LEFT):
                    index = (index + (1 if key == pygame.K_RIGHT else -1)) % len(images)
                    pal_index = palettes.index(default_palette_for(args.data_dir, images[index]))
                    dirty = True
                elif key in (pygame.K_UP, pygame.K_DOWN):
                    pal_index = (pal_index + (1 if key == pygame.K_DOWN else -1)) % len(palettes)
                    dirty = True
                elif key == pygame.K_HOME:
                    pal_index = palettes.index(default_palette_for(args.data_dir, images[index]))
                    dirty = True
                elif key == pygame.K_s and surf is not None:
                    out = f"{Path(images[index]).stem}_{Path(palettes[pal_index]).stem}.png"
                    pygame.image.save(surf, out)
                    print(f"Saved {out}")

        if dirty:
            surf = image_to_surface(build(args.data_dir, images[index], palettes[pal_index]))
            pygame.display.set_caption(f"EOB viewer - {images[index]}")
            dirty = False

        view = screen.subsurface((0, 0, SCREEN_W * 3, SCREEN_H * 3))
        draw_fullscreen(view, surf)
        screen.fill((20, 20, 24), (0, SCREEN_H * 3, SCREEN_W * 3, 30))
        label = (f"{index + 1}/{len(images)}  {images[index]}   palette: {palettes[pal_index]}"
                 "   [<- ->] image  [up/down] palette  [S] save")
        screen.blit(font.render(label, True, (220, 220, 220)), (8, SCREEN_H * 3 + 6))
        pygame.display.flip()
        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    main()
