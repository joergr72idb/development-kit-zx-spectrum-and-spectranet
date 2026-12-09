# Development kit for the ZX Spectrum and the Spectranet

C programs for the **ZX Spectrum 48K** that use the network through a **Spectranet** board, and an
emulated Spectrum with a Spectranet to run them on, all on Linux.

![NETTEST in Fuse: a TCP connection from the Spectrum to an echo server](docs/screenshot.png)

| Part | What it is |
|---|---|
| [z88dk](https://github.com/z88dk/z88dk) 2.5 | C compiler (sccz80, classic library), assembler and linker for the Z80; `+zx` makes `.tap` tapes |
| [Spectranet](https://github.com/spectrumero/spectranet) libraries | `libsocket` (BSD-style sockets: `socket`, `connect`, `recv`, `poll_fd`, ...) and `libspectranet` for z88dk |
| [Fuse](https://fuse-emulator.sourceforge.net/) 1.6.0 + libspectrum 1.5.0 | the emulator, with the Spectranet (W5100) emulated on the host's sockets; patched by the kit (below) |
| Spectranet firmware v2.0 | the board's ROM, installed and configured into an emulated flash image by `tools/spectranet-flash.sh` |

There is no FujiNet for the Spectrum. For programs written against fujinet-lib's network calls
(`network_open`, `network_read`, ...) there is the separate layer **fujinet-network-zx-spectrum**, which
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

## Use

```sh
make                                   # the samples -> build/samples/hello.tap, nettest.tap
make run                               # Fuse in a window, 48K + Spectranet, hello.tap loads by itself
make run TAP=/path/to/program.tap      # another tape
make echo                              # a TCP echo server on 127.0.0.1:6800 (for nettest)
make shot TAP=build/samples/nettest.tap FRAMES=500
                                       # no window: run, then the screen -> build/shot.png/.scr/.txt
make shot KEYS='type 10 PRINT 6*7\n'   # type into the Spectrum (tools/zxkeys.py)
```

Your own program: `source env.sh` (PATH, ZCCCFG), then

```sh
zcc +zx -vn -O2 prog.c -lndos -llibsocket -llibspectranet -create-app -o prog    # -> prog.tap
```

`KEYS` is a list of commands separated by `;`: `type TEXT` (`\n` = ENTER), `key K` or `key K+K`
(keys a-z 0-9 enter space caps sym, e.g. `key caps+5`), `down K`/`up K` to hold, `wait FRAMES`, `shot FILE.png`, `scr FILE.scr`, `nmi` (the Spectranet menu),
`reset`. `tools/zx.sh` is the script behind `run` and `shot`.

## The Fuse patch (`tools/fuse-kit.patch`)

- **A script interface** (`FUSE_SCRIPT`): keys, waits, screenshots, NMI and quit, one frame at a
  time, for runs without a window.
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
- Linux only (tested on Debian/Ubuntu with Fuse's GTK 3 interface).
