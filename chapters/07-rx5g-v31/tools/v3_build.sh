#!/bin/bash
# Chapter 6 (v3): regenerate the full-chip GDS with the Windows gLayout venv, then run LVS.
#   bash tools/v3_build.sh            (WSL; work copy /root/rx5g_ch7/projects/rx5g_student)
TUT=$(cd "$(dirname "$0")/.." && pwd)
W=${RX5G_WORK:-/root/rx5g_ch7}
P=$W/projects/rx5g_student
PY=${GLAYOUT_PY:-/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe}
cd "$P" && $PY layout_top.py | tail -1 || exit 1
cp lay/rx5g_top.gds $W/rx5g_top_v31.gds
klayout -b -r "$TUT/tools/add_mim_mark.py" -rd inp=$W/rx5g_top_v31.gds -rd out=$W/rx5g_top_v31_mk.gds > /dev/null
RX5G_WORK=$W bash "$TUT/tools/run_lvs.sh" $W/rx5g_top_v31_mk.gds "$@"
