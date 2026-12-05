#!/bin/bash
# Chapter 5 (v2): regenerate the full-chip GDS with the Windows gLayout venv, then run LVS.
#   bash tools/v2_build.sh            (WSL; work copy /root/rx5g_ch5/projects/rx5g_student)
TUT=$(cd "$(dirname "$0")/.." && pwd)
P=${RX5G_WORK:-/root/rx5g_ch5}/projects/rx5g_student
PY=${GLAYOUT_PY:-/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe}
cd "$P" && $PY layout_top.py | tail -1 || exit 1
cp lay/rx5g_top.gds /root/rx5g_ch5/rx5g_top_v2.gds
klayout -b -r "$TUT/tools/add_mim_mark.py" -rd inp=/root/rx5g_ch5/rx5g_top_v2.gds -rd out=/root/rx5g_ch5/rx5g_top_v2_mk.gds > /dev/null
bash "$TUT/tools/run_lvs.sh" /root/rx5g_ch5/rx5g_top_v2_mk.gds > /dev/null 2>&1
grep -E "Congratulations|match" "$TUT/lvs/rx5g_top.log" | tail -2
grep -o 'layout: [a-z0-9_]*,[a-z0-9_,]*' "$TUT/lvs/report.txt" | sort -u
