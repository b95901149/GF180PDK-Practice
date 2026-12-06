#!/bin/bash
# Chapter 8 workstream 1d: PDK slot generator (slot_generation/slots.drc) on the frozen v3.1 GDS. RESULT: fails with KLayout 0.30.0 (undefined method margin for DRCFillCell), see logs/slots_v31.log.
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
GDS=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds
W=/root/ch8_esd
D=${PDK_ROOT:-/root/.ciel}/${PDK:-gf180mcuD}/libs.tech/klayout/tech/drc
t0=$(date +%s)
klayout -b -r $D/slot_generation/slots.drc -rd input=$GDS -rd output=$W/v31_slots.gds > $TUT/logs/slots_v31.log 2>&1
echo "slots done in $(( $(date +%s) - t0 )) s" >> $TUT/logs/drc_deck_runs.txt
