# ZX Spectrum kit: z88dk (sccz80, classic library) for the 48K, the Spectranet's C libraries,
# Fuse with the Spectranet emulated.
#
#   tools/setup-linux.sh                     builds the tools into opt/ (once)
#   make                                     the samples: build/samples/hello.tap, nettest.tap
#   make run                                 Fuse in a window, 48K + Spectranet, hello.tap loaded
#   make run TAP=/path/to/program.tap        another tape
#   PROGRAM=/path/to/program.tap             the same as TAP=, for run, shot and mcp - the name every kit understands
#   make shot TAP=build/samples/nettest.tap  no window: FRAMES frames (400) after loading, then
#            KEYS='type 10 PRINT 6*7\n'      KEYS (tools/zxkeys.py), screen -> build/shot.png/.txt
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
SAMPLES := hello nettest

.PHONY: all run shot echo mcp clean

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

clean:
	rm -rf build/samples build/shot.*
