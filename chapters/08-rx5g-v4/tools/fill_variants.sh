#!/bin/bash
# Chapter 8 workstream 1d: PDK fill variants on v3.1 and the density deck (WSL).
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
GDS=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds
W=/root/ch8_esd
D=${PDK_ROOT:-/root/.ciel}/${PDK:-gf180mcuD}/libs.tech/klayout/tech/drc
dens() { klayout -b -r $D/rule_decks/density.drc -rd input=$1 -rd report=$W/dens_$2.lyrdb -rd metal_level=5LM -rd metal_top=11K -rd run_mode=deep -rd thr=4 2>&1 | grep -E "ratio|ERROR" | sed 's/^.*Usage ([0-9K]*) : //'; }
# B: fill with M2/M3/M4/M5 "ignore adjacent metal" (DM.4-DM.7 off), then IND_MK keep-out 20 um on metal dummies
klayout -b -r $D/filler_generation/fill_all.rb -rd input=$GDS -rd output=$W/fillB.gds -rd Metal2_ignore_active=1 -rd Metal3_ignore_active=1 -rd Metal4_ignore_active=1 -rd Metal5_ignore_active=1 > $TUT/logs/fill_v31_B.log 2>&1
klayout -b -r $TUT/tools/fill_variants.py -rd src=$W/fillB.gds -rd dst=$W/fillB_ind20.gds -rd margin=20 > $TUT/logs/fill_v31_B_ind.log 2>&1
echo "== B (ignore adjacent metal M2-M5), no IND keepout"; dens $W/fillB.gds B
echo "== B + IND_MK keepout 20 um"; dens $W/fillB_ind20.gds Bind
# A: default fill + IND keepout
klayout -b -r $TUT/tools/fill_variants.py -rd src=$W/rx5g_top_v31_fill.gds -rd dst=$W/fillA_ind20.gds -rd margin=20 > $TUT/logs/fill_v31_A_ind.log 2>&1
echo "== A (default) + IND_MK keepout 20 um"; dens $W/fillA_ind20.gds Aind
