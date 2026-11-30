#!/bin/bash
# usage: m.sh <HEXADDR upper 8 digits> <after> [before]   -- M32R listing excerpt
F="/d/FF3.5 firmware mods/FF3.5/PSMC/analysis/ipma_fl_m32r.lst"
n=$(grep -n -m1 "^0x$1" "$F" | cut -d: -f1)
[ -z "$n" ] && { echo "addr $1 not found"; exit 1; }
b=${3:-0}
sed -n "$((n-b)),$((n+$2))p" "$F"
