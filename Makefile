# ZX Spectrum kit: z88dk (sccz80, classic library) for the 48K, the Spectranet's C libraries,
# Fuse with the Spectranet emulated.
#
#   tools/setup-linux.sh                     builds the tools into opt/ (once)
#   make                                     the samples: build/samples/hello.tap, nettest.tap
#   SHOT_MS=ms        how long make shot runs, in milliseconds (the unit every kit understands)
#   make check        is the kit ready? tools, ROMs, system programs: ok / MISSING + the fix
#   make run                                 Fuse in a window, 48K + Spectranet, hello.tap loaded
#   make run TAP=/path/to/program.tap        another tape
#   PROGRAM=/path/to/program.tap             the same as TAP=, for run, shot and mcp - the name every kit understands
#   make shot TAP=build/samples/nettest.tap  no window: FRAMES frames (400) after loading, then
#            KEYS='type 10 PRINT 6*7\n'      KEYS (tools/zxkeys.py), screen -> build/shot.png/.txt
#   make disk PROGRAM=/path/program.tap      the image for a real Spectrum: IMAGE=path (default: beside the
#                                            program, .tap); the .tap is that image already, so it is copied
#   make echo                                a TCP echo server on 127.0.0.1:6800 for nettest
#   make mcp [TAP=...]  Fuse for an AI agent (tools/zx_mcp.py, .mcp.json): keys, screen, memory, breakpoints. MCP_HIDDEN=1: no window
#
# Your program: source env.sh (PATH, ZCCCFG), then
#   zcc +zx -vn prog.c -lndos -llibsocket -llibspectranet -create-app -o prog

Z88DK   := $(CURDIR)/opt/z88dk
export PATH := $(Z88DK)/bin:$(PATH)
export ZCCCFG := $(Z88DK)/lib/config/

ZCC     := zcc +zx -vn -O2
NETLIBS := -lndos -llibsocket -llibspectranet
TAP     ?= build/samples/hello.tap
# PROGRAM=tape: the tape under the name all kits share (TAP= still works and wins)
PROGRAM ?=
ifneq ($(PROGRAM),)
ifeq ($(origin TAP),file)
TAP     := $(PROGRAM)
endif
endif
KEYS    ?=
FRAMES  ?= 400
# SHOT_MS=ms: how long make shot runs, in milliseconds - the unit all kits share; here
# 50 frames per second, counted after the tape has loaded (FRAMES= still works and wins)
SHOT_MS ?=
ifneq ($(SHOT_MS),)
ifneq ($(shell printf '%s' '$(SHOT_MS)' | grep -x '[0-9][0-9]*'),$(SHOT_MS))
$(error SHOT_MS=$(SHOT_MS): a number of milliseconds, e.g. SHOT_MS=5000)
endif
ifeq ($(origin FRAMES),file)
FRAMES := $(shell echo $$(( ($(SHOT_MS) * 50 + 500) / 1000 )))
endif
endif
SAMPLES := hello nettest

.PHONY: all run shot echo mcp clean check disk

all: $(SAMPLES:%=build/samples/%.tap)

build/samples/%.tap: samples/%.c
	@mkdir -p build/samples
	cd build/samples && $(ZCC) ../../$< $(NETLIBS) -create-app -o $* -m

run: $(if $(filter build/samples/%,$(TAP)),$(TAP))
	tools/zx.sh run $(TAP)

shot: $(if $(filter build/samples/%,$(TAP)),$(TAP))
	tools/zx.sh shot $(TAP) '$(KEYS)' $(FRAMES)

MCP_HIDDEN ?=
mcp: $(if $(filter build/samples/%,$(TAP)),$(TAP))
	MCP_HIDDEN=$(MCP_HIDDEN) tools/zx.sh mcp $(TAP)

echo:
	python3 tools/echo.py 6800

# make check: is the kit ready? Every tool, ROM and system program the targets need: ok, MISSING
# (with the command that fixes it) or optional; it fails (make exits non-zero) when something required is missing
check:
	@ok=1; \
	need() { if [ -n "$$1" ] && [ -e "$$1" ]; then printf 'ok        %s\n' "$$2"; else printf 'MISSING   %s - %s\n' "$$2" "$$3"; ok=0; fi; }; \
	cmd()  { if command -v "$$1" >/dev/null 2>&1; then printf 'ok        %s\n' "$$1"; else printf 'MISSING   %s - %s\n' "$$1" "$$2"; ok=0; fi; }; \
	may()  { if [ -e "$$1" ]; then printf 'ok        %s\n' "$$2"; else printf 'optional  %s - %s\n' "$$2" "$$3"; fi; }; \
	need '$(Z88DK)/bin/zcc' 'z88dk' 'rm -rf opt/z88dk && tools/setup-linux.sh'; \
	need '$(Z88DK)/lib/clibs/libspectranet.lib' 'Spectranet C libraries' 'rm -rf opt/z88dk && tools/setup-linux.sh'; \
	need '$(CURDIR)/opt/fuse/bin/fuse' 'Fuse (window)' 'rm -rf opt/fuse && tools/setup-linux.sh'; \
	need '$(CURDIR)/opt/fuse-null/bin/fuse' 'Fuse (no window)' 'rm -rf opt/fuse-null && tools/setup-linux.sh'; \
	need '$(CURDIR)/opt/spectranet/flash.bin' 'Spectranet firmware' 'rm -rf opt/spectranet && tools/setup-linux.sh'; \
	cmd 'python3' 'sudo apt install python3'; \
	if [ $$ok = 1 ]; then echo "the kit is ready"; else echo "the kit is NOT ready: see MISSING above"; exit 1; fi

clean:
	rm -rf build/samples build/shot.*

# make disk: for the 48K the loadable image IS the tape file - a real tape (played from a phone or
# a TZXduino), a divMMC/esxDOS card, or the Spectranet's TNFS all take the .tap as it is. So disk
# only copies it, to give every kit the same target; there is no disk format on a 48K.
IMAGE   ?= $(basename $(PROGRAM)).tap
disk:
	@[ -f '$(PROGRAM)' ] || { echo "make disk: PROGRAM=file is missing or does not exist"; exit 2; }
	@[ '$(suffix $(PROGRAM))' = .tap ] || { echo "make disk: the Spectrum's image is the .tap (zcc ... -create-app)"; exit 2; }
	@mkdir -p '$(dir $(IMAGE))'
	@[ '$(abspath $(PROGRAM))' = '$(abspath $(IMAGE))' ] || cp '$(PROGRAM)' '$(IMAGE)'
	@echo "disk image: $(IMAGE) (the tape file itself)"
