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
aesop - John Miles' AESOP engine, which runs Eye of the Beholder III (EOB3 step E3-1).

The game is compiled SOP bytecode in EYE.RES; this package reads that file
(res), decodes its pictures and palettes (bitmap, palette), disassembles and
runs its code (code, dasm, vm, objects). Standard library only: no pygame, so
it runs anywhere the game does, including the speed check (bench).

Ported from Thirdeye (github.com/psi29a/thirdeye, GPLv3), with John Miles'
public-domain AESOP/32 source and Mirek Luza's DAESOP as references.
See docs/superpowers/specs/2026-12-04-eob3-design.md.
"""
