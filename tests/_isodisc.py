"""Test helper: build a stand-in Sega CD data track (ISO9660, MODE1/2352 or 2048) holding some files."""
import struct


def build_iso(path, files, sector=2352):
    """files: {name: bytes}; layout: sector 16 PVD, 17 terminator, 18 root dir, files from 20."""
    sectors = {}
    pos = 20
    extents = {}
    for name, data in files.items():
        extents[name] = (pos, len(data))
        for i in range(0, len(data), 2048):
            sectors[pos + i // 2048] = data[i:i + 2048].ljust(2048, b"\0")
        pos += (len(data) + 2047) // 2048
    def rec(name, lba, size, flags=0):
        nm = name.encode()
        r = bytearray(33 + len(nm))
        r[2:6] = struct.pack("<I", lba); r[6:10] = struct.pack(">I", lba)
        r[10:14] = struct.pack("<I", size); r[14:18] = struct.pack(">I", size)
        r[25] = flags; r[32] = len(nm); r[33:] = nm
        if len(r) % 2: r.append(0)
        r[0] = len(r)
        return bytes(r)
    root = rec("\0", 18, 2048, 2) + rec("\1", 18, 2048, 2)
    for name, (lba, size) in extents.items():
        root += rec(name + ";1", lba, size)
    sectors[18] = root.ljust(2048, b"\0")
    pvd = bytearray(2048); pvd[0] = 1; pvd[1:6] = b"CD001"; pvd[6] = 1
    pvd[156:156 + 34] = rec("\0", 18, 2048, 2)[:34].ljust(34, b"\0")
    pvd[156] = 34
    sectors[16] = bytes(pvd)
    last = max(sectors) + 1
    with open(path, "wb") as f:
        for s in range(last):
            data = sectors.get(s, b"\0" * 2048)
            if sector == 2352:
                f.write(b"\0" + b"\xff" * 10 + b"\0" + b"\0\0\0\1" + data + b"\0" * 288)
            else:
                f.write(data)
