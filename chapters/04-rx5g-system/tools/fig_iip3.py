#!/usr/bin/env python3
"""Two-tone check: fundamental and both IM3 products vs input power (img/f2_iip3_slope.png).

Run inside the working copy:  cd /root/rx5g_work/projects/rx5g_student && python3 <tutorial>/tools/fig_iip3.py
Left: original v1.0 data (reference/data). Right: this chapter's v1.1 rerun (V_TUNE = 0.72 V).
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

IMG = Path(__file__).resolve().parents[1] / "img"


def load(path):
    it = json.load(open(path))
    pin = np.array([r["pin"] for r in it])
    return pin, {k: np.array([r[k]["dbm"] for r in it]) for k in ("fund_a", "im3_a", "im3_b")}, it[0]


fig, axs = plt.subplots(1, 2, figsize=(13, 4.6), sharey=True)
for ax, (title, path) in zip(axs, (("Original report data (v1.0)", "reference/data/sys_iip3.json"),
                                   ("This chapter, v1.1 layout, V_TUNE = 0.72 V", "data/sys_iip3.json"))):
    pin, d, r0 = load(path)
    lab = {"fund_a": "fundamental", "im3_a": f"IM3 2f1-f2 (IF {r0['im3_a']['f']/1e6:.0f} MHz)",
           "im3_b": f"IM3 2f2-f1 (IF {r0['im3_b']['f']/1e6:.0f} MHz)"}
    for k, mk in (("fund_a", "o"), ("im3_a", "s"), ("im3_b", "^")):
        s = np.polyfit(pin[:4], d[k][:4], 1)[0]
        ax.plot(pin, d[k], mk + "-", label=f"{lab[k]}   slope {s:.2f}")
    p0 = pin[0]
    xx = np.array([pin[0], pin[-1]])
    ax.plot(xx, d["im3_a"][0] + 3 * (xx - p0), "k:", lw=1, label="reference slope 3")
    ax.plot(xx, d["fund_a"][0] + (xx - p0), "k--", lw=.8, label="reference slope 1")
    ax.set(xlabel="input power per tone (dBm)", title=title)
    ax.grid(alpha=.35)
    ax.legend(fontsize=8.5, loc="lower right")
axs[0].set_ylabel("IF output (dBm)")
fig.suptitle("A real IM3 rises 3 dB per dB of input: check the slope before trusting IIP3")
fig.tight_layout()
fig.savefig(IMG / "f2_iip3_slope.png", dpi=110)
print("figure", IMG / "f2_iip3_slope.png")
