#!/bin/bash
# Chapter 8 phase 2: full-chip DRC of the v4 GDS (ch7 tools/chip_drc.sh) with the official GF180MCU KLayout deck (about 20-30 min).
#   bash tools/layout_v4/chip_drc_v4.sh [main|density]
# Process option of this project: 5 metal layers, 11 kA top metal, MIM option A (Metal2/Metal3).
set -u
KIND=${1:-main}
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
P=${RX5G_WORK:-/root/rx5g_ch8L}/projects/rx5g_student
D=${PDK_ROOT:-/root/.ciel}/${PDK:-gf180mcuD}/libs.tech/klayout/tech/drc
DECK=$D/gf180mcu.drc
[ "$KIND" = density ] && DECK=$D/rule_decks/density.drc
mkdir -p "$TUT/logs"
OUT=$TUT/logs/chip_drc_${TAG:-v4}_$KIND
t0=$(date +%s)
klayout -b -r "$DECK" -rd input="$P/lay/rx5g_top.gds" -rd report="$OUT.lyrdb" \
  -rd metal_level=5LM -rd metal_top=11K -rd mim_option=A \
  -rd feol=true -rd beol=true -rd conn_drc=true -rd offgrid=true \
  -rd run_mode=deep -rd thr=8 -rd verbose=false > "$OUT.log" 2>&1
echo "DRC $KIND finished in $(( $(date +%s) - t0 )) s"
python3 "$TUT/../layout_drc_tutorial/tools/drc_summary.py" "$OUT.lyrdb"
[ "$KIND" = density ] && grep -oE "(Poly2|Metal[0-9]) ratio: [0-9.]+" "$OUT.log"
