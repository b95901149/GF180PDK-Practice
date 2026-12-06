#!/bin/bash
# Chapter 8 workstream 1d: run the PDK density and antenna decks on the frozen v3.1 GDS (WSL).
#   bash tools/drc_density_antenna.sh [gds]
GDS=${1:-/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds}
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
D=${PDK_ROOT:-/root/.ciel}/${PDK:-gf180mcuD}/libs.tech/klayout/tech/drc/rule_decks
for K in density antenna; do
  t0=$(date +%s)
  klayout -b -r $D/$K.drc -rd input=$GDS -rd report=$TUT/logs/drc_${K}_v31.lyrdb \
     -rd metal_level=5LM -rd metal_top=11K -rd mim_option=A -rd run_mode=deep -rd thr=4 -rd verbose=false \
     > $TUT/logs/drc_${K}_v31.log 2>&1
  echo "$K done in $(( $(date +%s) - t0 )) s (rc=$?)" >> $TUT/logs/drc_deck_runs.txt
done
