#!/bin/bash
# Chapter 8 phase 2: device-level LVS of the v4 chip (ch7 flow: MIM marker prep, patched GF180 deck, 5LM/11K/MIM-A).
#   bash tools/layout_v4/run_lvs_v4.sh            (WSL; layout copy /root/rx5g_ch8L)
set -u
TUT=/mnt/d/cursor/openPDK/docs/rx5g_v8_tutorial
T7=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/tools
W=/root/rx5g_ch8L
P=$W/projects/rx5g_student
O=${LVS_OUT:-$TUT/logs/lvs_v4}
mkdir -p $O
GDS=$W/rx5g_top_v4_mk.gds
klayout -b -r $T7/add_mim_mark.py -rd inp=${LVS_IN:-$P/lay/rx5g_top.gds} -rd out=$GDS | tail -1
python3 $T7/patch_lvs_deck.py /root/.ciel/gf180mcuD/libs.tech/klayout/tech/lvs $W/lvs_deck > /dev/null
(cd $P && python3 $TUT/tools/layout_v4/lvs_netlist_v4.py $O/rx5g_top_v4.cdl ${LVS_DUM:-$O/dummies.json})
t0=$(date +%s)
klayout -b -r "$W/lvs_deck/gf180mcu.lvs" \
  -rd input="$GDS" -rd topcell=rx5g_top -rd schematic="$O/rx5g_top_v4.cdl" \
  -rd report="$O/rx5g_top_v4.lvsdb" -rd target_netlist="$O/rx5g_top_v4_extracted.cir" \
  -rd metal_level=5LM -rd metal_top=11K -rd mim_option=A -rd poly_res=1k -rd mim_cap=2 \
  -rd lvs_sub=gnd -rd run_mode=deep -rd spice_net_names=true -rd spice_comments=false \
  -rd scale=false -rd verbose=false -rd schematic_simplify=true -rd net_only=false \
  -rd top_lvl_pins=true -rd combine=true -rd purge=false -rd purge_nets=false \
  > "$O/rx5g_top_v4.log" 2>&1
echo "LVS finished in $(( $(date +%s) - t0 )) s"
grep -E "Congratulations|don't match" "$O/rx5g_top_v4.log" | sed 's/.*: //' | head -2
klayout -b -r "$TUT/../layout_drc_tutorial/tools/lvs_report.py" -rd db="$O/rx5g_top_v4.lvsdb" > "$O/report.txt" 2>&1
echo "matched: $(grep -c '\[相符' "$O/report.txt")   not matched: $(grep -c '\[不符\]\|找不到對應' "$O/report.txt")"
