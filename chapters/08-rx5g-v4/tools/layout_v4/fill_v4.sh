#!/bin/bash
# Chapter 8 phase 4b: dummy fill of the v4 chip (run last) and the PDK density deck before / after fill (WSL).
#   bash tools/layout_v4/fill_v4.sh
# 1. PDK filler (fill_all.rb, Metal2-5 "ignore adjacent metal" as tools/fill_variants.sh variant B), floating fill
# 2. fill_post.py: IND_MK / pad keep-out / MIM / RF-net exclusion, mirror-symmetric metal fill in the I/Q window
# 3. density.drc on the unfilled and the filled GDS
set -e
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
P=/root/rx5g_ch8L/projects/rx5g_student
W=/root/rx5g_ch8L/fill; mkdir -p $W
D=${PDK_ROOT:-/root/.ciel}/${PDK:-gf180mcuD}/libs.tech/klayout/tech/drc
cp $P/lay/rx5g_top.gds $W/nofill.gds
t0=$(date +%s)
klayout -b -r $D/filler_generation/fill_all.rb -rd input=$W/nofill.gds -rd output=$W/raw.gds \
  -rd Metal2_ignore_active=1 -rd Metal3_ignore_active=1 -rd Metal4_ignore_active=1 -rd Metal5_ignore_active=1 \
  > $TUT/logs/fill_v4_pdk.log 2>&1
klayout -b -r $TUT/tools/layout_v4/fill_post.py -rd src=$W/raw.gds -rd dst=$TUT/gds/rx5g_top_v4_fill.gds \
  -rd log=$TUT/logs/fill_v4_post.json > $TUT/logs/fill_v4_post.log 2>&1
echo "fill done in $(( $(date +%s) - t0 )) s"
for k in nofill fill; do
  g=$W/nofill.gds; [ $k = fill ] && g=$TUT/gds/rx5g_top_v4_fill.gds
  klayout -b -r $D/rule_decks/density.drc -rd input=$g -rd report=$TUT/logs/density_v4_$k.lyrdb \
    -rd metal_level=5LM -rd metal_top=11K -rd run_mode=deep -rd thr=4 > $TUT/logs/density_v4_$k.log 2>&1
  echo "== $k"; grep -E "ratio|ERROR" $TUT/logs/density_v4_$k.log | sed 's/^.*Usage ([0-9K]*) : //'
done
