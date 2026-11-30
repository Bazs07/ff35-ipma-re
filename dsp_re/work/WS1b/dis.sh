#!/bin/bash
# usage: dis.sh START END  (hex, lowercase-insensitive) -> lines of dsp_full.dis with addr in [START,END)
cd "/d/FF3.5 firmware mods/_github_staging/IPMA/dsp_re"
awk -v s=$((16#$1)) -v e=$((16#$2)) 'BEGIN{} { a=substr($1,1,8); if (a ~ /^[0-9a-f]{8}$/) { v=strtonum("0x" a); if (v>=s && v<e) print } }' dsp_full.dis
