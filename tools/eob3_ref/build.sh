#!/bin/sh
# Builds the reference tools from Thirdeye's source (github.com/psi29a/thirdeye, GPLv3):
# DAESOP (Mirek Luza's AESOP disassembler) and bitmap_dump (Thirdeye's bitmap decoder).
# Usage: tools/eob3_ref/build.sh [/path/to/thirdeye]   -> tools/eob3_ref/bin/
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
TE=${1:-/home/claude/thirdeye}
mkdir -p "$HERE/bin"
sed 's/@[A-Za-z_]*@/0/g' "$TE/apps/daesop/config.hpp.cmake" > "$HERE/bin/config.hpp"
g++ -std=c++20 -O1 -I"$HERE/bin" -I"$TE/apps/daesop" "$TE"/apps/daesop/*.cpp -o "$HERE/bin/daesop"
cp "$TE/files/bytecode.def" "$HERE/bin/"
g++ -std=c++20 -O1 -include cstring -I"$HERE" -I"$TE/apps/thirdeye/graphics" "$HERE/bitmap_dump.cpp" \
    "$TE/apps/thirdeye/graphics/bitmap.cpp" -o "$HERE/bin/bitmap_dump"
echo "built: $HERE/bin/daesop $HERE/bin/bitmap_dump"
