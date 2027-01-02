#!/bin/bash
# Builds the kit's tools into opt/ - once, or again after deleting opt/ (or one folder of it).
# macOS with Homebrew, Apple Silicon tested (Linux: setup-linux.sh). Sources go to src/
# (downloads in src/dl/), logs to build/logs/.
#
#   opt/z88dk        z88dk (sccz80 + z80asm + the +zx libraries) and the Spectranet C libraries
#   opt/fuse         Fuse 1.6.0 with a window (GTK 3, make run), patched: tools/fuse-kit.patch
#   opt/fuse-null    the same Fuse without a window (make shot)
#   opt/spectranet   flash.bin: the Spectranet firmware, installed and configured in Fuse
#   opt/fujinet-network-zx-spectrum   the network library for programs with rp_net.h
set -euo pipefail
# not as root (or with sudo): everything made here would belong to root, and every later run as
# your own user fails with "Permission denied". RETRO_ALLOW_ROOT=1: a container with only root.
if [ "$(id -u)" = 0 ] && [ "${RETRO_ALLOW_ROOT:-}" != 1 ]; then
    echo "Please run this as your normal user, not as root or with sudo: files made as root block" >&2
    echo "every later run. Only the sudo lines this script prints (packages) need sudo." >&2
    echo "(A container that only has root: RETRO_ALLOW_ROOT=1.)" >&2
    exit 1
fi

KIT=$(cd "$(dirname "$0")/.." && pwd)
SRC=$KIT/src; DL=$SRC/dl; OPT=$KIT/opt; LOGS=$KIT/build/logs
mkdir -p "$DL" "$OPT" "$LOGS"

Z88DK_VER=2.5
FUSE_VER=1.6.0
LIBSPECTRUM_VER=1.5.0
SPECTRANET_REV=12c167d          # z88dk socket/spectranet libraries (spectrumero/spectranet)
NETLIB_REV=3d4ffc4              # fujinet-network-zx-spectrum
SPECTRANET_FW=v2.0              # firmware installer: R1002.x fails with "Write failed" in Fuse 1.6

# ---- system packages (Homebrew) ---------------------------------------------------------------
# Perl modules for z88dk's build: from CPAN into src/perl5 (no system Perl changes)
brew install gtk+3 sdl2 libpng bzip2 glib pkgconf cpanminus dos2unix gmp
export PERL5LIB=$SRC/perl5/lib/perl5 PATH=$SRC/perl5/bin:$PATH
perl -MModern::Perl -MPath::Tiny -MText::Table -MObject::Tiny -MTemplate -MYAML -MCapture::Tiny \
     -MFile::Slurp -MRegexp::Common -MData::HexDump -MClone -MData::Dump -e1 2>/dev/null ||
    cpanm -q --notest -l "$SRC/perl5" Modern::Perl Path::Tiny Text::Table Object::Tiny Template YAML \
        Capture::Tiny File::Slurp Regexp::Common Data::HexDump Clone Data::Dump > "$LOGS/perl.log" 2>&1

fetch() {   # fetch URL FILE
    [ -s "$DL/$2" ] || { echo "download $2"; curl -sSLf -o "$DL/$2.tmp" "$1" && mv "$DL/$2.tmp" "$DL/$2"; }
}

# ---- Fuse + libspectrum ------------------------------------------------------------------------
# also when it was built with an older tools/fuse-kit.patch: "load" is the patch's newest command (kit v1.13)
kit_fuse() { [ -x "$1" ] && LC_ALL=C grep -q 'load FILE.szx' "$1"; }
if ! kit_fuse "$OPT/fuse/bin/fuse" || ! kit_fuse "$OPT/fuse-null/bin/fuse"; then
    fetch "https://downloads.sourceforge.net/project/fuse-emulator/libspectrum/$LIBSPECTRUM_VER/libspectrum-$LIBSPECTRUM_VER.tar.gz" libspectrum-$LIBSPECTRUM_VER.tar.gz
    fetch "https://downloads.sourceforge.net/project/fuse-emulator/fuse/$FUSE_VER/fuse-$FUSE_VER.tar.gz" fuse-$FUSE_VER.tar.gz
    echo "build libspectrum"
    rm -rf "$SRC/libspectrum-$LIBSPECTRUM_VER" && tar xzf "$DL/libspectrum-$LIBSPECTRUM_VER.tar.gz" -C "$SRC"
    (cd "$SRC/libspectrum-$LIBSPECTRUM_VER" &&
        ./configure --prefix="$OPT/fuse" --disable-shared --without-libgcrypt --without-libaudiofile &&
        make -j"$(sysctl -n hw.ncpu)" && make install) > "$LOGS/libspectrum.log" 2>&1
    export PKG_CONFIG_PATH=$OPT/fuse/lib/pkgconfig
    # two builds from the same patched source: with a window, and without (null UI)
    for ui in gtk null; do
        dir=$SRC/fuse-$ui; prefix=$OPT/fuse; flags=(--with-audio-driver=sdl)
        [ $ui = null ] && { prefix=$OPT/fuse-null; flags=(--with-null-ui --with-audio-driver=null); }
        echo "build Fuse ($ui)"
        rm -rf "$dir" && mkdir -p "$dir" && tar xzf "$DL/fuse-$FUSE_VER.tar.gz" -C "$dir" --strip-components=1
        (cd "$dir" && patch -p1 < "$KIT/tools/fuse-kit.patch" &&
            ./configure --prefix="$prefix" --without-libxml2 "${flags[@]}" &&
            make -j"$(sysctl -n hw.ncpu)" && make install) > "$LOGS/fuse-$ui.log" 2>&1
    done
fi

# ---- z88dk ---------------------------------------------------------------------------------------
# (zx_clib.lib alone: the tarball ships it, so also the assembler - a build that stopped has no tools)
if [ ! -f "$OPT/z88dk/lib/clibs/zx_clib.lib" ] || [ ! -x "$OPT/z88dk/bin/z88dk-z80asm" ]; then
    fetch "https://github.com/z88dk/z88dk/releases/download/v$Z88DK_VER/z88dk-src-$Z88DK_VER.tgz" z88dk-src-$Z88DK_VER.tgz
    echo "build z88dk (takes a while)"
    rm -rf "$OPT/z88dk" && tar xzf "$DL/z88dk-src-$Z88DK_VER.tgz" -C "$OPT"
    # z88dk-z80svg (SVG -> graphics, needs libxml2) is not needed here: left out of the tools.
    # -p zx: the libraries for the Spectrum only (all targets take much longer).
    sed -i '' 's# bin/z88dk-z80svg$(EXESUFFIX)##' "$OPT/z88dk/Makefile"
    # CPATH/LIBRARY_PATH: appmake's TI target needs Homebrew's gmp, which clang does not search
    (cd "$OPT/z88dk" && export PATH=$OPT/z88dk/bin:$PATH ZCCCFG=$OPT/z88dk/lib/config/ \
        CPATH="$(brew --prefix)/include" LIBRARY_PATH="$(brew --prefix)/lib" &&
        MAKE_CONCURRENCY=-j"$(sysctl -n hw.ncpu)" ./build.sh -p zx) > "$LOGS/z88dk.log" 2>&1
fi
export PATH=$OPT/z88dk/bin:$PATH ZCCCFG=$OPT/z88dk/lib/config/

# ---- Spectranet: C libraries for z88dk, firmware installer ----------------------------------------
if [ ! -d "$SRC/spectranet" ]; then
    git clone -q https://github.com/spectrumero/spectranet.git "$SRC/spectranet"
fi
git -C "$SRC/spectranet" checkout -q "$SPECTRANET_REV"
if [ ! -f "$OPT/z88dk/lib/clibs/libsocket.lib" ]; then
    echo "build the Spectranet libraries"
    # only the socket library and libspectranet: libhttp does not compile with z88dk 2.5 (its //
    # comments), libspdos is not needed. ASSEMBLER: Spectranet's make.inc calls z88dk's assembler by
    # its old name z80asm - missing in some z88dk builds, and /usr/bin/z80asm (Debian package z80asm)
    # is a different assembler; z88dk-z80asm is always there.
    (cd "$SRC/spectranet/z88dk" &&
        for d in libspectranet socklib; do
            make -C $d ASSEMBLER=z88dk-z80asm && make -C $d install || exit 1; done) \
        > "$LOGS/spectranet-libs.log" 2>&1
fi
fetch "https://github.com/spectrumero/spectranet/releases/download/$SPECTRANET_FW/installer.tap" spectranet-installer-$SPECTRANET_FW.tap

# ---- the Spectranet flash: install the firmware and set up the network, all in Fuse ---------------
if [ ! -s "$OPT/spectranet/flash.bin" ]; then
    echo "install the Spectranet firmware in Fuse"
    "$KIT/tools/spectranet-flash.sh" "$DL/spectranet-installer-$SPECTRANET_FW.tap" "$OPT/spectranet/flash.bin"
fi

# ---- the network library for programs with rp_net.h (GPL-3) ---
NETLIB=fujinet-network-zx-spectrum
case "$(git -C "$OPT/$NETLIB" rev-parse HEAD 2>/dev/null)" in
"$NETLIB_REV"*) ;;
*)  echo "fetch $NETLIB (GPL-3: a program with the network is GPL-3 too when you pass it on)"
    [ -d "$OPT/$NETLIB/.git" ] || git clone -q "https://github.com/joergr72idb/$NETLIB.git" "$OPT/$NETLIB"
    git -C "$OPT/$NETLIB" fetch -q && git -C "$OPT/$NETLIB" checkout -q "$NETLIB_REV" ;;
esac

echo "done: opt/ is ready. Try: make && make shot"
