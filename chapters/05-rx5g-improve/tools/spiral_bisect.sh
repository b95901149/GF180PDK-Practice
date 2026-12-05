#!/bin/bash
# Which new spiral breaks the floorplan? Regenerate the layout with only one spiral changed at a time
# and list the shorted nets ("a,b") that LVS reports.   bash tools/spiral_bisect.sh [LG LS ...]
TUT=$(cd "$(dirname "$0")/.." && pwd)
P=/root/rx5g_ch5/projects/rx5g_student
PY=/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe
cd $P
cp design.py /root/rx5g_ch5/design_v2.py
for K in ${@:-LG LS LD LT LF LW}; do
  python3 - "$K" <<'P'
import re, sys
k = sys.argv[1]
new = open("/root/rx5g_ch5/design_v2.py", encoding="utf-8-sig").read()
old = open("/root/rx5g_ch5/orig/design.py", encoding="utf-8-sig").read()
pick = lambda s, kk: re.search(rf'"{kk}":\s+Spiral\([^)]*\)', s).group(0)
for kk in ("LG", "LS", "LD", "LT", "LF", "LW"):
    if kk != k:
        new = new.replace(pick(new, kk), pick(old, kk))
open("design.py", "w", encoding="utf-8", newline="\r\n").write(new.replace("\r\n", "\n"))
P
  (cd $P && $PY layout_top.py > /dev/null 2>&1) || echo "$K: layout failed"
  klayout -b -r $TUT/tools/add_mim_mark.py -rd inp=$P/lay/rx5g_top.gds -rd out=/root/rx5g_ch5/bis.gds > /dev/null
  bash $TUT/tools/run_lvs.sh /root/rx5g_ch5/bis.gds > /dev/null 2>&1
  echo "$K only: $(grep -E 'Congratulations|match' $TUT/lvs/rx5g_top.log | tail -1 | sed 's/.*: //')  shorts: $(grep -o 'layout: [a-z0-9_]*,[a-z0-9_,]*' $TUT/lvs/report.txt | sed 's/layout: //' | sort -u | tr '\n' ' ')"
done
cp /root/rx5g_ch5/design_v2.py design.py
