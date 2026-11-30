#!/bin/bash
# usage: d.sh <hexaddr-lowercase-8> <lines-after> [lines-before]
F="/d/FF3.5 firmware mods/_github_staging/IPMA/dsp_re/dsp_full.dis"
n=$(grep -n -m1 "^$1" "$F" | cut -d: -f1)
[ -z "$n" ] && { echo "addr $1 not found"; exit 1; }
b=${3:-0}
sed -n "$((n-b)),$((n+$2))p" "$F"
