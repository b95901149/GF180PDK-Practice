#!/bin/bash
# Chapter 8 phase 4b: final run. verify_v4.sh on the unfilled layout (build, LVS, labels, keep-out, rcheck, main DRC),
# then fill_v4.sh (fill + density decks) and LVS / main DRC / keep-out / labels on the filled GDS.
D=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial/tools/layout_v4
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
bash $D/verify_v4.sh
bash $D/fill_v4.sh
echo "== filled GDS"
LVS_IN=$TUT/gds/rx5g_top_v4_fill.gds LVS_OUT=$TUT/logs/lvs_v4_fill LVS_DUM=$TUT/logs/lvs_v4/dummies.json bash $D/run_lvs_v4.sh 2>&1 | grep -v Warning | tail -3
S=/root/rx5g_ch8L/snapfill/projects/rx5g_student/lay; mkdir -p $S
cp $TUT/gds/rx5g_top_v4_fill.gds $S/rx5g_top.gds; cp /root/rx5g_ch8L/projects/rx5g_student/lay/terminals.json $S/
cd $S
/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe 'D:/cursor/openPDK/docs/rx5g_v8_tutorial/tools/layout_v4/keepout_check.py' rx5g_top.gds terminals.json 'D:/cursor/openPDK/docs/rx5g_v8_tutorial/logs/keepout_v4_fill.txt' 2>&1 | grep -v Warning
cd /root/rx5g_ch8L/projects/rx5g_student
/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe lvs_lite.py ../../snapfill/projects/rx5g_student/lay/rx5g_top.gds 2>&1 | grep -v Warning > $TUT/logs/labels_v4_fill.log; head -3 $TUT/logs/labels_v4_fill.log
TAG=v4_fill RX5G_WORK=/root/rx5g_ch8L/snapfill bash $D/chip_drc_v4.sh main
