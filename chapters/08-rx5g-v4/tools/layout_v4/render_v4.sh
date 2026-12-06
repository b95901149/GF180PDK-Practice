#!/bin/bash
# Chapter 8 phase 4b: final full-layout figures (same ch7 layout_png.py style for all).
#   bash tools/layout_v4/render_v4.sh [nofill|fill|all]
set -e
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
PNG=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/tools/layout_png.py
what=${1:-all}
if [ $what != fill ]; then
  klayout -b -r $PNG -rd inp=$TUT/gds/rx5g_top_v4.gds -rd out=$TUT/img/l_chip_v4.png -rd w=1200 -rd hide=34/0 > /dev/null
  python3 $TUT/tools/layout_v4/compare_fig.py /root/rx5g_ch8L/v31_cmp.png 1460x1365 $TUT/img/l_chip_v4.png 1900x1700 \
    $TUT/img/l_compare_v31_v4.png
fi
if [ $what != nofill ]; then
  klayout -b -r $TUT/tools/layout_v4/layout_png_fill.py -rd inp=$TUT/gds/rx5g_top_v4_fill.gds -rd out=$TUT/img/l_chip_v4_fill.png -rd w=1200 -rd hide=34/0 > /dev/null
fi
ls -la $TUT/img/l_chip_v4*.png $TUT/img/l_compare_v31_v4.png 2>/dev/null
