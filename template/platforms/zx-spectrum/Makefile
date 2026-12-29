# @NAME@ - ZX Spectrum 48K (z88dk), made with `make new` of development-kit-zx-spectrum-and-spectranet.
#
#   make           @NAME@.tap: the C files in ../../core/ together with platform.c
#   make run       the kit's Fuse with the tape (LOAD "")
#   make shot      a run without a window in the kit: build/shot.png + build/shot.txt
#                  (SHOT_MS=6000 after the tape has loaded, KEYS='wait 2000ms; type AB; key ENTER')
#   make disk      the same: for the 48K the tape file is the image (the kit's make disk copies it)
#   make program   prints the program's path (for tools)
#   make clean
#
# The kit is looked for in ../../devkits/ and next to the project folder; or make DEV=/path/to/kit.

KIT     := development-kit-zx-spectrum-and-spectranet
NAME    := @NAME@
TOP     := $(abspath ../..)
DEV     ?= $(firstword $(wildcard $(TOP)/devkits/$(KIT) $(abspath $(TOP)/../$(KIT))))
ifeq ($(DEV),)
$(error the ZX Spectrum kit $(KIT) is neither in $(TOP)/devkits/ nor next to $(TOP): make DEV=/path/to/kit)
endif
# zcc by its full path: Apple's make 3.81 runs a plain command with the PATH make started with
export PATH := $(DEV)/opt/z88dk/bin:$(PATH)
export ZCCCFG := $(DEV)/opt/z88dk/lib/config/
SHOT_MS ?= 6000
KEYS    ?=

# -Cc-gcline -Ca-debug: which C line is where, for the Retro Workbench's inspector; the program is the same without them
ZCC     := $(DEV)/opt/z88dk/bin/zcc +zx -vn -O2 -Cc-gcline -Ca-debug -I$(CURDIR) -I$(abspath ../../core)
# text through the ROM's print routine (32 columns, the ROM font), see platform.c
ROMTEXT := -pragma-redirect:fputc_cons=fputc_cons_rom_rst
# the network, when a C file in core/ includes rp_net.h
include ../../core/rp_net.mk
ifneq ($(NETWORK),)
FNZX    ?= $(firstword $(wildcard $(TOP)/devkits/fujinet-network-zx-spectrum $(abspath $(TOP)/../fujinet-network-zx-spectrum)))
ifeq ($(FNZX),)
$(error rp_net.h needs fujinet-network-zx-spectrum in $(TOP)/devkits/ or next to $(TOP): git clone https://github.com/joergr72idb/fujinet-network-zx-spectrum)
endif
ZCC     += -DRP_NET -I$(FNZX)/include
NET     := build/fujinet-network.o
NETLIB  := -llibsocket -llibspectranet
endif
CORE    := $(wildcard ../../core/*.c)
HDRS    := $(wildcard ../../core/*.h) platform.h build/network
OBJS    := $(patsubst ../../core/%.c,build/core_%.o,$(CORE)) build/platform.o $(NET)
PROG    := $(NAME).tap

.PHONY: all run shot disk program clean
all: $(PROG)

build:
	mkdir -p $@
build/fujinet-network.o: $(FNZX)/src/fujinet-network.c | build
	$(ZCC) -c -o $@ $<
build/core_%.o: ../../core/%.c $(HDRS) | build
	$(ZCC) -c -o $@ $<
build/platform.o: platform.c $(HDRS) | build
	$(ZCC) -c -o $@ $<

$(PROG): $(OBJS)
	cd build && $(ZCC) $(notdir $(OBJS)) -lndos $(NETLIB) $(ROMTEXT) -create-app -o $(NAME) -m
	@python3 -I $(DEV)/tools/clines.py z88dk build/$(NAME).lines build/$(NAME).map || true
	cp build/$(NAME).tap $@

run: $(PROG)
	$(MAKE) -C $(DEV) run PROGRAM=$(CURDIR)/$(PROG)

shot: $(PROG)
	$(MAKE) -C $(DEV) shot PROGRAM=$(CURDIR)/$(PROG) SHOT_MS=$(SHOT_MS) KEYS='$(KEYS)'
	mkdir -p build && cp $(DEV)/build/shot.png $(DEV)/build/shot.txt build/

disk: $(PROG)

program:
	@echo $(CURDIR)/$(PROG)

clean:
	rm -rf build $(PROG)
