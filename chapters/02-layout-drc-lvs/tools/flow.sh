#!/bin/bash
# Whole tape-out flow for the tutorial chip, inside WSL:
#   cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial && bash tools/flow.sh
# Step 1 (transistor from gLayout) runs on Windows; it is skipped when layout/m1_nfet.gds already exists.
set -eu
cd "$(dirname "$0")/.."
export PDK_ROOT=${PDK_ROOT:-/root/.ciel} PDK=${PDK:-gf180mcuD}
FILL=$PDK_ROOT/$PDK/libs.tech/klayout/tech/drc/filler_generation/fill_all.rb
GLAYOUT_PY=/mnt/d/cursor/openPDK/tools/glayout-venv/python.exe
say() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }

say "1. 電晶體（gLayout）"
if [ ! -f layout/m1_nfet.gds ]; then
  (cd tools && PYTHONWARNINGS=ignore "$GLAYOUT_PY" gen_fet.py 2>/dev/null)
else
  echo "layout/m1_nfet.gds 已存在，略過（要重做就先刪掉它）"
fi

say "2. 組裝電路方塊 rf_cs_stage（MIM、繞線、天線二極體、接腳）"
klayout -b -r tools/assemble.py
say "3. 電路方塊 DRC"
bash tools/run_drc.sh layout/rf_cs_stage.gds main
say "4. 電路方塊 LVS（對照 Xschem 電路圖）"
bash tools/run_lvs.sh

say "5. 晶片頂層：pad、地線環、偏壓線"
klayout -b -r tools/chip_top.py
say "6. Seal ring"
klayout -b -r tools/add_sealring.py -rd input=layout/chip_top_nofill.gds -rd output=layout/chip_top_seal.gds -rd w=600 -rd h=440
say "7. 填充前的密度檢查（預期會失敗）"
bash tools/run_drc.sh layout/chip_top_seal.gds density || true
say "8. 金屬／多晶矽／COMP 填充（fill）"
klayout -b -r "$FILL" -rd input=layout/chip_top_seal.gds -rd output=layout/chip_top.gds | tail -1

say "9. 最終簽核（sign-off）DRC：主規則、密度、天線"
bash tools/run_drc.sh layout/chip_top.gds main
bash tools/run_drc.sh layout/chip_top.gds density
bash tools/run_drc.sh layout/chip_top.gds antenna

say "完成：送廠檔案 layout/chip_top.gds"
ls -l layout/chip_top.gds
sha256sum layout/chip_top.gds | tee layout/chip_top.gds.sha256
