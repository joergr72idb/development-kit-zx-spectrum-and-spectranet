#!/usr/bin/env python3
"""zxkeys.py 'CMD; CMD; ...' - a FUSE_SCRIPT (see tools/fuse-kit.patch) from a short key line.

Commands are separated by ';' or newlines. Everything the patched Fuse knows passes through
(wait N, key K+K, down K, up K, shot F, scr F, snap F, flash F, nmi, reset, quit), plus the key
script core every kit understands (wait Nms, type, key NAME, joy DIR) and one more:

  wait Nms     N milliseconds (50 frames a second); a bare 'wait N' stays frames
  key NAME     also RETURN ENTER SPACE, ESC = BREAK (CAPS SHIFT + SPACE), UP DOWN LEFT RIGHT = the
               cursor keys (CAPS SHIFT + 7 6 5 8); other keys as Fuse writes them (a-z 0-9 caps sym)
  joy DIR      a cursor joystick (keys 5 6 7 8, fire 0): up down left right fire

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


NAMES = {"RETURN": "enter", "ENTER": "enter", "SPACE": "space", "ESC": "caps+space",
         "UP": "caps+7", "DOWN": "caps+6", "LEFT": "caps+5", "RIGHT": "caps+8"}
JOY = {"up": "7", "down": "6", "left": "5", "right": "8", "fire": "0"}


def expand(line):
    """One script command -> list of FUSE_SCRIPT lines."""
    line = line.strip()
    if not line:
        return []
    word, _, arg = line.partition(" ")
    arg = arg.strip()
    if word == "wait" and arg.endswith("ms") and arg[:-2].isdigit():
        return ["wait %d" % max(1, round(int(arg[:-2]) * 50 / 1000))]
    if word == "key" and arg.upper() in NAMES:
        return ["key " + NAMES[arg.upper()]]
    if word == "joy":
        if arg.lower() not in JOY:
            sys.exit("zxkeys: joy up, down, left, right or fire, not %r" % arg)
        return ["key " + JOY[arg.lower()]]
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
