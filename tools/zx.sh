#!/bin/bash
# zx.sh run [TAPE]                      Fuse with a window: 48K + Spectranet, TAPE auto-loaded
# zx.sh shot [TAPE] [KEYS] [FRAMES]     the same without a window: FRAMES frames (default 400) after
#                                       the tape is loaded, then KEYS (tools/zxkeys.py), then the
#                                       screen -> build/shot.png, build/shot.scr, build/shot.txt
#
# Fuse runs with HOME=build/fuse-home (it keeps its settings in ~/.fuserc) and the Spectranet flash
# of opt/spectranet/flash.bin (installed and configured by tools/setup-linux.sh). In Fuse the
# Spectranet's sockets are the host's: 127.0.0.1 is this computer.
set -euo pipefail

KIT=$(cd "$(dirname "$0")/.." && pwd)
mode=${1:?run or shot}; tape=${2:-}; keys=${3:-}; frames=${4:-400}
flash=$KIT/opt/spectranet/flash.bin
[ -s "$flash" ] || { echo "no $flash: run tools/setup-linux.sh (macOS: setup-macos.sh)"; exit 1; }
mkdir -p "$KIT/build/fuse-home"

opts=(--machine 48 --spectranet --no-spectranet-disable --kempston)
[ -n "$tape" ] && opts+=(--auto-load --traps --tape "$(realpath "$tape")")
export HOME=$KIT/build/fuse-home FUSE_SPECTRANET_FLASH=$flash

case $mode in
run)
    exec "$KIT/opt/fuse/bin/fuse" "${opts[@]}"
    ;;
shot)
    out=$KIT/build
    rm -f "$out/shot.png" "$out/shot.scr" "$out/shot.sna" "$out/shot.txt"
    python3 -I "$KIT/tools/zxkeys.py" "wait $frames; $keys; shot $out/shot.png; scr $out/shot.scr; snap $out/shot.sna; quit" \
        > "$out/shot-script.txt"
    FUSE_SCRIPT=$out/shot-script.txt timeout $(( frames / 50 + 120 )) \
        "$KIT/opt/fuse-null/bin/fuse" "${opts[@]}" --no-sound > "$out/shot.log" 2>&1 || true
    [ -s "$out/shot.scr" ] || { echo "no screenshot: see $out/shot.log"; exit 1; }
    python3 -I "$KIT/tools/scr2txt.py" "$out/shot.scr" "$KIT/opt/fuse/share/fuse/48.rom" \
        $( [ -s "$out/shot.sna" ] && echo --sna "$out/shot.sna" ) \
        $( f=$KIT/opt/z88dk/libsrc/font/font_4x8/font_4x8_default.bin; [ -s "$f" ] && echo --font4 "$f" ) \
        > "$out/shot.txt"
    echo "build/shot.png, build/shot.txt:"
    sed -e '/^$/d' "$out/shot.txt"
    ;;
mcp)
    export FUSE_CONTROL=$KIT/build/fuse.sock
    echo "Fuse starts for MCP (control socket $FUSE_CONTROL); close it with its window or the quit tool"
    if [ -n "${MCP_HIDDEN:-}" ]; then
        exec "$KIT/opt/fuse-null/bin/fuse" "${opts[@]}" --no-sound > "$KIT/build/fuse-mcp.log" 2>&1
    fi
    exec "$KIT/opt/fuse/bin/fuse" "${opts[@]}"
    ;;
*)
    echo "usage: zx.sh run|shot|mcp [TAPE] [KEYS] [FRAMES]"; exit 1
    ;;
esac
