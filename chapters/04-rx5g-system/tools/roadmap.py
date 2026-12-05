#!/usr/bin/env python3
"""Draw the project roadmap of chapter 4 (img/f0_roadmap.png)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

for f in ("Noto Sans CJK TC", "Noto Sans CJK JP"):
    plt.rcParams["font.sans-serif"] = [f] + plt.rcParams["font.sans-serif"]
IMG = Path(__file__).resolve().parents[1] / "img"

STEPS = [
    ("1", "規格與\n頻率規劃", "n78、low-IF\nf_LO = 3.6 GHz", "C0"),
    ("2", "系統預算", "Friis NF\n串接 IIP3", "C0"),
    ("3", "架構與\n電源規劃", "6 個方塊\n3 組電源", "C0"),
    ("4", "單一數值來源", "design.py\n網表與佈局共用", "C1"),
    ("5", "區塊設計\n與測試平台", "LNA、混頻器、VCO\nLO 鏈、偏壓", "C1"),
    ("6", "系統組裝\n（佈局前）", "轉換增益\n30.1 dB", "C1"),
    ("7", "全晶片佈局", "gLayout + KLayout\n1.86 × 1.50 mm", "C2"),
    ("8", "DRC、LVS-lite", "0 markers\n0 短路／斷路", "C2"),
    ("9", "寄生抽出", "routes.json\n53 段 R-L-C", "C2"),
    ("10", "佈局後模擬\n與除錯", "12.3 → 23.8 dB\n（增益崩潰修正）", "C3"),
    ("11", "系統指標", "P1dB、IIP3\nSSB NF、相位雜訊", "C3"),
    ("12", "製程角、報告\n與交接", "corner、PDF\nHANDOFF.md", "C3"),
]


def main():
    fig, ax = plt.subplots(figsize=(16, 7.2))
    ax.set(xlim=(0, 16), ylim=(-0.9, 6.4))
    ax.axis("off")
    pos = []
    for i, (n, title, sub, c) in enumerate(STEPS):
        row, col = divmod(i, 6)
        x = 0.4 + col * 2.6 if row == 0 else 0.4 + (5 - col) * 2.6
        y = 3.7 if row == 0 else 0.5
        pos.append((x, y))
        ax.add_patch(FancyBboxPatch((x, y), 2.1, 2.1, boxstyle="round,pad=0.05,rounding_size=0.15",
                                    fc=matplotlib.colors.to_rgba(c, 0.13), ec=c, lw=2))
        ax.text(x + 0.15, y + 1.88, n, fontsize=13, fontweight="bold", color=c, va="top")
        ax.text(x + 1.05, y + 1.35, title, ha="center", va="center", fontsize=12.5, fontweight="bold")
        ax.text(x + 1.05, y + 0.45, sub, ha="center", va="center", fontsize=9.5, color="0.25")
    for i in range(len(pos) - 1):
        (x1, y1), (x2, y2) = pos[i], pos[i + 1]
        if y1 == y2:
            a, b = ((x1 + 2.15, y1 + 1.05), (x2 - 0.05, y2 + 1.05)) if x2 > x1 else ((x1 - 0.05, y1 + 1.05), (x2 + 2.15, y2 + 1.05))
        else:
            a, b = (x1 + 1.05, y1 - 0.05), (x2 + 1.05, y2 + 2.15)
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=16, lw=1.6, color="0.35"))
    # feedback loops: post-layout debug goes back either to the values (step 5) or to the layout (step 7)
    (x10, y10), (x5, y5), (x7, y7) = pos[9], pos[4], pos[6]
    ax.add_patch(FancyArrowPatch((x10 + 1.6, y10 + 2.15), (x5 + 0.5, y5 - 0.05), arrowstyle="-|>",
                                 connectionstyle="arc3,rad=-0.15", mutation_scale=14, lw=1.4, color="C3", ls="--"))
    ax.text((x10 + x5) / 2 + 1.2, 3.05, "修改數值（design.py）", color="C3", fontsize=10.5, ha="center")
    ax.add_patch(FancyArrowPatch((x10 + 1.05, y10 - 0.05), (x7 + 1.05, y7 - 0.05), arrowstyle="-|>",
                                 connectionstyle="arc3,rad=0.12", mutation_scale=14, lw=1.4, color="C3", ls="--"))
    ax.text((x10 + x7) / 2 + 1.05, -0.55, "修改佈局（layout_top.py）", color="C3", fontsize=10.5, ha="center")
    for c, t, x in (("C0", "規劃", 0.4), ("C1", "電路設計", 2.6), ("C2", "實體設計", 5.2), ("C3", "驗證與收尾", 8.2)):
        ax.add_patch(FancyBboxPatch((x, 6.02), 0.3, 0.25, boxstyle="round,pad=0.01", fc=matplotlib.colors.to_rgba(c, .3), ec=c))
        ax.text(x + 0.42, 6.14, t, va="center", fontsize=11)
    fig.tight_layout()
    fig.savefig(IMG / "f0_roadmap.png", dpi=120)
    print("figure img/f0_roadmap.png")


if __name__ == "__main__":
    main()
