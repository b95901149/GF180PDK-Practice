#!/bin/bash
# Chapter 6: copy the finished v3 layout from the layout-only copy into the main work copy.
set -e
A=${LAYCOPY:-/root/rx5g_ch6L}/projects/rx5g_student
B=${RX5G_WORK:-/root/rx5g_ch6}/projects/rx5g_student
TUT=$(cd "$(dirname "$0")/.." && pwd)
[ -f "$B/layout_top_v2.py" ] || cp "$B/layout_top.py" "$B/layout_top_v2.py"
[ -d "$B/lay_v2" ] || cp -a "$B/lay" "$B/lay_v2"
cp "$A/layout_top.py" "$B/"
cp -a "$A/lay/." "$B/lay/"
grep RDEG "$A/design.py" "$B/design.py"
cp "$A/lay/area.json" "$TUT/data/area_v3.json"
mkdir -p "$TUT/gds" && cp "${LAYCOPY:-/root/rx5g_ch6L}/rx5g_top_v3.gds" "$TUT/gds/"
echo synced
