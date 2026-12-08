# source env.sh: z88dk of this kit on PATH (zcc, z88dk-*), ZCCCFG set
KIT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
export PATH=$KIT/opt/z88dk/bin:$PATH ZCCCFG=$KIT/opt/z88dk/lib/config/
