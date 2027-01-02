# Development kit for the ZX Spectrum and the Spectranet

> **Made with AI:** most of this project was built together with Claude, Anthropic's AI assistant:
> much of the code, the documentation and the texts. The idea, the testing and the decisions about
> what goes in are mine. If you'd rather not spend your time on AI-assisted work, that's completely
> fine - thanks for stopping by!

C programs for the **ZX Spectrum 48K** that use the network through a **Spectranet** board, and an
emulated Spectrum with a Spectranet to run them on, on Linux or macOS.

![NETTEST in Fuse: a TCP connection from the Spectrum to an echo server](docs/screenshot.png)

**Vibe coded:** this kit - the setup script, Makefile, tools, samples and docs - was generated with
[Claude Code](https://claude.com/claude-code), Anthropic's AI coding assistant, from prompts; every commit
carries a `Co-Authored-By: Claude` line. The tools it builds are other people's work (see below).

| Part | What it is |
|---|---|
| [z88dk](https://github.com/z88dk/z88dk) 2.5 | C compiler (sccz80, classic library), assembler and linker for the Z80; `+zx` makes `.tap` tapes |
| [Spectranet](https://github.com/spectrumero/spectranet) libraries | `libsocket` (BSD-style sockets: `socket`, `connect`, `recv`, `poll_fd`, ...) and `libspectranet` for z88dk |
| [Fuse](https://fuse-emulator.sourceforge.net/) 1.6.0 + libspectrum 1.5.0 | the emulator, with the Spectranet (W5100) emulated on the host's sockets; patched by the kit (below) |
| [Spectranet firmware](https://github.com/spectrumero/spectranet/releases/tag/v2.0) v2.0 | the board's ROM, installed and configured into an emulated flash image by `tools/spectranet-flash.sh` |

There is no FujiNet for the Spectrum. For programs written against fujinet-lib's network calls
(`network_open`, `network_read`, ...) there is the separate layer
[**fujinet-network-zx-spectrum**](https://github.com/joergr72idb/fujinet-network-zx-spectrum) (unofficial), which
offers them on top of the Spectranet's sockets (like fujinet-network-cpc on the CPC's M4 board).

## Setup (Debian/Ubuntu)

```sh
tools/setup-linux.sh
```

The script first checks the system packages and, if some are missing, prints the `sudo apt install`
line to run yourself (Perl modules for z88dk's build, GTK 3 / SDL 2 / libpng / zlib / bzip2 / GLib
headers for Fuse). Then it builds everything from source at pinned versions into `opt/` (sources
in `src/`, logs in `build/logs/`), downloads the Spectranet firmware installer, installs it in Fuse
and configures the network (IP, netmask, gateway, DNS from the host's default route; `ZX_IP`,
`ZX_GW`, `ZX_DNS` override them). Fuse has no DHCP for the Spectranet, so the address is fixed.

### macOS

```sh
tools/setup-macos.sh
```

The same builds with Homebrew (Apple Silicon, macOS 27, tested 2026-12-26): the script installs GTK 3,
SDL 2, libpng, bzip2, GLib, gmp and cpanminus itself, and puts z88dk's Perl modules into `src/perl5`
(no change to the system Perl). The host's address comes from `route` and `ipconfig` instead of `ip`.
Fuse's window is the GTK 3 one, as on Linux. Tested: `make`, `make shot`, the Spectranet boot screen.

## Use

```sh
make                                   # the samples -> build/samples/hello.tap, nettest.tap
make run                               # Fuse in a window, 48K + Spectranet, hello.tap loads by itself
make run TAP=/path/to/program.tap      # another tape
make echo                              # a TCP echo server on 127.0.0.1:6800 (for nettest)
make shot TAP=build/samples/nettest.tap FRAMES=500
                                       # no window: run, then the screen -> build/shot.png/.scr/.txt
make shot KEYS='type 10 PRINT 6*7\n'   # type into the Spectrum (tools/zxkeys.py)
make mcp TAP=build/samples/nettest.tap # Fuse for an AI agent (see "Debugging with an AI agent")
make shot PROGRAM=/path/to/program.tap # PROGRAM= = TAP=, the name all kits share
```

`PROGRAM=file` names the program for `run`, `shot` and `mcp` the same way in every kit, for scripts
and tools that drive several kits; here it is the same as `TAP=` (if both are given, `TAP=` wins). Use an absolute path when the program is not in the kit folder (`make -C` changes into the kit first).

`make check` tells whether the kit is ready: every tool, ROM and system program the targets need,
as `ok`, `MISSING` (with the command that fixes it) or `optional`. It fails (make exits non-zero) when
something required is missing, so scripts and tools can test a kit before they use it.

`make versions` lists what the kit has really built on this computer, one `name: version` line
per part: the kit's own commit, every source checkout in `src/` with its tag or commit
(`(patched)` where the kit applies a patch), versions in download names, tools from the system's
packages. The setup builds pinned versions only; paste this list into a bug report.

Tags (`v1.0`, `v1.1`, ...) mark tested sets: the kit with exactly the tool versions its setup
pins, checked with `make check` and a shot. `git checkout v1.0` gives the kit as it was tested;
the tag's message lists the versions (`git show v1.0`). `main` may be newer and not tested yet.

`SHOT_MS=ms` sets how long `make shot` runs, in milliseconds, the same way in every kit (for scripts
and tools that drive several kits). Here it becomes emulated frames after the tape has loaded: 50 per second, then `KEYS`. Each kit keeps its own
starting point, and `KEYS` keep their own syntax and units.

Your own program: `source env.sh` (PATH, ZCCCFG), then

```sh
zcc +zx -vn -O2 prog.c -lndos -llibsocket -llibspectranet -create-app -o prog    # -> prog.tap
```

Add `-m` for a map file (`prog.map`, the names for the debugger); the tape stays the same.
`make` writes `build/samples/NAME.map` for the samples.

`KEYS` is a list of commands separated by `;`: `type TEXT` (`\n` = ENTER), `key K` or `key K+K`
(keys a-z 0-9 enter space caps sym, e.g. `key caps+5`), `down K`/`up K` to hold, `wait FRAMES`, `shot FILE.png`, `scr FILE.scr`, `nmi` (the Spectranet menu),
`reset`. The key script core every kit understands works too: `wait Nms` (milliseconds; a bare
`wait N` stays frames), `key NAME` (RETURN ENTER SPACE, ESC = BREAK, UP DOWN LEFT RIGHT = the cursor
keys CAPS SHIFT + 7 6 5 8), `joy DIR` (a cursor joystick: keys 5 6 7 8, fire 0). `tools/zx.sh` is the script behind `run` and `shot`.

## The Fuse patch (`tools/fuse-kit.patch`)

- **A script interface** (`FUSE_SCRIPT`): keys, waits, screenshots, NMI and quit, one frame at a
  time, for runs without a window.
- **A control socket** (`FUSE_CONTROL`, a UNIX socket, owner-only, one client): the same commands
  interactively, plus registers, memory, Fuse's disassembler, breakpoints (Fuse's own debugger,
  with conditions), pause, step and continue, each answered with a line of JSON. A breakpoint stops
  the Z80 there instead of opening Fuse's debugger window. When the client goes, its breakpoints are
  removed and a stopped Spectrum runs on. The command list is at the top of the patch.
- **The Spectranet flash from a file** (`FUSE_SPECTRANET_FLASH`): Fuse starts with the installed
  and configured firmware, and the user's `~/.fuserc` is not touched (`HOME=build/fuse-home`).
- **Three W5100 fixes**, found with fujinet-network-zx-spectrum's tests (2026-12-08/09):
  - when the other side closed the connection, data still in the receive buffer was cut off after
    the first `recv` (the RECV command was ignored in CLOSE_WAIT);
  - a connection to a listening socket did not set the CON interrupt or the peer's address, so
    `poll_fd` never reported a new client to a server on the Spectrum.
  - a DISCON right after a SEND (the Spectranet's `close()` after a `send()`) disconnected before
    Fuse's I/O thread had sent the data, so the last write could be lost; like a real W5100, DISCON
    now waits until the data is out (2026-12-09: fujinet-network-zx-spectrum's `make test` lost
    its final `DONE` line in 4 of 4 runs before, 14 of 14 runs passed after).

## Debugging with an AI agent (MCP)

`tools/zx_mcp.py` is an [MCP](https://modelcontextprotocol.io) server (stdio, Python standard
library only) that lets an AI agent such as Claude Code drive the running Spectrum and debug a
program in it, through Fuse's control socket (`build/fuse.sock`, the kit's Fuse patch).

```sh
make echo                                    # in another terminal, for nettest
make mcp TAP=build/samples/nettest.tap       # Fuse in a window; MCP_HIDDEN=1: no window
```

The kit's `.mcp.json` registers the server as `zx-spectrum` for Claude Code started in this
folder (it asks once whether to use it). Fuse has to be running (`make mcp`) before the agent uses
the tools.

| Tools | |
|---|---|
| `screen_text`, `screenshot`, `type_text`, `press_key`, `run_frames`, `nmi`, `reset`, `quit` | the Spectrum as a user sees it (`nmi`: the Spectranet menu) |
| `registers`, `read_memory`, `write_memory`, `disassemble` | addresses as `0x8000`, `$8000`, `32768` or a map name |
| `chips` | what the ULA's port `$FE` got last (border, speaker, MIC), the Spectranet's paging, its W5100 (MAC, IP) and some system variables, with their meaning, as JSON, from a snapshot Fuse writes. `watch` = `write:port $FE` stops at a write to the port |
| `freeze`, `restore` | the whole Spectrum into a file and back (Fuse's own `.szx` snapshot), running or stopped, also in a Fuse started later; not in it: open network connections. A Fuse built before `v1.13` has to be built again: `tools/setup-linux.sh` (macOS: `tools/setup-macos.sh`) does it |
| `breakpoint`, `wait_for_stop`, `continue`, `pause`, `step` | execute breakpoints, with conditions in Fuse's syntax (`A==1`); `watch`: `write:ADDR`, `read:ADDR`, `access:ADDR` stop when memory is written or read; `step` with `over`: a call as one step |
| `load_map`, `status` | names from z88dk's map (`build/samples/NAME.map`) |

A z88dk program sits where it was linked, so the map's addresses are the real ones. The map also
names the Spectranet's ROM entry points (`SOCKET`, `CONNECT`, `SEND`, `RECV`, ... from 3E00h):
a breakpoint there catches every socket call, whichever library makes it.

A session that stops nettest in `main` and at the Spectranet's `CONNECT` (tested 2026-12-09 on
Debian 13, with and without a window):

| Tool call | Answer |
|---|---|
| `load_map` map_path=`build/samples/nettest.map` | 1177 symbols |
| `breakpoint` add `main`, add `CONNECT` | 83E7 `_main`, 3E0F `CONNECT` |
| `press_key` `t`, `caps+sym`, `l`, `type_text` `32768\n` | `RANDOMIZE USR 32768` (K mode, then extended mode for USR): nettest starts again |
| `wait_for_stop` | at `_main` |
| `continue`, `wait_for_stop` | at `CONNECT`; DE = 8F36 |
| `read_memory` addr=`0x8F36` | `7f 00 00 01`: 127.0.0.1, the echo server |
| `disassemble`, `step` count=2 | the Spectranet's jump table (`JP 05A5`), then into its ROM |
| `breakpoint` clear, `continue`, `run_frames` 150, `screenshot` | nettest's PASS |

A frame command (`press_key`, `run_frames`) that a breakpoint interrupts answers at once with
`stopped`; a held key is released when the Spectrum runs again.

## Notes on z88dk 2.5

- `-I` takes the path without a space (`-I$(DIR)`), unlike gcc.
- The classic library is the default; `-clib=classic` is rejected.
- `printf` uses a 64-column font. `outp`/`inp` are in `<stdlib.h>`.
- sccz80 scaled `f(...) + b` by 2 where `f` returns `unsigned char *` (2026-12-08): add the offset
  inside the function, or through a variable.

## Limitations

- **Emulator only so far**: no program of the kit has run on a real Spectranet yet.
- **48K only** in the scripts (`--machine 48`); the 128 models are not set up.
- **The Spectranet's own BASIC extensions and TNFS** are in the firmware but not used by the kit.
- Tested on Debian/Ubuntu and macOS (Apple Silicon), with Fuse's GTK 3 interface.

## A new project: `make new`

```sh
make new DIR=../my-game              # NAME=mygame for the program (default: the folder's name)
cd ../my-game/platforms/zx-spectrum && make run
```

writes a small C project that builds, runs and shoots at once:

- `my-game/core/` - the program (`main.c`: says hello, counts keys until RETURN) and
  `retro_platform.h`, the calls it may use: `rp_init`, `rp_clear`, `rp_print`, `rp_text`
  (text at a fixed place), `rp_clock` (a clock, `RP_HZ` counts a second), `rp_key`, `rp_wait_key`,
  `rp_stick` and `rp_fire` (joystick: Kempston, or the keys 5 6 7 8 and 0), `rp_exit`,
  and for games `rp_colour` (six colours), `rp_shape` (own characters) and `rp_tone` (sound).
  Here: sound in short bursts from the loudspeaker.
  The rules for portable C on all the kits' compilers are in that file.
- `my-game/platforms/zx-spectrum/` - this machine's layer (`platform.c`, `platform.h`) and a `Makefile` with
  `make`, `make run`, `make shot`, `make disk`, `make clean` and `make program` (prints the program's path).

**The network** is there when a C file in `core/` says `#include "rp_net.h"`: `rp_net_get(host, path, answer, size)` fetches a
text from a web server; `rp_net_open`, `rp_net_send`, `rp_net_read` and `rp_net_close` are one TCP connection for a protocol
of your own. The same calls work on all nine machines; the rules are in `core/rp_net.h`. Without that line the
program stays as small as before. Here it uses the Spectranet with [fujinet-network-zx-spectrum](https://github.com/joergr72idb/fujinet-network-zx-spectrum), which the setup fetches into `opt/`. A clone of your own next to the project or in its `devkits/` comes first.
Plain HTTP only. The network code is GPL-3, so a program that you pass on with it has to be GPL-3 too.

`core/` is the same in every kit with `make new`. Run `make new DIR=../my-game` in another kit (e.g.
`development-kit-ql-and-fujinet`) and `platforms/ql/` joins the project around the same core; files
already in `core/` are kept (only a `retro_platform.h` from an older kit that you did not change is
brought up to date, because the new machine needs its new calls). The project's Makefiles find the kit in `my-game/devkits/` or next to
the project folder; from anywhere else: `make DEV=/path/to/this/kit`.

Text goes through the ROM's print routine (32 columns, the ROM font, so that `make shot`'s
`shot.txt` reads it): the Makefile points z88dk's console at it. Keys come from the ROM's keyboard
routine: the cursor keys are CAPS SHIFT + 5-8, DELETE is CAPS SHIFT + 0, and EDIT (CAPS SHIFT + 1)
stands in for ESC (BREAK reaches a program as a plain space).

`build/NAME.lines` (since 2026-12-29) says which C line every address of the program belongs to: the Retro Workbench's
inspector shows the line and takes `main.c:24` as a breakpoint. `tools/clines.py` writes it at every build, from z88dk's `-Cc-gcline -Ca-debug`;
the program itself is the same without it.

## Disk images: `make disk`

```sh
make disk PROGRAM=/path/to/game.tap                # -> /path/to/game.tap     # IMAGE=path: somewhere else
```

On a 48K the loadable image is the tape file itself: a real tape (played from a phone), a divMMC card or the Spectranet's TNFS all take the `.tap` as it is. So `make disk` only copies it, to give every kit the same target.
The Retro Workbench runs it after every good build when the project file says `"disk": true`.

## The kit for tools: `retrokit.json`

`retrokit.json` describes this kit for scripts and tools that drive several kits the same way
(format version 0.1): the machine and its screen, the languages and network library, the setup
script and its parts, the program formats and how a program is given (`PROGRAM=`), the commands
(`make check`, `make`, `make run`, `make shot`, `make mcp`, `make stop`), what a shot writes and how
long it runs (`SHOT_MS=`), the key script commands (with the core `wait Nms`, `type`, `key`, `joy`
that every kit understands), the MCP server and the ports. In a command, `{file}`, `{ms}` and
`{keys}` stand for the values a tool fills in. Every kit of the family has one in its top folder.

## The other kits

The same kind of kit - toolchain, emulator, headless `make shot` and an MCP server for AI agents - for other machines:

| Kit | Built on |
|---|---|
| [Atari 8-bit (XL/XE) and FujiNet](https://github.com/joergr72idb/development-kit-atari-xl-and-fujinet) | cc65, fujinet-lib, FastBasic, atari800 |
| [Commodore 64 and FujiNet](https://github.com/joergr72idb/development-kit-c64-and-fujinet) | cc65, fujinet-lib, VICE with FujiNet |
| [Amstrad CPC and the M4 board](https://github.com/joergr72idb/development-kit-cpc-and-m4) | SDCC, RASM, CPCSyntaxError with M4 |
| [Apple II and FujiNet](https://github.com/joergr72idb/development-kit-apple2-and-fujinet) | cc65, fujinet-lib, FujiNet Go Apple II |
| [Atari ST and STinG](https://github.com/joergr72idb/development-kit-atari-st-and-sting) | GCC (m68k-atari-mintelf), Hatari, EmuTOS |
| [IBM PC/AT and FujiNet](https://github.com/joergr72idb/development-kit-pc-and-fujinet) | Open Watcom, fujinet-lib, 86Box |
| [Sinclair QL (FujiNet planned)](https://github.com/joergr72idb/development-kit-ql-and-fujinet) | C68, GNU as, sQLux |

## Built on the work of others

This kit is only glue: a setup script that downloads and builds other people's software at fixed
versions, plus a Makefile and settings that wire it together; the additions are the scripts, the
MCP server and the Fuse patch. **A warm thank you to all their maintainers and contributors!**

- [z88dk](https://github.com/z88dk/z88dk) - the Z80 C compiler, assembler and libraries (Clarified
  Artistic License)
- [Spectranet](https://github.com/spectrumero/spectranet) by Dylan Smith - the network board, its
  firmware and its C libraries (MIT)
- [Fuse](https://fuse-emulator.sourceforge.net/) and libspectrum by Philip Kendall and the Fuse team -
  the emulator, with the Spectranet emulated (GPL-2.0)
- the Spectrum ROMs come with Fuse; Amstrad allows them to be distributed with emulators

**Underneath:** Debian/Ubuntu packages, [GTK](https://www.gtk.org/), [SDL](https://github.com/libsdl-org/SDL),
[libpng](http://www.libpng.org/), [zlib](https://zlib.net/), [GNU Bison](https://www.gnu.org/software/bison/),
[Flex](https://github.com/westes/flex) and [Perl](https://www.perl.org/).

## Build your own reference library

The manuals of the time - programmer's references, technical guides, ROM listings, the
datasheets of the chips - are the best source for registers, addresses, timings and ROM or
operating system calls: better than memory, and much better than an AI's guess. This repository
cannot ship them, because most are still under copyright. **Everyone has to build their own
library.** Many ZX Spectrum books and manuals are scanned on the Internet Archive
([archive.org](https://archive.org)); check the rights for each one before you download it.

Keep the PDFs next to the repositories, outside git, for example `../reference/<machine>/`, with a
text version of each (OCR, e.g. `ocrmypdf` and `pdftotext`) so that `grep` finds a register in
seconds. This repository's `CLAUDE.md` tells an AI agent to search that folder before it states a
hardware fact, and to name book and page; without the folder it says so instead of guessing.

## Licence

The kit's own files (scripts, samples, Makefile, MCP server): MIT, see [LICENSE](LICENSE). Each part
it builds keeps its own licence. `tools/fuse-kit.patch` changes Fuse and is under Fuse's licence
(GPL-2.0).
