#!/usr/bin/env python3
"""scr2txt.py SCREEN.scr ROM [--sna SNAPSHOT.sna] [--font4 FONT4.bin] [FONT.bin...] - the Spectrum screen as 24 lines of text.

Each 8x8 cell is compared with the ROM font (48.rom, characters 32-127 at 0x3D00) and with any
extra 768-byte fonts given (a program's own font, same layout). With --sna the font the program
uses is taken from the snapshot too: the system variable CHARS (23606, the font address - 256)
says where it is. Inverse cells match too. Like shot.txt in every kit: a cell that matches
nothing (graphics, UDGs) prints as '#', an empty cell as a space.

Text in a 6-pixel font (40-42 columns, e.g. the Spectranet's or a program's own) does not sit in the
8-pixel cells: for every character row a second pass looks for 6-pixel glyphs at any pixel
position - the fonts' glyphs squeezed the common ways (two middle columns merged, the first or the
last column dropped) - and a row with unrecognized cells takes the reading that recognizes more characters.

Text in a 4-pixel font (64 columns, z88dk's console) is not derived from the ROM font: with --font4 a
768-byte 4x8 font (96 characters, 8 bytes each, the glyph in the low 4 bits, z88dk's
font_4x8_default.bin) is matched on the 64-column grid, the same way.
"""
import sys


def cell(scr, row, col):
    """The 8 bitmap bytes of a character cell (the Spectrum's split screen layout)."""
    base = ((row & 0x18) << 8) | ((row & 7) << 5) | col
    return bytes(scr[base + (line << 8)] for line in range(8))


def program_font(sna):
    """The program's font from a 48K .sna (27-byte header, then RAM from 0x4000), b'' if it is
    the ROM's or the snapshot is no 48K one."""
    if len(sna) != 27 + 49152:
        return b""
    ram = lambda a: sna[27 + a - 0x4000]
    addr = ram(23606) | ram(23607) << 8
    start = addr + 256                  # CHARS points 256 bytes below character 32
    if start < 0x4000 or start + 768 > 0x10000:
        return b""                      # the ROM font (0x3D00) or nonsense
    return sna[27 + start - 0x4000:27 + start - 0x4000 + 768]


def squeezed(glyph):
    """6-pixel versions of an 8x8 glyph (pixels in bits 6-1): left aligned in bits 7-2."""
    out = []
    for merge in ("34", "drop1", "drop6"):
        rows = []
        for b in glyph:
            if merge == "34":       # columns 1 2 (3|4) 5 6 -> 5 pixels, then a blank column
                v = (b & 0x60) << 1 | (0x20 if b & 0x18 else 0) | (b & 0x06) << 2
            elif merge == "drop1":  # columns 2-6
                v = (b & 0x3E) << 2
            else:                   # columns 1-5
                v = (b & 0x7C) << 1
            rows.append(v & 0xFC)
        out.append(bytes(rows))
    return out


def narrow_line(scr, row, table6):
    """One character row read as 6-pixel text at any x: (text, recognized count)."""
    lines = [cell_row_bits(scr, row, line) for line in range(8)]
    text, x, hits = [], 0, 0
    while x <= 256 - 6:
        key = bytes(((lines[l] >> (256 - 6 - x)) & 0x3F) << 2 for l in range(8))
        ch = table6.get(key)
        if ch is not None and ch != " ":
            col = x // 6
            text.extend(" " * (col - len(text)))
            text.append(ch)
            hits += 1
            x += 6
        else:
            x += 1
    return "".join(text), hits


def quarter_line(scr, row, table4):
    """One character row read as 64 columns of 4-pixel text: (text, recognized count)."""
    lines = [cell_row_bits(scr, row, line) for line in range(8)]
    text, hits = [], 0
    for col in range(64):
        key = bytes((lines[l] >> (252 - 4 * col)) & 0x0F for l in range(8))
        ch = " " if not any(key) else table4.get(key, "#")
        text.append(ch)
        hits += ch not in (" ", "#")
    return "".join(text), hits


def cell_row_bits(scr, row, line):
    """Pixel line `line` of character row `row` as one 256-bit number (leftmost pixel = top bit)."""
    v = 0
    for col in range(32):
        v = v << 8 | cell(scr, row, col)[line]
    return v


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    args = sys.argv[1:]
    sna = None
    if "--sna" in args:
        i = args.index("--sna")
        sna = args[i + 1]
        del args[i:i + 2]
    font4 = None
    if "--font4" in args:
        i = args.index("--font4")
        font4 = open(args[i + 1], "rb").read()[:768]
        del args[i:i + 2]
    scr = open(args[0], "rb").read()
    fonts = [open(args[1], "rb").read()[0x3D00:0x4000]]
    if sna:
        fonts.append(program_font(open(sna, "rb").read()))
    fonts += [open(f, "rb").read()[:768] for f in args[2:]]
    fonts = [f for f in fonts if f]
    table = {}
    for font in reversed(fonts):  # the ROM font wins over look-alikes
        for i in range(96):
            glyph = font[i * 8:i * 8 + 8]
            table[glyph] = "©" if i == 95 else chr(32 + i)
            table.setdefault(bytes(b ^ 0xFF for b in glyph), table[glyph])
    table[bytes(8)] = " "
    table6 = {}
    for font in reversed(fonts):
        for i in range(1, 96):      # not the space: blank stretches are not characters
            for g in squeezed(font[i * 8:i * 8 + 8]):
                table6[g] = "©" if i == 95 else chr(32 + i)
    table4 = {}
    if font4:
        for i in range(1, 96):
            table4.setdefault(bytes(b & 0x0F for b in font4[i * 8:i * 8 + 8]), "©" if i == 95 else chr(32 + i))
    for row in range(24):
        cells = [table.get(cell(scr, row, col)) for col in range(32)]
        line = "".join(c if c is not None else "#" for c in cells)
        wide_hits = sum(1 for c in cells if c not in (None, " "))
        narrow, narrow_hits = narrow_line(scr, row, table6)
        # only rows the 8-pixel pass could not read: parts of 8-pixel letters also match 6-pixel glyphs
        if None in cells and narrow_hits > wide_hits and narrow_hits >= 3:
            line, wide_hits = narrow, narrow_hits
        if table4 and None in cells:
            quarter, quarter_hits = quarter_line(scr, row, table4)
            if quarter_hits > wide_hits and quarter_hits >= 3:
                line = quarter
        print(line.rstrip())


if __name__ == "__main__":
    main()
