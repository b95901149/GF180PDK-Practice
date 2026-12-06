#!/bin/bash
# Chapter 8 phase 2: rebuild v4, LVS, collect, keep-out check, main DRC (snapshot).
D=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial/tools/layout_v4
bash $D/build_v4.sh 2>&1 | grep -v Warning | tail -1
bash $D/run_lvs_v4.sh 2>&1 | grep -v Warning | tail -3
bash $D/collect_v4.sh
mkdir -p /root/rx5g_ch8L/snap/projects/rx5g_student/lay
cp /root/rx5g_ch8L/projects/rx5g_student/lay/rx5g_top.gds /root/rx5g_ch8L/projects/rx5g_student/lay/terminals.json /root/rx5g_ch8L/projects/rx5g_student/lay/area.json /root/rx5g_ch8L/snap/projects/rx5g_student/lay/
cd /root/rx5g_ch8L/snap/projects/rx5g_student/lay
/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe 'D:/cursor/openPDK/docs/rx5g_v8_tutorial/tools/layout_v4/keepout_check.py' rx5g_top.gds terminals.json 'D:/cursor/openPDK/docs/rx5g_v8_tutorial/logs/keepout_v4.txt' 2>&1 | grep -v Warning
cd /root/rx5g_ch8L/snap/projects/rx5g_student/lay
python3 $D/rchecks_v4.py area.json terminals.json rchecks.json
/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe "D:/cursor/openPDK/docs/rx5g_v8_tutorial/tools/layout_v4/rcheck.py" rx5g_top.gds rchecks.json "D:/cursor/openPDK/docs/rx5g_v8_tutorial/logs/rcheck_v4.json" 2>&1 | grep -v Warning | tee /mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial/logs/rcheck_v4.txt
RX5G_WORK=/root/rx5g_ch8L/snap bash $D/chip_drc_v4.sh main
