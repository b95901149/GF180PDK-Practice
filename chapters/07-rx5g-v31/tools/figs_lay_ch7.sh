#!/bin/bash
# Chapter 7: v3 / v3.1 layout screenshots at the same scale (Metal1 ground plane hidden) and side-by-side figures.
TUT=$(cd "$(dirname "$0")/.." && pwd)
V3=$TUT/../rx5g_v3_tutorial/gds/rx5g_top_v3.gds
V31=$TUT/gds/rx5g_top_v31.gds
W=/tmp/ch7_lay; mkdir -p $W
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V3 -rd out=$W/chip_v3.png -rd w=900 -rd hide=34/0 > /dev/null
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V31 -rd out=$W/chip_v31.png -rd w=900 -rd hide=34/0 > /dev/null
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V3 -rd out=$W/top_v3.png -rd box=0,1100,1460,1500 -rd w=900 -rd hide=34/0 > /dev/null
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V31 -rd out=$W/top_v31.png -rd box=0,1100,1460,1365 -rd w=900 -rd hide=34/0 > /dev/null
python3 $TUT/tools/compose_ch7.py $W
