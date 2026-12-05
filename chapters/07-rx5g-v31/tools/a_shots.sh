T=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial
G=/root/rx5g_ch7L/rx5g_top_v31.gds
cp $G $T/gds/rx5g_top_v31.gds
klayout -b -r $T/tools/layout_png.py -rd inp=$G -rd out=$T/img/l_chip_v31.png -rd w=1200 -rd hide=34/0 > /dev/null
klayout -b -r $T/tools/layout_png.py -rd inp=$G -rd out=$T/img/l_clamp.png -rd box=0,880,140,1225 -rd w=700 -rd hide=34/0 > /dev/null
klayout -b -r $T/tools/layout_png.py -rd inp=$G -rd out=$T/img/l_top_v31.png -rd box=100,1100,1460,1365 -rd w=1400 -rd hide=34/0 > /dev/null
ls -la $T/img
