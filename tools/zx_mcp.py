#!/usr/bin/env python3
"""MCP server (stdio) for the kit's ZX Spectrum: lets an AI agent drive and debug the running Fuse.

    make mcp                     Fuse (48K + Spectranet) with its control socket build/fuse.sock
    python3 tools/zx_mcp.py      this server; Claude Code starts it from .mcp.json

The control socket is the kit's Fuse patch (FUSE_CONTROL, tools/fuse-kit.patch): owner-only, one
client. It runs keys and waits frame by frame, reads and writes memory, disassembles, and stops
the Z80 at breakpoints (Fuse's own debugger) until `continue` or `step`. When this server ends,
Fuse removes its breakpoints and lets a stopped machine run on.

C names: z88dk's map files (make: build/samples/NAME.map, zcc -m). The Spectrum loads a program
where it was linked, so the addresses are fixed. The maps also name the Spectranet's ROM entry
points (SOCKET, CONNECT, SEND, RECV ... at 3E00h): breakpoints there catch every socket call.

Standard library only. Protocol: MCP over stdio, one JSON-RPC message per line.
"""
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zxkeys  # noqa: E402  (the kit's key table)
import zx_chips  # noqa: E402  (what the ULA and the Spectranet hold)

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOCK = os.environ.get("ZX_SOCK", os.path.join(KIT, "build", "fuse.sock"))
ROM = os.path.join(KIT, "opt", "fuse", "share", "fuse", "48.rom")


class ToolError(Exception):
    pass


class Fuse:
    def __init__(self):
        self.f = None

    def cmd(self, line, timeout=120):
        for _ in (0, 1):
            if self.f is None:
                if not os.path.exists(SOCK):
                    raise ToolError(f"Fuse is not running (no {SOCK}): start it with make mcp")
                s = socket.socket(socket.AF_UNIX)
                try:
                    s.connect(SOCK)
                except OSError:
                    raise ToolError("Fuse does not answer on its control socket (make mcp running?)")
                s.settimeout(timeout)
                self.f = s.makefile("rw")
                self.sock = s
            try:
                self.sock.settimeout(timeout)
                self.f.write(line + "\n")
                self.f.flush()
                reply = self.f.readline()
                if reply:
                    # Fuse's list leaves the memory watches out, but not the comma behind them
                    r = json.loads(reply.replace('"breakpoints":[,', '"breakpoints":['))
                    if not r.get("ok"):
                        raise ToolError(f"Fuse: {r.get('error')} ({line.split()[0]})")
                    return r
            except socket.timeout:
                self.f = None
                raise ToolError(f"no answer from Fuse to {line.split()[0]} within {timeout} s")
            except (OSError, ValueError):
                pass
            self.f = None
        raise ToolError("lost the connection to Fuse (has it been closed?)")


def read_map(path):
    syms = {}
    for line in open(path, errors="replace"):
        m = re.match(r"^(\S+)\s+=\s+\$([0-9A-Fa-f]{4})\s+;\s+(addr|const)", line)
        if m:
            syms[m.group(1)] = (int(m.group(2), 16), m.group(3))
    if not syms:
        raise ToolError(f"no symbols in {path} (a z88dk map file: zcc ... -m)")
    return syms


class Session:
    def __init__(self):
        self.fuse = Fuse()
        self.watches = {}        # Fuse's id -> (read|write|access, address, condition)
        self.syms = {}
        self.map_path = None

    def addr(self, a):
        a = str(a).strip()
        m = re.fullmatch(r"(?:0x|\$|&|#)([0-9a-fA-F]{1,4})|([0-9a-fA-F]{1,4})h", a, re.I)
        if m:
            return int(m.group(1) or m.group(2), 16)
        if a.isdigit():
            return int(a) & 0xFFFF
        for name in (a, "_" + a):
            if name in self.syms:
                return self.syms[name][0]
        raise ToolError(f"unknown address {a!r} (0x8000, $8000, 32768 or a map name)")

    def label(self, a):
        best = None
        for name, (v, kind) in self.syms.items():
            if kind != "addr" or v > a:
                continue
            # at the same address, a real name beats z88dk's section markers (__code_..._head)
            if best is None or v > best[1] or (v == best[1] and best[0].startswith("__")
                                               and not name.startswith("__")):
                best = (name, v)
        if best and a - best[1] < 0x400 and (a == best[1] or not self.const_at(a)):
            return best[0] + (f"+{a - best[1]:#x}" if a != best[1] else "")
        return self.const_at(a)

    def const_at(self, a):
        """an exact constant, e.g. a Spectranet ROM entry (CONNECT = 3E0F)"""
        names = [n for n, (v, kind) in self.syms.items() if kind == "const" and v == a
                 and n.isupper() and not n.startswith("_")]
        return min(names, key=len) if names else ""

    def regs(self, r=None):
        r = dict(r or self.fuse.cmd("regs"))
        r.pop("ok", None)
        out = {k: (f"{v:04X}" if k in ("pc", "sp", "af", "bc", "de", "hl", "ix", "iy", "af_",
                                       "bc_", "de_", "hl_") else v) for k, v in r.items()}
        lab = self.label(r["pc"])
        if lab:
            out["at"] = lab
        return out

    # -- tools
    def t_status(self):
        r = self.fuse.cmd("status")
        r.pop("ok", None)
        r["pc"] = f"{r['pc']:04X}" + (f" ({self.label(r['pc'])})" if self.label(r["pc"]) else "")
        r["map"] = self.map_path
        return r

    def t_screen_text(self):
        scr = os.path.join(KIT, "build", "mcp-screen.scr")
        self.fuse.cmd(f"scr {scr}")
        out = subprocess.run([sys.executable, "-I", os.path.join(KIT, "tools", "scr2txt.py"), scr, ROM],
                             capture_output=True, text=True)
        text = "\n".join(l.rstrip() for l in out.stdout.splitlines()).rstrip()
        return text + "\n(text in the ROM font only: other fonts show as ?; the screenshot shows all)"

    def t_screenshot(self, path=None):
        path = os.path.abspath(path or os.path.join(KIT, "build", "mcp-shot.png"))
        if os.path.exists(path):
            os.remove(path)
        self.fuse.cmd(f"shot {path}")
        if not os.path.exists(path):
            raise ToolError("Fuse wrote no screenshot (built without libpng?)")
        return [{"type": "image", "data": base64.b64encode(open(path, "rb").read()).decode(),
                 "mimeType": "image/png"}, {"type": "text", "text": f"saved as {path}"}]

    def t_type_text(self, text):
        for ch in text.replace("\\n", "\n"):
            try:
                k = zxkeys.key_for(ch)
            except SystemExit:
                raise ToolError(f"no key for {ch!r}")
            self.fuse.cmd(f"key {k}")
        return "typed (48K BASIC: in K mode a letter is a keyword, e.g. j = LOAD)"

    def t_press_key(self, key, action="press"):
        verb = {"press": "key", "down": "down", "up": "up"}.get(action)
        if not verb:
            raise ToolError("action: press, down or up")
        self.fuse.cmd(f"{verb} {key}")
        return f"{action} {key}"

    def t_run_frames(self, frames=50):
        self.fuse.cmd(f"wait {int(frames)}", timeout=int(frames) / 50 + 60)
        return self.t_status()

    def t_registers(self):
        return self.regs()

    def t_read_memory(self, addr, length=64):
        a = self.addr(addr)
        data = bytes.fromhex(self.fuse.cmd(f"peek {a} {int(length)}")["data"])
        lines = []
        for i in range(0, len(data), 16):
            chunk = data[i:i + 16]
            text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
            lines.append(f"{(a + i) & 0xFFFF:04X}  {chunk.hex(' '):<47}  {text}")
        return "\n".join(lines)

    def t_chips(self):
        path = os.path.join(KIT, "build", "mcp-chips.szx")
        if os.path.exists(path):
            os.remove(path)
        self.fuse.cmd(f"snap {path}")
        if not os.path.exists(path):
            raise ToolError("Fuse wrote no snapshot")
        data = open(path, "rb").read()
        return {"state": "stopped" if self.fuse.cmd("status")["halted"] else "running",
                "chips": zx_chips.chips(data, lambda a, n: bytes.fromhex(self.fuse.cmd(f"peek {a} {n}")["data"]))}

    def state_file(self, path):
        if path and not os.path.isabs(path):
            raise ToolError("path: a full path, please")
        return path or os.path.join(KIT, "build", "mcp-freeze.szx")

    @staticmethod
    def whole_state(path):
        """a .szx whose blocks end where the file ends, with the Z80 and the memory in it"""
        with open(path, "rb") as f:
            d = f.read()
        i, names = 8, set()
        while i + 8 <= len(d):
            names.add(d[i:i + 4])
            i += 8 + int.from_bytes(d[i + 4:i + 8], "little")
        return d[:4] == b"ZXST" and i == len(d) and {b"Z80R", b"RAMP"} <= names

    def can_load(self):
        """a Fuse built before the kit's v1.13 cannot take a snapshot back"""
        try:
            self.fuse.cmd("load")
        except ToolError as e:
            if "unknown command" in str(e):
                raise ToolError("this Fuse was built before kit v1.13 and cannot restore: build it again ("
                                f"{'tools/setup-macos.sh' if sys.platform == 'darwin' else 'tools/setup-linux.sh'})")

    def t_freeze(self, path=None):
        path, tmp = self.state_file(path), os.path.join(KIT, "build", "mcp-state.szx")
        self.can_load()
        if not os.path.isdir(os.path.dirname(path)):
            raise ToolError(f"the folder {os.path.dirname(path)} does not exist")
        if os.path.exists(tmp):
            os.remove(tmp)
        self.fuse.cmd(f"snap {tmp}")
        if not os.path.exists(tmp) or not self.whole_state(tmp):
            raise ToolError("Fuse could not save its state")
        shutil.move(tmp, path)
        return {**self.state(), "saved": path, "bytes": os.path.getsize(path)}

    def t_restore(self, path=None):
        path, tmp = self.state_file(path), os.path.join(KIT, "build", "mcp-state.szx")
        if not os.path.exists(path):
            raise ToolError(f"{path} does not exist: freeze first")
        if not self.whole_state(path):
            raise ToolError(f"{path} is no whole state file of Fuse (.szx)")
        self.can_load()
        shutil.copyfile(path, tmp)
        try:
            self.fuse.cmd(f"load {tmp}")
        finally:
            os.remove(tmp)
        return {**self.state(), "restored": path}

    def state(self):
        return {"state": "stopped", **self.regs()} if self.fuse.cmd("status")["halted"] else {"state": "running"}

    def t_write_memory(self, addr, hex):
        a = self.addr(addr)
        h = hex.replace(" ", "")
        self.fuse.cmd(f"poke {a} {h}")
        return f"wrote {len(h) // 2} bytes at {a:04X}"

    def t_disassemble(self, addr=None, count=10):
        a = self.addr(addr) if addr is not None else self.fuse.cmd("regs")["pc"]
        out = []
        for l in self.fuse.cmd(f"disasm {a} {int(count)}")["lines"]:
            lab = self.label(l["addr"])
            out.append(f"{l['addr']:04X}  {l['text']:<24}{'; ' + lab if lab and '+' not in lab else ''}")
        return "\n".join(out)

    def watch(self, action, watch, condition):
        """a stop when memory is read or written. Fuse can do that ("break write ADDR"), its list does not show it:
        the ids are kept here. A breakpoint made right behind it and taken away again tells the id."""
        m = re.match(r"\s*(read|write|access)\s*:\s*(.+?)\s*$", str(watch), re.I)
        if not m:
            raise ToolError("watch: read:ADDR, write:ADDR or access:ADDR (also FIRST-LAST, or port $FE)")
        kind, port, two = m[1].lower(), re.fullmatch(r"port\s*(\S+)", m[2], re.I), re.fullmatch(r"(.+)-(\$[0-9A-Fa-f]+)", m[2])
        first = self.addr(port[1] if port else two[1] if two else m[2])
        last = self.addr(two[2]) if two else first
        if not first <= last < first + 16:
            raise ToolError("watch: a range of 1 to 16 bytes, its first address first")
        places = [f"port {first}"] if port else list(range(first, last + 1))
        if action == "remove":
            ids = [i for i, w in self.watches.items() if w[0] == kind and w[1] in places]
            if not ids:
                raise ToolError(f"no {kind}:{m[2]}")
            for i in ids:
                self.fuse.cmd(f"delete {i}")
                del self.watches[i]
            return
        for a in places:
            for k in ("read", "write") if kind == "access" else (kind,):
                # the ULA listens to every even port, a program may use another one than $FE: the low byte counts
                where = f"port {k} {'0xff' if first == zx_chips.ULA else '0xffff'}:{first}" if port else f"{k} {a}"
                self.fuse.cmd(f"break {where} if {condition or '1 == 1'}")
                newest = max(b["id"] for b in self.fuse.cmd("break 0")["breakpoints"])
                self.fuse.cmd(f"delete {newest}")
                self.watches[newest - 1] = (kind, a, condition)

    def place(self, a):
        """a watched place in words"""
        if isinstance(a, str):
            p = int(a.split()[1])
            return zx_chips.port_text(p) + (f" ({zx_chips.PORTS[p]})" if p in zx_chips.PORTS else "")
        name = next((n for v, (n, size) in zx_chips.VARS.items() if v <= a < v + size), None) or self.label(a)
        return f"{name} (${a:04X})" if name else f"${a:04X}"

    def watch_hit(self):
        """what a stop was for. Fuse does not say it: known only when no breakpoint is at the pc and one place is watched"""
        if len({(w[0], w[1] if isinstance(w[1], str) else "") for w in self.watches.values()}) != 1:
            return {}
        pc = self.fuse.cmd("regs")["pc"]
        if any(b["addr"] == pc for b in self.fuse.cmd("breaks")["breakpoints"]):
            return {}
        kind, a = list(self.watches.values())[0][:2]
        many = sorted({w[1] for w in self.watches.values()}) if not isinstance(a, str) else [a]
        if len(many) > 1 and (many[-1] - many[0] != len(many) - 1):
            return {}
        by = self.last_instruction(pc, [x for x in many if not isinstance(x, str)])
        return {"watch": f"{self.place(a)} is {dict(write='written', read='read', access='read or written')[kind]}"
                         + (f" by the instruction at ${by:04X}" if by is not None else "")}

    def last_instruction(self, pc, places):
        """Fuse stops behind the instruction that used a watched address. Which one it was: the one that ends at the pc (LDIR:
        that stands there) and uses that address with the registers as they are now. None when that is not certain."""
        r, hits = self.fuse.cmd("regs"), []
        for n in (0, 1, 2, 3, 4):
            l = self.fuse.cmd(f"disasm {(pc - n) & 0xFFFF} 1")["lines"][0]
            text = l["text"].upper().replace(" ", "")
            if n == 0 and not re.match(r"(LD|CP)[ID]R", text) or n and l["len"] != n:
                continue
            m = re.match(r"(?:LD|CP)([ID])R?$", text)
            if m:
                at = {(r[p] + (-1 if m[1] == "I" else 1)) & 0xFFFF for p in ("hl", "de")}
            else:
                m = re.search(r"\((HL|BC|DE|IX|IY|[0-9A-F]{4})(?:([+-])([0-9A-F]{2}))?\)", text)
                if not m or text.startswith("JP") or "(SP)" in text:
                    continue
                at = r[m[1].lower()] if m[1].lower() in r else int(m[1], 16)
                at = {(at + (int(m[3], 16) * (-1 if m[2] == "-" else 1) if m[3] else 0)) & 0xFFFF}
                wide = re.fullmatch(r"LD(?:\([0-9A-F]{4}\),(?:HL|BC|DE|SP|IX|IY)|(?:HL|BC|DE|SP|IX|IY),\([0-9A-F]{4}\))", text)
                if wide:
                    at |= {(x + 1) & 0xFFFF for x in at}
            if at & set(places):
                hits.append((pc - n) & 0xFFFF)
        return hits[0] if len(hits) == 1 else None

    def t_breakpoint(self, action, addr=None, condition=None, watch=None):
        if watch is not None and action in ("add", "remove"):
            self.watch(action, watch, condition)
            r = self.fuse.cmd("breaks")
        elif action == "add":
            a = self.addr(addr)
            r = self.fuse.cmd(f"break {a}" + (f" if {condition}" if condition else ""))
        elif action == "remove":
            a = self.addr(addr)
            ids = [b["id"] for b in self.fuse.cmd("breaks")["breakpoints"] if b["addr"] == a]
            if not ids:
                raise ToolError(f"no breakpoint at {a:04X}")
            for i in ids:
                r = self.fuse.cmd(f"delete {i}")
        elif action == "clear":
            r = self.fuse.cmd("delete")
            self.watches.clear()
        elif action == "list":
            r = self.fuse.cmd("breaks")
        else:
            raise ToolError("action: add, remove, clear or list")
        return [{"id": b["id"], "addr": f"{b['addr']:04X}", "at": self.label(b["addr"]),
                 "condition": b["condition"]} for b in r["breakpoints"]] + [
                {"id": i, "watch": f"{k}:{a if isinstance(a, str) else f'{a:04X}'}", "at": "" if isinstance(a, str) else self.label(a), "condition": bool(c)}
                for i, (k, a, c) in self.watches.items()] or "no breakpoints"

    def t_wait_for_stop(self, timeout_ms=10000):
        end = time.time() + int(timeout_ms) / 1000
        while True:
            s = self.fuse.cmd("status")
            if s["halted"]:
                return {"stopped": True, **self.watch_hit(), **self.regs()}
            if time.time() > end:
                return {"stopped": False, "note": "timed out; still running"}
            time.sleep(0.05)

    def t_continue(self):
        self.fuse.cmd("continue")
        return "running"

    def t_pause(self):
        return {"stopped": True, **self.regs(self.fuse.cmd("pause", timeout=10))}

    def t_step(self, count=1, over=False):
        r = None
        for _ in range(int(count)):
            if over:
                note = self.step_over()
                if note:
                    return note
            else:
                r = self.fuse.cmd("step", timeout=10)
        return self.regs(r)

    def step_over(self):
        """one instruction; a call, a rst, a repeating block instruction (ldir) and halt run to the next one"""
        if not self.fuse.cmd("status")["halted"]:
            raise ToolError("the Spectrum is running: pause first")
        here, after = self.fuse.cmd(f"disasm {self.fuse.cmd('regs')['pc']} 2")["lines"]
        if not re.match(r"(call|rst|halt|(ld|cp|in|ot)[id]r)\b", here["text"].strip(), re.I):
            self.fuse.cmd("step", timeout=10)
            return None
        nxt = after["addr"]
        had = {b["id"] for b in self.fuse.cmd("breaks")["breakpoints"]}
        self.fuse.cmd(f"break {nxt}")
        try:
            self.fuse.cmd("continue")
            stopped = self.t_wait_for_stop(5000)["stopped"]
            if not stopped:
                self.fuse.cmd("pause", timeout=10)
        finally:
            for b in self.fuse.cmd("breaks")["breakpoints"]:
                if b["id"] not in had:
                    self.fuse.cmd(f"delete {b['id']}")
        return None if stopped else {"note": "the call did not return within 5 s - paused", **self.regs()}

    def t_load_map(self, map_path):
        self.syms = read_map(map_path)
        self.map_path = os.path.abspath(map_path)
        funcs = sum(1 for v in self.syms.values() if v[1] == "addr")
        return f"{len(self.syms)} symbols ({funcs} addresses) from {map_path}"

    def t_nmi(self):
        self.fuse.cmd("nmi")
        return "NMI (the Spectranet menu)"

    def t_reset(self):
        self.fuse.cmd("reset")
        return "hard reset"

    def t_quit(self):
        try:
            self.fuse.cmd("quit")
        except ToolError:
            pass
        self.fuse.f = None
        return "Fuse is closing"


S = {"type": "string"}
I = {"type": "integer"}
TOOLS = [
    ("status", "Fuse: frames, halted at a breakpoint or running, PC, number of breakpoints.", {}, []),
    ("screen_text", "The screen as text (characters in the ROM font).", {}, []),
    ("screenshot", "The screen as a PNG image (also saved; default build/mcp-shot.png).", {"path": S}, []),
    ("type_text", "Types on the 48K keyboard, one key per character (\\n = ENTER; A-Z with CAPS SHIFT, "
     "symbols with SYMBOL SHIFT). In K mode a letter is a keyword: j = LOAD, so LOAD \"\" is "
     "j then \"\" (two \").", {"text": S}, ["text"]),
    ("press_key", "Keys: a-z 0-9 enter space caps sym, several with + (caps+5 = cursor left). "
     "action: press (held 4 frames), down or up.", {"key": S, "action": S}, ["key"]),
    ("run_frames", "Lets the Spectrum run frames (50 = 1 second).", {"frames": I}, []),
    ("registers", "The Z80 registers (hex) and the function the PC is in.", {}, []),
    ("read_memory", "Memory as the Z80 sees it, as a hex dump. addr: 0x8000, $8000, 32768 or a map "
     "name (main, CONNECT).", {"addr": S, "length": I}, ["addr"]),
    ("chips", "What the ULA's port $FE, the Spectranet's paging and its W5100 hold, with its meaning (JSON), and some of the ROM's system "
     "variables. From a snapshot Fuse writes: nothing is changed.", {}, []),
    ("freeze", "Saves the whole Spectrum in a file: memory, registers, ULA, the picture's position, the Spectranet's paging (not open "
     "connections). It runs or stands still as before.", {"path": {"type": "string", "description": "full path (default: the kit's build/mcp-freeze.szx)"}}, []),
    ("restore", "Brings back what freeze saved, also in a Fuse started later. Breakpoints stay as they are now.",
     {"path": {"type": "string", "description": "full path (default: as freeze)"}}, []),
    ("write_memory", "Writes hex bytes at addr.", {"addr": S, "hex": S}, ["addr", "hex"]),
    ("disassemble", "Z80 code from addr (default: the PC), with map names.", {"addr": S, "count": I}, []),
    ("breakpoint", "Breakpoints (Fuse's debugger). action: add, remove, clear, list; addr stops before the "
     "instruction there, watch (read:ADDR, write:ADDR, access:ADDR; ADDR also FIRST-LAST, up to 16 bytes, or port $FE) after one that reads or writes there; "
     "condition in Fuse's syntax, e.g. A==1.", {"action": S, "addr": S, "condition": S, "watch": S}, ["action"]),
    ("wait_for_stop", "Waits until a breakpoint stops the Z80 (timeout_ms real time); returns the "
     "registers.", {"timeout_ms": I}, []),
    ("continue", "Runs on after a stop.", {}, []),
    ("pause", "Stops the Z80 before its next instruction; returns the registers.", {}, []),
    ("step", "Executes count instructions (stopped first); over: a call, rst, ldir or halt runs to the next "
     "instruction.", {"count": I, "over": {"type": "boolean"}}, []),
    ("load_map", "Reads a z88dk map file (build/samples/nettest.map) for names.", {"map_path": S},
     ["map_path"]),
    ("nmi", "Presses the NMI button: the Spectranet menu.", {}, []),
    ("reset", "Hard reset.", {}, []),
    ("quit", "Closes Fuse (ends make mcp).", {}, []),
]


def serve():
    sess = Session()

    def send(msg):
        sys.stdout.write(json.dumps(msg) + "\n")
        sys.stdout.flush()

    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            req = json.loads(line)
        except ValueError:
            continue
        mid, method, params = req.get("id"), req.get("method"), req.get("params") or {}
        if mid is None:
            continue
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": mid, "result": {
                "protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "zx-spectrum", "version": "0.1"},
                "instructions": "The kit's ZX Spectrum 48K with a Spectranet in Fuse. Start it first "
                "with make mcp in the ZX Spectrum kit (TAP= a tape, loaded by itself). For C names: "
                "load_map build/samples/NAME.map. Breakpoints stop the Z80 until continue or step."}})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": mid, "result": {"tools": [
                {"name": n, "description": d,
                 "inputSchema": {"type": "object", "properties": p, "required": r}}
                for n, d, p, r in TOOLS]}})
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments") or {}
            try:
                res = getattr(sess, "t_" + name)(**args)
                content = res if isinstance(res, list) and res and isinstance(res[0], dict) \
                    and res[0].get("type") == "image" else [{"type": "text", "text": res if isinstance(
                        res, str) else json.dumps(res, indent=1)}]
                send({"jsonrpc": "2.0", "id": mid, "result": {"content": content}})
            except ToolError as e:
                send({"jsonrpc": "2.0", "id": mid, "result": {
                    "content": [{"type": "text", "text": str(e)}], "isError": True}})
            except Exception as e:
                send({"jsonrpc": "2.0", "id": mid, "result": {
                    "content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}})
        elif method == "ping":
            send({"jsonrpc": "2.0", "id": mid, "result": {}})
        else:
            send({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}})


if __name__ == "__main__":
    serve()
