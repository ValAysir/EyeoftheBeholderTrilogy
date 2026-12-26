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
eob.py - The program's entry point (what EOB.exe runs).

    python eob.py [options]        # the same as python game.py [options]

Packaged, it writes a log to saves/eob.log, and shows a message box if
the game stops with an error.
"""

import sys
import traceback


def run() -> None:
    import paths
    log = paths.setup_logging()
    try:
        import game
        game.main()
    except SystemExit:
        raise
    except Exception:
        detail = traceback.format_exc()
        print(detail, file=sys.stderr)
        where = f"\n\nThe details are in {log}" if log else ""
        paths.show_error("The game stopped with an error:\n\n"
                         + detail.strip().splitlines()[-1] + where)
        sys.exit(1)


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()   # (the sound renderer's process, packaged: audio._render_pool)
    if len(sys.argv) > 1 and sys.argv[1] == "--eob3":            # (EOB3 step E3-2) EOB3, from its own scripts
        from aesop import host
        sys.exit(host.run(sys.argv[2] if len(sys.argv) > 2 else None)[0])
    if len(sys.argv) > 1 and sys.argv[1] == "--aesop-bench":     # (EOB3 step E3-1) the interpreter's speed, no window
        from aesop import bench
        sys.exit(bench.main(sys.argv[2:]))
    run()
