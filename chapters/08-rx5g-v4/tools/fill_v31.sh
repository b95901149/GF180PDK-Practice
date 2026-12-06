#!/bin/bash
# Chapter 8 workstream 1d: PDK fill generator on the frozen v3.1 GDS, then the density deck on the result (WSL).
#   bash tools/fill_v31.sh
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
GDS=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds
W=/root/ch8_esd; mkdir -p $W
D=${PDK_ROOT:-/root/.ciel}/${PDK:-gf180mcuD}/libs.tech/klayout/tech/drc
t0=$(date +%s)
klayout -b -r $D/filler_generation/fill_all.rb -rd input=$GDS -rd output=$W/rx5g_top_v31_fill.gds > $TUT/logs/fill_v31.log 2>&1
echo "fill done in $(( $(date +%s) - t0 )) s" >> $TUT/logs/drc_deck_runs.txt
klayout -b -r $D/rule_decks/density.drc -rd input=$W/rx5g_top_v31_fill.gds -rd report=$TUT/logs/drc_density_v31_filled.lyrdb \
  -rd metal_level=5LM -rd metal_top=11K -rd run_mode=deep -rd thr=4 > $TUT/logs/drc_density_v31_filled.log 2>&1
echo "density(filled) done in $(( $(date +%s) - t0 )) s" >> $TUT/logs/drc_deck_runs.txt
