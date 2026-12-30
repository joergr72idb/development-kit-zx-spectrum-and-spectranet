"""What is in the ULA, the Spectranet and its network chip, with its meaning (zx_mcp.py's tool "chips").

The ULA's port $FE and the Spectranet's paging ports cannot be read back. Fuse writes what it knows of them into its snapshots (.szx, blocks
SPCR and SNET): the tool writes one into build/ and reads it. Nothing in the machine is touched.
ULA: Smith, The ZX Spectrum ULA (chapter 19-4, border register; 20, sound and tape). System variables: Logan/O'Hara, The Complete Spectrum ROM
Disassembly. Spectranet and W5100: Fuse's peripherals/spectranet.c and nic/w5100.c."""
import struct

COLOURS = ("black", "blue", "red", "magenta", "green", "cyan", "yellow", "white")
RGB = ("#000000", "#0000D7", "#D70000", "#D700D7", "#00D700", "#00D7D7", "#D7D700", "#D7D7D7")
ULA, PAGE_A, PAGE_B, TRAP, CONTROL = 0xFE, 0x003B, 0x013B, 0x023B, 0x033B
PORTS = {ULA: "the ULA", PAGE_A: "the Spectranet's page A", PAGE_B: "the Spectranet's page B", TRAP: "the Spectranet's trap", CONTROL: "the Spectranet's control"}
VARS = {23624: ("BORDCR", 1), 23693: ("ATTR_P", 1), 23672: ("FRAMES", 3), 23561: ("REPDEL", 1)}


def blocks(data):
    """a .szx file: {id: content}"""
    out, i = {}, 8
    if data[:4] != b"ZXST":
        raise ValueError("Fuse wrote no .szx snapshot")
    while i + 8 <= len(data):
        n = struct.unpack("<I", data[i + 4:i + 8])[0]
        out.setdefault(data[i:i + 4].rstrip(b"\0").decode("latin-1"), data[i + 8:i + 8 + n])
        i += 8 + n
    return out


def port_text(p):
    return f"port ${p:0{2 if p < 0x3B or p == ULA else 4}X}"


def attribute(v):
    return f"ink {COLOURS[v & 7]}, paper {COLOURS[v >> 3 & 7]}" + (", bright" if v & 64 else "") + (", flashing" if v & 128 else "")


def chips(szx, peek):
    """szx: the snapshot's bytes; peek(address, n) -> bytes"""
    b = blocks(szx)
    fe = b["SPCR"][3]
    ula = [{"name": "Port $FE", "address": port_text(ULA), "value": f"${fe:02X}", "means": f"border {COLOURS[fe & 7]}, speaker {'out' if fe & 16 else 'in'}, MIC {fe >> 3 & 1}",
            "colour": RGB[fe & 7], "title": "bits 0-2 the border, bit 3 the tape output, bit 4 the speaker: a tone is this bit changing again and again. The port reads the keyboard, not this value"}]

    def var(a, means, **more):
        name, n = VARS[a]
        v = int.from_bytes(peek(a, n), "little")
        return {"name": name, "address": f"${a:04X}", **({"last": f"${a + n - 1:04X}"} if n > 1 else {}), "value": f"${v:0{2 * n}X}", "means": means(v),
                "title": f"a system variable of the ROM, {a}", **more}
    system = [var(23624, lambda v: f"border {COLOURS[v >> 3 & 7]}; the lower lines: {attribute(v)}", colour=RGB[peek(23624, 1)[0] >> 3 & 7]),
              var(23693, lambda v: f"new text: {attribute(v)}"),
              var(23672, lambda v: f"{v // 50 // 60} min {v // 50 % 60} s, counted by the interrupt (50 a second)"),
              var(23561, lambda v: f"a held key repeats after {v * 20} ms")]
    out = [{"name": "ULA", "does": "border, speaker, tape", "registers": ula}, {"name": "ROM", "does": "its system variables", "registers": system}]
    if "SNET" in b:
        s = b["SNET"]
        flags, a, bb, trap = struct.unpack("<HBBH", s[:6])
        w = s[6:0x36]
        where = lambda p: {0: "flash"}.get(p >> 5, "the network chip" if p in range(0x40, 0x48) else "RAM" if p >= 0xC0 else "nothing")
        paged = f"$0000-$3FFF is the Spectranet, {'by port $033B' if flags & 2 else 'by a trap'}" if flags & 1 else "$0000-$3FFF is the Spectrum's ROM"
        out.append({"name": "Spectranet", "does": "its memory in place of the ROM", "registers": [
            {"name": "Paged in", "address": port_text(CONTROL), "value": "yes" if flags & 1 else "no", "means": paged},
            {"name": "Page A", "address": port_text(PAGE_A), "value": f"${a:02X}", "means": f"at $1000: page ${a:02X}, {where(a)}"},
            {"name": "Page B", "address": port_text(PAGE_B), "value": f"${bb:02X}", "means": f"at $2000: page ${bb:02X}, {where(bb)}"},
            {"name": "Trap", "address": port_text(TRAP), "value": f"${trap:04X}", "means": f"pages in at ${trap:04X}" if flags & 4 else "off",
             "title": "two writes, low byte first"}]})
        dots = lambda x: ".".join(str(i) for i in x)
        row = lambda name, r, n, means, value=None: {"name": name, "address": f"${r:04X}", **({"last": f"${r + n - 1:04X}"} if n > 1 else {}),
                                                     "value": value or "$" + w[r:r + n].hex().upper(), "means": means, "read": True, "title": "a register of the W5100, counted from its start"}
        kb = lambda v: " + ".join(str(1 << (v >> 2 * i & 3)) for i in range(4)) + " KB"
        out.append({"name": "W5100", "does": "the network chip", "registers": [
            row("MAC", 9, 6, w[9:15].hex(":").upper()), row("IP", 15, 4, dots(w[15:19])), row("Netmask", 5, 4, dots(w[5:9])),
            row("Gateway", 1, 4, dots(w[1:5])), row("Mode", 0, 1, "ping is not answered" if w[0] & 16 else "ping is answered"),
            row("Receive", 0x1A, 1, f"{kb(w[0x1A])} for the four sockets"), row("Send", 0x1B, 1, f"{kb(w[0x1B])} for the four sockets")]})
    return out
