#!/bin/bash
# LVS: compare the layout (GDS) with the Xschem schematic using the official GF180MCU KLayout LVS deck.
#   bash tools/run_lvs.sh                 # layout/rf_cs_stage.gds vs xschem/rf_cs_stage.sch
#   bash tools/run_lvs.sh my.gds my.sch   # any other pair (top cell name = schematic name)
set -eu
TUT=$(cd "$(dirname "$0")/.." && pwd)
GDS=$(realpath "${1:-$TUT/layout/rf_cs_stage.gds}")
SCH=$(realpath "${2:-$TUT/xschem/rf_cs_stage.sch}")
NAME=$(basename "$SCH" .sch)
PDK_ROOT=${PDK_ROOT:-/root/.ciel}; PDK=${PDK:-gf180mcuD}
DECK=$PDK_ROOT/$PDK/libs.tech/klayout/tech/lvs/gf180mcu.lvs
mkdir -p "$TUT/lvs"

# 1) schematic netlist from Xschem, as a .subckt whose pins are the iopins (LVS netlist mode)
cd "$(dirname "$SCH")"
LVS_OUT="$TUT/lvs" xschem -q -x --script "$TUT/tools/lvs_netlist.tcl" "$SCH" > /dev/null 2>&1
# The PDK's Xschem MIM symbols have no lvs_format, so they write the simulation names c_width / c_length.
# The KLayout LVS reader expects W / L (like the PDK's reference CDL netlists), so rename them here.
sed -i -E 's/\bc_width=/W=/g; s/\bc_length=/L=/g' "$TUT/lvs/$NAME.spice"
python3 "$TUT/tools/eval_params.py" "$TUT/lvs/$NAME.spice"
echo "schematic netlist: lvs/$NAME.spice"

# 2) layout extraction + compare (same process option as the DRC: 5LM, 11K top metal, MIM option B = variant D)
klayout -b -r "$DECK" \
  -rd input="$GDS" -rd topcell="$NAME" -rd schematic="$TUT/lvs/$NAME.spice" \
  -rd report="$TUT/lvs/$NAME.lvsdb" -rd target_netlist="$TUT/lvs/${NAME}_extracted.cir" \
  -rd metal_level=5LM -rd metal_top=11K -rd mim_option=B -rd poly_res=1K -rd mim_cap=2 \
  -rd lvs_sub=gnd -rd run_mode=deep -rd spice_net_names=true -rd spice_comments=false \
  -rd scale=false -rd verbose=false -rd schematic_simplify=false -rd net_only=false \
  -rd top_lvl_pins=true -rd combine=true -rd purge=false -rd purge_nets=false \
  > "$TUT/lvs/$NAME.log" 2>&1 || true

if grep -q "Congratulations! Netlists match" "$TUT/lvs/$NAME.log"; then
  echo "LVS CLEAN：佈局與電路圖相符 ✔"
else
  echo "LVS 不相符，請看 lvs/$NAME.log 與 lvs/$NAME.lvsdb（在 KLayout 用 Tools > Netlist Browser 開啟）"
  grep -E "ERROR|Netlists don't match|mismatch" "$TUT/lvs/$NAME.log" | head -10
  exit 1
fi
