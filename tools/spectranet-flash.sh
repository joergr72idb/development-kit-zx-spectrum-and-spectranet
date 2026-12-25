#!/bin/bash
# spectranet-flash.sh INSTALLER.tap FLASH.bin - install the Spectranet firmware in Fuse and set up
# the network, without a window. The result is the 128 KB flash image; Fuse loads it at every start
# (FUSE_SPECTRANET_FLASH, tools/fuse-kit.patch).
#
# The steps of Fuse's manual (SPECTRANET EMULATION), as a key script:
#   1. Spectranet on, paging jumper "disable": CLEAR 26999 / LOAD "" CODE / RANDOMIZE USR 27000
#   2. Jumper back, reset, NMI menu [A]: no DHCP (Fuse can't), IP, netmask, gateway, DNS, hostname
# Fuse's Spectranet uses the host's sockets, so the addresses are the host's own (from `ip`);
# ZX_IP=, ZX_GW=, ZX_DNS= override them.
set -euo pipefail

KIT=$(cd "$(dirname "$0")/.." && pwd)
TAP=$1; OUT=$2
FUSE=$KIT/opt/fuse-null/bin/fuse
WORK=$KIT/build/spectranet-flash
mkdir -p "$WORK" "$KIT/build/fuse-home" "$(dirname "$OUT")"

if command -v ip >/dev/null; then
    route=$(ip -4 route show default 2>/dev/null | head -1)
    GW=${ZX_GW:-$(awk '{for(i=1;i<NF;i++) if($i=="via") print $(i+1)}' <<<"$route")}
    IP=${ZX_IP:-$(awk '{for(i=1;i<NF;i++) if($i=="src") print $(i+1)}' <<<"$route")}
else    # macOS: no ip(8) - route(8) names the gateway and interface, ipconfig its address
    route=$(route -n get default 2>/dev/null || true)
    GW=${ZX_GW:-$(awk '$1=="gateway:" {print $2}' <<<"$route")}
    IP=${ZX_IP:-$(ipconfig getifaddr "$(awk '$1=="interface:" {print $2}' <<<"$route")" 2>/dev/null || true)}
fi
DNS=${ZX_DNS:-$GW}
: "${IP:=127.0.0.1}" "${GW:=127.0.0.1}" "${DNS:=127.0.0.1}"
echo "Spectranet: IP $IP, gateway $GW, DNS $DNS"

fuse() {    # fuse SCRIPT-TEXT [fuse options]: run the windowless Fuse with a zxkeys.py script
    local keys=$1; shift
    python3 -I "$KIT/tools/zxkeys.py" "$keys" > "$WORK/script.txt"
    HOME=$KIT/build/fuse-home FUSE_SCRIPT=$WORK/script.txt timeout 300 \
        "$FUSE" --machine 48 --no-sound --spectranet "$@" > "$WORK/fuse.log" 2>&1
}

# 1. the installer: CLEAR (x) 26999, LOAD (j) "" CODE (E mode, i), RANDOMIZE (t) USR (E mode, l) 27000
fuse "wait 150; key x; type 26999\n; wait 25; key j; type \"\"; key caps+sym; key i; enter; wait 300;
      key t; key caps+sym; key l; type 27000\n; wait 1500; scr $WORK/install.scr; flash $WORK/installed.bin; quit" \
     --spectranet-disable --no-auto-load --traps --tape "$TAP"
# (the installer prints in its own font: its result is checked on the boot screen below - with
# the newer R1002 installer Fuse stops after 4 lines with "Write failed")

# 2. the network settings in the NMI menu, saved with [I]; a reset shows the IP on the boot screen
FUSE_SPECTRANET_FLASH=$WORK/installed.bin \
fuse "wait 250; nmi; wait 50; key a; wait 50; key a; wait 10; key n; wait 30;
      key b; wait 10; type $IP\n; wait 30; key c; wait 10; type 255.255.255.0\n; wait 30;
      key d; wait 10; type $GW\n; wait 30; key e; wait 10; type $DNS\n; wait 30;
      key h; wait 10; type zxkit\n; wait 30; key i; wait 100; key e; wait 50;
      reset; wait 250; scr $WORK/boot.scr; shot $WORK/boot.png; flash $WORK/configured.bin; quit" --no-spectranet-disable
# The boot screen prints in the Spectranet's 42-column font, which scr2txt can't read: check that
# its 4 status lines are there (pixels in the top 4 text rows) and that [I] changed the flash.
python3 -I - "$WORK/boot.scr" <<'PY' || { echo "no Spectranet boot lines: see $WORK/boot.png"; exit 1; }
import sys
scr = open(sys.argv[1], "rb").read()
rows = [any(scr[((r & 0x18) << 8) | ((r & 7) << 5) | (l << 8) | c] for l in range(8) for c in range(32))
        for r in range(4)]
sys.exit(0 if all(rows) else 1)
PY
cmp -s "$WORK/installed.bin" "$WORK/configured.bin" &&
    { echo "the network settings were not saved: see $WORK/boot.png"; exit 1; }

cp "$WORK/configured.bin" "$OUT"
echo "Spectranet flash: $OUT"
echo "boot screen: $WORK/boot.png (the IP is on its 4th line: $IP)"
