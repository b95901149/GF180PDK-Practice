#!/bin/bash
# Chapter 8 phase 2: regenerate the v4 GDS in the layout copy and render a quick PNG.
#   bash tools/layout_v4/build_v4.sh [nofill]
set -e
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
P=/root/rx5g_ch8L/projects/rx5g_student
PY=/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe
cp $TUT/tools/layout_v4/layout_v4.py $P/
cd $P
# design values of the layout copy: CW / CL reduced by the pad diodes (esd_plan), CWA keeps 2 x 0.64 pF
python3 - <<'PY'
import re
s = open('design.py').read()
if '"CWA"' not in s:
    s = s.replace('"CW": 0.64e-12,      # Wilkinson shunt caps',
                  '"CW": 0.267e-12,     # ch8 v4: Wilkinson output shunt caps, 0.64 pF minus the lo1/lo2 pad diodes (esd_plan)\n    "CWA": 1.28e-12,     # ch8 v4: Wilkinson centre shunt cap (was 2 x CW)')
    s = s.replace('"CL": 0.5e-12,       # mixer IF load, each side (pole ~ 265 MHz with RL)',
                  '"CL": 0.109e-12,     # ch8 v4: mixer IF load, 0.5 pF minus the IF pad diodes (esd_plan)')
    open('design.py', 'w').write(s)
# phase 4b: compensation values of data/iq_comp_v4.json (tools/iq_design/design.py): CD 0.10 -> 0.065 pF,
# RDEG 100 -> 80 ohm (both mixers, the Q mixer is a copy of the same block)
s = open('design.py').read()
s = s.replace('"CD": 0.10e-12,      # LNA drain tank trim (ch5: 0.21 - 44 fF extra C of the new LD)',
              '"CD": 0.065e-12,     # ch8 comp: LNA drain tank trim 0.10 -> 0.065 pF (data/iq_comp_v4.json)')
s = s.replace('"RDEG": 100.0,', '"RDEG": 80.0,        # ch8 comp: 100 -> 80 ohm (data/iq_comp_v4.json); was')
open('design.py', 'w').write(s)
b = open('blocks.py').read()
b = b.replace('mim("cwa", "a", "gnd", 2 * C["CW"], "gnd")', 'mim("cwa", "a", "gnd", C["CWA"], "gnd")')
open('blocks.py', 'w').write(b)
PY
grep -n '"CW"\|"CWA"\|"CL"\|"CD"\|"RDEG"' design.py | head
$PY layout_v4.py ${1:-} | tail -2
klayout -b -r /mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/tools/layout_png.py -rd inp=$P/lay/rx5g_top.gds -rd out=$TUT/img/_wip_v4.png -rd w=1400 -rd hide=34/0 > /dev/null
