"""Chapter 6: v2 floorplan (from lay/area.json) next to the proposed v3 floorplan.
WSL:  python3 tools/floorplan_fig.py <area_v2.json> [area_v3.json] -> img/fp_v2_v3.png
Without area_v3.json the v3 panel uses the hand-drawn proposal boxes below.
"""
import json, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

GROUP = {  # block -> (colour, label group)
    "LNA": "#4e79a7", "Mixer": "#f28e2b", "VCO": "#e15759", "LO buffer": "#76b7b2",
    "LPF": "#59a14f", "Wilkinson": "#edc948", "Bias": "#b07aa1",
    "vdd18 decap": "#9c755f", "vddv decap": "#9c755f", "vdd33 decap": "#9c755f",
    "RF ESD": "#ff9da7", "Clamp": "#ff9da7",
}
SKIP = {"LG", "LS", "LD", "LT1", "LT2", "LF", "LWB", "LWC", "LNA cascode decap", "die"}

# proposed v3 (um): only the moved blocks; the rest stays where v2 has it
V3_DIE = (1460.0, 1500.0)
V3_MOVE = {
    "LPF": [1075, 440, 1315, 714],
    "Wilkinson": [1100, 862, 1414, 1360],
}
V3_PADS_RIGHT = {"lo1 GSG": (1400, 1250), "lo2 GSG": (1400, 300)}


def load(p):
    return json.load(open(p))


def draw(ax, area, die, title, pads=None):
    ax.add_patch(Rectangle((0, 0), die[0], die[1], fill=False, lw=2, ec="k"))
    used = 0.0
    for k, v in area.items():
        if k in SKIP:
            continue
        x0, y0, x1, y1 = v["box"]
        used += (x1 - x0) * (y1 - y0)
        c = GROUP.get(k, "#bab0ac")
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=c, ec="k", alpha=0.75, lw=0.8))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, k, ha="center", va="center", fontsize=7)
    for name, (x, y) in (pads or {}).items():
        ax.add_patch(Rectangle((x - 40, y - 140), 80, 280, fc="none", ec="gray", ls="--"))
        ax.text(x, y, name, rotation=90, ha="center", va="center", fontsize=6, color="gray")
    a = die[0] * die[1] / 1e6
    ax.set_title(f"{title}\n{die[0]:.0f} x {die[1]:.0f} um = {a:.2f} mm2, blocks {used/1e6:.2f} mm2 ({used/1e6/a:.0%})", fontsize=9)
    ax.set_xlim(-30, 1900); ax.set_ylim(-30, 1530); ax.set_aspect("equal")
    ax.set_xlabel("x (um)")


def main():
    v2 = load(sys.argv[1])
    die2 = (v2["die"]["w"], v2["die"]["h"])
    if len(sys.argv) > 2 and sys.argv[2]:
        v3 = load(sys.argv[2]); die3 = (v3["die"]["w"], v3["die"]["h"]); pads3 = None
    else:
        v3 = json.loads(json.dumps(v2))
        for k, b in V3_MOVE.items():
            v3[k]["box"] = b
        die3, pads3 = V3_DIE, V3_PADS_RIGHT
    fig, axs = plt.subplots(1, 2, figsize=(12, 5.6))
    draw(axs[0], v2, die2, "v2")
    draw(axs[1], v3, die3, "v3" + ("" if pads3 is None else " (proposal)"), pads3)
    out = sys.argv[3] if len(sys.argv) > 3 else "img/fp_v2_v3.png"
    fig.tight_layout(); fig.savefig(out, dpi=130)
    print("wrote", out)


if __name__ == "__main__":
    main()
