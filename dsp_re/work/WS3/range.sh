#!/bin/bash
# usage: range.sh START END  (hex addrs)
awk -v s="$1" -v e="$2" 'BEGIN{on=0} $1==s{on=1} $1==e{on=0; print; exit} on{print}' dsp_full.dis
