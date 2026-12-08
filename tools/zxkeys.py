#!/usr/bin/env python3
"""zxkeys.py 'CMD; CMD; ...' - a FUSE_SCRIPT (see tools/fuse-kit.patch) from a short key line.

Commands are separated by ';' or newlines. Everything the patched Fuse knows passes through
(wait N, key K+K, down K, up K, shot F, scr F, snap F, flash F, nmi, reset, quit); two more:

  type TEXT    one key per character: a-z, 0-9, space; A-Z with CAPS SHIFT; . , " : ; and the
               other symbols with SYMBOL SHIFT (the 48K keyboard). \\n is ENTER. Remember the 48K
               BASIC editor: in K mode a letter is a keyword (j = LOAD).
  enter        ENTER

Example: tools/zxkeys.py 'wait 100; type 10 PRINT 6*7\\n; wait 20; shot build/shot.png; quit'
"""
import sys

SYM = {
    ".": "m", ",": "n", '"': "p", ":": "z", ";": "o", "%": "5", "*": "b", "+": "k", "-": "j",
    "=": "l", "/": "v", "(": "8", ")": "9", "_": "0", "$": "4", "!": "1", "?": "c", "<": "r",
    ">": "t", "#": "3", "@": "2", "&": "6", "'": "7", "^": "h", "[": "y", "]": "u", "{": "f",
    "}": "g", "\\": "d", "|": "s", "~": "a",
}


def key_for(ch):
    if ch == "\n":
        return "enter"
    if ch == " ":
        return "space"
    if ch.isdigit() or "a" <= ch <= "z":
        return ch
    if "A" <= ch <= "Z":
        return "caps+" + ch.lower()
    if ch in SYM:
        return "sym+" + SYM[ch]
    sys.exit("zxkeys: no key for %r" % ch)


def expand(line):
    """One script command -> list of FUSE_SCRIPT lines."""
    line = line.strip()
    if not line:
        return []
    if line == "enter":
        return ["key enter"]
    if line.startswith("type "):
        text = line[5:].replace("\\n", "\n")
        return ["key " + key_for(ch) for ch in text]
    return [line]


def main():
    text = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else sys.stdin.read()
    out = []
    # split on ';' and newlines, but a ';' inside "type ..." is a key: write it as \;
    text = text.replace("\\;", "\0")
    for part in text.replace("\n", ";").split(";"):
        out += expand(part.replace("\0", ";"))
    print("\n".join(out))


if __name__ == "__main__":
    main()
