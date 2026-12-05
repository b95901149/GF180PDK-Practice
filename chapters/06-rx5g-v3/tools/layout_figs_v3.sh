#!/bin/bash
# Chapter 6: v2 / v3 layout screenshots at the same scale (Metal1 ground plane hidden) and a side-by-side figure.
TUT=$(cd "$(dirname "$0")/.." && pwd)
V2=$TUT/../rx5g_improve_tutorial/gds/rx5g_top_v2.gds
V3=$TUT/gds/rx5g_top_v3.gds
W=/tmp/ch6_lay; mkdir -p $W
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V2 -rd out=$W/chip_v2.png -rd w=1488 -rd hide=34/0 > /dev/null
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V3 -rd out=$W/chip_v3.png -rd w=1168 -rd hide=34/0 > /dev/null
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V2 -rd out=$W/lo_v2.png -rd box=1040,20,1860,1480 -rd w=650 -rd hide=34/0 > /dev/null
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V3 -rd out=$W/lo_v3.png -rd box=880,20,1460,880 -rd w=650 -rd hide=34/0 > /dev/null
klayout -b -r $TUT/tools/layout_png.py -rd inp=$V3 -rd out=$TUT/img/l_wilk_v3.png -rd box=920,100,1420,460 -rd w=1100 -rd hide=34/0 > /dev/null
python3 $TUT/tools/compose_lay.py $W
