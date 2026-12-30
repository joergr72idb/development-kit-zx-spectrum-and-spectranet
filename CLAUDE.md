# CLAUDE.md - Development kit for the ZX Spectrum and Spectranet

Toolchain only - real programs live in their own project folders and point to this kit
(e.g. quest-of-the-four/clients/zx, fujinet-network-zx-spectrum).

- `tools/setup-linux.sh` builds z88dk, the Spectranet libraries and Fuse 1.6.0 (gtk + null UI) into
  `opt/`. It rebuilds Fuse only when opt/fuse or opt/fuse-null is missing: after a change to
  tools/fuse-kit.patch run `rm -rf opt/fuse opt/fuse-null && tools/setup-linux.sh`.
- macOS (2026-12-26): `tools/setup-macos.sh` = setup-linux.sh with Homebrew instead of apt, Perl modules
  via cpanm into src/perl5 (PERL5LIB), CPATH/LIBRARY_PATH = brew prefix for z88dk (appmake needs gmp.h).
  z88dk's tarball ships lib/clibs/zx_clib.lib, so the mac script also checks bin/z88dk-z80asm (a failed
  build otherwise looks finished). spectranet-flash.sh: `route -n get default` + `ipconfig getifaddr`
  when there is no `ip`. The firmware install timed out once while GCC used all cores; alone it takes ~75 s.
- Patch work: unpack src/dl/fuse-1.6.0.tar.gz twice (a, b), apply the patch to b, edit, then
  `diff -ruN a b`, strip the timestamps and `diff -ruN` lines.
- W5100 fixes in the patch (all found with fujinet-network-zx-spectrum's `make test`): RECV in
  CLOSE_WAIT, CON interrupt on accept, DISCON waits for pending SEND data (the Spectranet's close
  is DISCON, wait for its interrupt, CLOSE - Fuse closed the host socket before its I/O thread
  had sent the last write).
- **MCP (2026-12-09):** tools/zx_mcp.py (stdio, stdlib only, `.mcp.json` name `zx-spectrum`),
  `make mcp` (= zx.sh mcp; MCP_HIDDEN=1 uses fuse-null). It talks to the patch's FUSE_CONTROL unix
  socket (build/fuse.sock, 0600, one client, one JSON line per command). Breakpoints are Fuse's own
  debugger: debugger_trap() calls kit_control_halt(), which keeps polling the socket and
  ui_event() while stopped (no debugger window). A frame command interrupted by a breakpoint must
  answer `stopped` from the halt loop - otherwise client and Fuse deadlock. When the client goes,
  all breakpoints are removed and the Z80 runs on.
- `make` builds the samples with `-m` (build/samples/NAME.map); the tape is byte-identical. The
  map also has the Spectranet ROM entry points as constants (SOCKET 3E00, CONNECT 3E0F, SEND 3E12,
  RECV 3E15). zx_mcp prefers real names over `__` section markers at the same address.
- Key script core (2026-12-17, same in all 8 kits): tools/zxkeys.py maps `wait Nms` (x50/1000 frames), key names
  (ESC = caps+space BREAK, cursor = caps+7/6/5/8) and `joy` (cursor joystick 5 6 7 8, fire 0) to Fuse script lines.
- 48K BASIC is keyword-based: `RANDOMIZE USR 32768` = keys t, caps+sym, l, then `32768\n`
  (nettest's main is reached via CRT_ORG_CODE 8000h).
- shot.txt (2026-12-17): zx.sh also writes build/shot.sna (the patch's `snap`); scr2txt.py --sna adds the font CHARS
  (23606, address - 256) points to, then a 6-pixel pass at any x for 40-42 column text (ROM glyphs squeezed: columns
  3+4 merged, first or last dropped) on rows the 8-pixel pass could not read. Unmatched = `#` (was `?`). Tested:
  Quest's ZX status lines (6-pixel font from the ROM's) read in full; ROM-font BASIC unchanged. 2026-12-24: z88dk's
  64-column console font (the hello sample's lines) reads too: zx.sh passes `--font4` with
  opt/z88dk/libsrc/font/font_4x8/font_4x8_default.bin (glyph in the low 4 bits), matched on the 64-column grid on
  rows the 8-pixel pass could not read; the other font_4x8 files do not match the hello screen.
- `breakpoint` watch `write:ADDR` (2026-12-29) = the form of the Atari XL and C64 kits, for the workbench's inspector: Fuse's `break write ADDR`, through the
  socket's `break ... if`. The socket's list leaves watches out (and keeps their comma), so zx_mcp.py keeps their ids itself.
- `chips` (2026-12-30): tools/zx_chips.py, from the .szx the patch's `snap` command writes (build/mcp-chips.szx, blocks SPCR and SNET). `breakpoint` watch
  `write:port $FE` = Fuse's `break port write`; for the ULA only the low byte counts. No `set_register`: the patch's socket has no command for it, and Fuse's
  own `set` cannot be reached through `break`. Test: the workbench's `RWB_INSPECT=chips_zx tools/itest.sh`.
- `freeze`/`restore` (2026-12-30): `snap` and the patch's `load FILE.szx` (snapshot_read, also while halted). zx_mcp.py checks the blocks of the .szx first and asks `load` without
  a file whether this Fuse knows it. The setups look for the text `load FILE.szx` in the binaries and rebuild an older Fuse (`kit_fuse`): change that text with the next change of the patch. A watch's stop names the instruction (`last_instruction`): Fuse stops behind it, so the ones that end at the pc are tried with
  the registers as they are. Test: the workbench's `RWB_INSPECT=investigate_zx` and `freeze_zx tools/itest.sh`.
- `retrokit.json` (2026-12-17) describes the kit for tools that drive several kits (format 0.1, see README):
  keep it in step when targets, variables, ports, outputs, key commands or the MCP server change.
- `make new` (2026-12-22): `template/core/` is a copy of the Retro Workbench's `template/core/` (its `tools/sync-template.sh` writes it, its unit test checks it): change it there, not here. `template/platforms/*/` is this kit's own.
- `make new` layer, colours/own characters/sound (2026-12-28, from the example game Solder Bugs): `rp_colour`,
  `rp_shape`, `rp_tone`. Test: the workbench's `platform/test/show.c` (and `layer.c`) as core/main.c.

- `make new` network (2026-12-29): `core/rp_net.h/.c/.mk`; `rp_net.mk` sets NETWORK when a core file includes rp_net.h and rewrites `build/network` when that changes. Test: the workbench's `platform/test/net.c` as core/main.c with `net_server.py`.
- zx_mcp.py `step` over (2026-12-29): Fuse has none on the socket; a temporary breakpoint behind call, rst, ldir and halt.

## Reference library (local, never in git)

- Before stating registers, addresses, timings or ROM/BIOS/OS calls, search the private reference
  library first: `cd ../reference && _tools/find.sh PATTERN zx-spectrum` (ROM disassembly, ULA book; Z80: `cpu`). Name the source with book
  and PDF page (e.g. "Programmierlexikon für den Atari ST p.90"). The text is OCR: check hex values
  and tables on the PDF page itself. If the library is missing (another computer) or has nothing,
  say so instead of guessing.
