#!/bin/bash
# Chapter 7 topic B: patch the layout copy, regenerate, LVS, DRC.
TUT=$(cd "$(dirname "$0")/.." && pwd)
W=/root/rx5g_ch7L; P=$W/projects/rx5g_student
grep -q "DIE_H = 1460.0, 1365.0\|1460.0, 1365.0" $P/layout_top.py || python3 $TUT/tools/patch_b.py $P/layout_top.py
RX5G_WORK=$W bash $TUT/tools/v3_build.sh
[ "$1" = drc ] && RX5G_WORK=$W TAG=v31 bash $TUT/tools/chip_drc.sh main
grep -A3 '"die"' $P/lay/area.json
