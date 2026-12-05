#!/bin/bash
# Topic 3: device-level LVS of the whole chip with the GF180MCU KLayout LVS deck.
#   bash tools/run_lvs.sh [gds] [extra args for lvs_netlist.py, e.g. cex=0.21]
# Uses a local copy of the deck with the MIM option A connections completed (tools/patch_lvs_deck.py).
set -u
TUT=$(cd "$(dirname "$0")/.." && pwd)
P=${RX5G_WORK:-/root/rx5g_ch6}/projects/rx5g_student
GDS=${1:-$P/lay/rx5g_top.gds}; shift || true
SRC=${PDK_ROOT:-/root/.ciel}/${PDK:-gf180mcuD}/libs.tech/klayout/tech/lvs
DECKDIR=${RX5G_WORK:-/root/rx5g_ch6}/lvs_deck
python3 "$TUT/tools/patch_lvs_deck.py" "$SRC" "$DECKDIR"
mkdir -p "$TUT/lvs"
(cd "$P" && python3 "$TUT/tools/lvs_netlist.py" "$TUT/lvs/rx5g_top.cdl" "$@")
t0=$(date +%s)
# poly_res must be lower-case "1k": the deck compares it case-sensitively, "1K" silently skips ppolyf_u_1k
klayout -b -r "$DECKDIR/gf180mcu.lvs" \
  -rd input="$GDS" -rd topcell=rx5g_top -rd schematic="$TUT/lvs/rx5g_top.cdl" \
  -rd report="$TUT/lvs/rx5g_top.lvsdb" -rd target_netlist="$TUT/lvs/rx5g_top_extracted.cir" \
  -rd metal_level=5LM -rd metal_top=11K -rd mim_option=A -rd poly_res=1k -rd mim_cap=2 \
  -rd lvs_sub=gnd -rd run_mode=deep -rd spice_net_names=true -rd spice_comments=false \
  -rd scale=false -rd verbose=false -rd schematic_simplify=true -rd net_only=false \
  -rd top_lvl_pins=true -rd combine=true -rd purge=false -rd purge_nets=false \
  > "$TUT/lvs/rx5g_top.log" 2>&1
echo "LVS finished in $(( $(date +%s) - t0 )) s"
grep -E "Congratulations|don't match" "$TUT/lvs/rx5g_top.log" | sed 's/.*: //' | head -2
klayout -b -r "$TUT/../layout_drc_tutorial/tools/lvs_report.py" -rd db="$TUT/lvs/rx5g_top.lvsdb" > "$TUT/lvs/report.txt" 2>&1
echo "matched: $(grep -c '\[相符' "$TUT/lvs/report.txt")   not matched: $(grep -c '\[不符\]\|找不到對應' "$TUT/lvs/report.txt")"
