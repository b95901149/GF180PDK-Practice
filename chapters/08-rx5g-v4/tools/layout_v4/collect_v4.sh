#!/bin/bash
# Chapter 8 phase 2: copy the v4 layout results from the layout copy into the tutorial folder and run the
# label check (lvs_lite.py: every label name on exactly one net, no net with two names).
set -e
D=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
P=/root/rx5g_ch8L/projects/rx5g_student
mkdir -p $D/gds
cp $P/lay/rx5g_top.gds $D/gds/rx5g_top_v4.gds
cp $P/lay_lib.py $D/tools/layout_v4/
cp $P/lay/routes.json $D/data/routes_v4.json
cp $P/lay/area.json $D/data/area_v4.json
cp $P/lay/terminals.json $D/data/terminals_v4.json
cd $P
/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe lvs_lite.py lay/rx5g_top.gds 2>&1 | grep -v Warning > $D/logs/labels_v4.log
cp lay/lvs_lite.json $D/logs/labels_v4.json
head -3 $D/logs/labels_v4.log
