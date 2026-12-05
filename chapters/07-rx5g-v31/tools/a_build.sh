#!/bin/bash
# Chapter 7 topic A: clamp patch on the layout copy (after topic B), regenerate, LVS [, DRC].
TUT=$(cd "$(dirname "$0")/.." && pwd)
W=/root/rx5g_ch7L; P=$W/projects/rx5g_student
[ -f $P/layout_top_v31b.py ] || { cp $P/layout_top.py $P/layout_top_v31b.py; cp $P/blocks.py $P/blocks_v3.py; cp -r $P/lay $W/lay_v31b; }
python3 $TUT/tools/patch_a.py $P || exit 1
RX5G_WORK=$W bash $TUT/tools/v3_build.sh
[ "$1" = drc ] && RX5G_WORK=$W TAG=v31a bash $TUT/tools/chip_drc.sh main
exit 0
