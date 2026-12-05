#!/bin/bash
# Chapter 5: before/after layout pictures (chapter 4 GDS vs v2), Metal1 ground fill hidden.
#   bash tools/layout_figs.sh [old.gds] [new.gds]
TUT=$(cd "$(dirname "$0")/.." && pwd)
OLD=${1:-/root/rx5g_ch5/rx5g_top_mk.gds}
NEW=${2:-/root/rx5g_ch5/rx5g_top_v2.gds}
W=/tmp/c5_lay; mkdir -p $W
for v in old new; do
  G=$OLD; [ $v = new ] && G=$NEW
  klayout -b -r $TUT/tools/layout_png.py -rd inp=$G -rd out=$W/chip_$v.png -rd w=1400 -rd hide=34/0 > /dev/null
  klayout -b -r $TUT/tools/layout_png.py -rd inp=$G -rd out=$W/lna_$v.png -rd box=20,600,660,1300 -rd w=1100 -rd hide=34/0 > /dev/null
  klayout -b -r $TUT/tools/layout_png.py -rd inp=$G -rd out=$W/mix_$v.png -rd box=770,480,930,600 -rd w=1100 -rd hide=34/0 > /dev/null
  klayout -b -r $TUT/tools/layout_png.py -rd inp=$G -rd out=$W/esd_$v.png -rd box=90,690,135,810 -rd w=600 -rd hide=34/0 > /dev/null
done
python3 - "$W" "$TUT/img" <<'P'
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from pathlib import Path
W, IMG = Path(sys.argv[1]), Path(sys.argv[2])
f = "/mnt/c/Windows/Fonts/msjh.ttc"
if Path(f).exists():
    font_manager.fontManager.addfont(f)
    plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
for key, title, size in (("chip", "全晶片", (14, 6.6)), ("lna", "LNA 區（LG / LS / LD、ESD）", (13, 7.6)),
                         ("mix", "混頻器尾端（拆 tail + R_DEG）", (13, 5.2))):
    fig, axs = plt.subplots(1, 2, figsize=size)
    for ax, v, t in zip(axs, ("old", "new"), ("第四章", "第五章 v2")):
        ax.imshow(plt.imread(W / f"{key}_{v}.png"))
        ax.set_title(f"{title}：{t}", fontsize=13)
        ax.axis("off")
    fig.tight_layout()
    fig.savefig(IMG / f"l_{key}.png", dpi=110)
    print("wrote", f"l_{key}.png")
fig, ax = plt.subplots(figsize=(4, 7))
ax.imshow(plt.imread(W / "esd_new.png")); ax.axis("off"); ax.set_title("RF ESD 二極體（v2）", fontsize=13)
fig.tight_layout(); fig.savefig(IMG / "l_esd.png", dpi=110); print("wrote l_esd.png")
P
