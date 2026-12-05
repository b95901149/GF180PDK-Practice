#!/bin/bash
# Run the official GF180MCU KLayout DRC rule deck on a GDS file and print a summary.
#   bash tools/run_drc.sh layout/rf_cs_stage.gds            # main rules (FEOL + BEOL + connectivity)
#   bash tools/run_drc.sh layout/rf_cs_stage.gds antenna    # antenna rules
#   bash tools/run_drc.sh layout/chip_top.gds density       # metal / poly density (whole die only)
# Process option (must match what you order from the fab / shuttle):
#   5 metal layers, 11 kA thick top metal, MIM option B (MIM between Metal4 and Metal5) = PDK variant D
set -eu
GDS=$(realpath "$1"); KIND=${2:-main}
TUT=$(cd "$(dirname "$0")/.." && pwd)
PDK_ROOT=${PDK_ROOT:-/root/.ciel}; PDK=${PDK:-gf180mcuD}
DECKDIR=$PDK_ROOT/$PDK/libs.tech/klayout/tech/drc
case $KIND in
  main)    DECK=$DECKDIR/gf180mcu.drc ;;
  antenna) DECK=$DECKDIR/rule_decks/antenna.drc ;;
  density) DECK=$DECKDIR/rule_decks/density.drc ;;
  *) echo "unknown check $KIND"; exit 1 ;;
esac
mkdir -p "$TUT/drc"
NAME=$(basename "$GDS" .gds)
REPORT=$TUT/drc/${NAME}_${KIND}.lyrdb
echo "DRC ($KIND) on $NAME  ->  drc/$(basename "$REPORT")"

# The antenna deck needs KLayout >= 0.30.1 (DRC function evaluate_nets). Ubuntu's package is 0.30.0, so
# for the antenna check use the newer Windows KLayout through WSL interop (paths converted with wslpath).
KL=klayout; P() { echo "$1"; }
WINKL=${WINKL:-/mnt/d/cursor/openPDK/tools/klayout/klayout_app.exe}
if [ "$KIND" = antenna ] && klayout -v | grep -q "KLayout 0\.30\.0$" && [ -x "$WINKL" ]; then
  KL=$WINKL; P() { wslpath -w "$1"; }
  echo "  (本機 KLayout 0.30.0 不支援天線規則，改用 Windows 版 $($WINKL -v | tr -d '\r'))"
fi
"$KL" -b -r "$(P "$DECK")" \
  -rd input="$(P "$GDS")" -rd report="$(P "$REPORT")" \
  -rd metal_level=5LM -rd metal_top=11K -rd mim_option=B \
  -rd feol=true -rd beol=true -rd conn_drc=true -rd offgrid=true \
  -rd run_mode=deep -rd thr=8 -rd verbose=false \
  > "$TUT/drc/${NAME}_${KIND}.log" 2>&1 || { tail -20 "$TUT/drc/${NAME}_${KIND}.log"; exit 1; }
if [ "$KIND" = density ]; then
  # the density deck logs the coverage of each layer over the whole die
  grep -oE "(Poly2|Metal[0-9]|MetalTop) ratio: [0-9.]+" "$TUT/drc/${NAME}_${KIND}.log" \
    | awk '{printf "  %-8s 覆蓋率 %5.1f %%\n", $1, $3}' | grep -v MetalTop
fi
python3 "$TUT/tools/drc_summary.py" "$REPORT"
