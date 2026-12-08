#!/usr/bin/env python3
"""scr2txt.py SCREEN.scr ROM [FONT.bin...] - the Spectrum screen as 24 lines of text.

Each 8x8 cell is compared with the ROM font (48.rom, characters 32-127 at 0x3D00) and with any
extra 768-byte fonts given (a program's own font, same layout). Inverse cells match too.
Text in a narrow font (the Spectranet's 42 columns) does not sit in the cells and reads as '?'. A cell
that matches nothing prints as '?', an empty cell as a space.
"""
import sys


def cell(scr, row, col):
    """The 8 bitmap bytes of a character cell (the Spectrum's split screen layout)."""
    base = ((row & 0x18) << 8) | ((row & 7) << 5) | col
    return bytes(scr[base + (line << 8)] for line in range(8))


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    scr = open(sys.argv[1], "rb").read()
    fonts = [open(sys.argv[2], "rb").read()[0x3D00:0x4000]]
    fonts += [open(f, "rb").read()[:768] for f in sys.argv[3:]]
    table = {}
    for font in reversed(fonts):  # the ROM font wins over look-alikes
        for i in range(96):
            glyph = font[i * 8:i * 8 + 8]
            table[glyph] = "©" if i == 95 else chr(32 + i)
            table.setdefault(bytes(b ^ 0xFF for b in glyph), table[glyph])
    table[bytes(8)] = " "
    for row in range(24):
        line = "".join(table.get(cell(scr, row, col), "?") for col in range(32))
        print(line.rstrip())


if __name__ == "__main__":
    main()
