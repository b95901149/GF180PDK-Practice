#!/usr/bin/env python3
"""Figures of chapter 7 (RX-5G v3.1), matplotlib only.

    MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- python3 /mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/tools/figs_ch7.py

Writes img/f_hbm.png, f_lo.png, b_esd_v31.png, f_area.png.  Style/helpers are shared with chapter 6.
"""
import json
import sys
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]
V3 = TUT.parent / "rx5g_v3_tutorial"
sys.path.insert(0, str(V3 / "tools"))
from schem_ch6 import (A, B, BLUE, GRAY, GREEN, K, L, LBLUE, LGRAY, LRED, ORANGE, RED, T, np, plt)  # noqa: E402

DATA, IMG = TUT / "data", TUT / "img"
IMG.mkdir(exist_ok=True)


def jload(p):
    return json.loads(Path(p).read_text())


def save(fig, name):
    fig.savefig(IMG / name, dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", name)


# ============================================================ 1. HBM peak pad voltage ============
def fig_hbm():
    d = jload(DATA / "hbm_v31.json")
    cases = d["cases"]
    fig, axs = plt.subplots(1, 2, figsize=(13.5, 5.6), gridspec_kw=dict(width_ratios=[1.6, 1]))
    ax = axs[0]
    order = [(c, t, u) for c in ("typical", "ss") for (t, u) in (("v3", 100.0), ("v31", 100.0), ("v31", 200.0))]
    lab = {("v3", 100.0): "v3 假設\n（100 µm）", ("v31", 100.0): "v3.1 實際佈局\n（100 µm）", ("v31", 200.0): "v3.1 實際佈局\n（200 µm）"}
    col = {"v3": GRAY, "v31": BLUE}
    for i, (c, t, u) in enumerate(order):
        r = next(x for x in cases if x["corner"] == c and x["tag"] == t and x["diode_um"] == u)
        col_ = col[t] if u == 100.0 else GREEN
        xp = i + (i // 3) * 0.6
        ax.bar(xp - 0.19, r["vpad_pk"], 0.36, color=col_, label=None)
        ax.bar(xp + 0.19, r["vg1_pk"], 0.36, color="white", edgecolor=col_, hatch="///", lw=1.2)
        ax.text(xp - 0.19, r["vpad_pk"] + 0.1, f"{r['vpad_pk']:.2f}", ha="center", fontsize=9)
        ax.text(xp + 0.19, r["vg1_pk"] + 0.1, f"{r['vg1_pk']:.2f}", ha="center", fontsize=9)
        ax.text(xp, -1.35, lab[(t, u)], ha="center", va="top", fontsize=8.5)
    ax.text(1, -2.55, "typ 27 °C", ha="center", fontsize=10.5, weight="bold")
    ax.text(4.6, -2.55, "ss 85 °C", ha="center", fontsize=10.5, weight="bold")
    ax.set_xticks([])
    ax.axhline(6.5, color=K, ls="--", lw=1.5, label="假設上限 6.5 V")
    ax.bar([], [], color=BLUE, label="RF 焊墊峰值電壓"), ax.bar([0], [0], color="white", edgecolor=BLUE, hatch="///", label="LNA 閘極 Vg1")
    ax.set_ylim(0, 11.5), ax.set_ylabel("HBM 峰值電壓 (V)"), ax.grid(axis="y", alpha=0.3), ax.legend(loc="upper right", fontsize=9)
    ax.set_title("(a) RF 焊墊", fontsize=12)
    ax = axs[1]
    pad = d["vdd18_pad"]
    for i, c in enumerate(("typical", "ss")):
        for j, (w, cc) in enumerate(((6.0, BLUE), (12.0, GREEN))):
            r = next(x for x in pad if x["corner"] == c and x["casc_w"] == w)
            xp = i + (j - 0.5) * 0.38
            ax.bar(xp, r["vpad_pk"], 0.36, color=cc, label=f"疊接 W = {w:g} µm" if i == 0 else None)
            ax.text(xp, r["vpad_pk"] + 0.2, f"{r['vpad_pk']:.1f}", ha="center", fontsize=9.5)
    ax.axhline(6.5, color=K, ls="--", lw=1.5, label="假設上限 6.5 V")
    ax.set_xticks([0, 1], ["typ 27 °C", "ss 85 °C"]), ax.set_ylim(0, 20)
    ax.set_ylabel("vdd18 焊墊峰值電壓 (V)"), ax.grid(axis="y", alpha=0.3), ax.legend(loc="upper left", fontsize=9)
    ax.set_title("(b) vdd18 焊墊", fontsize=12)
    save(fig, "f_hbm.png")


# ============================================================ 2. LO buffer output ================
def fig_lo():
    files = [("lo_out_typ.json", "typ 27 °C", BLUE), ("lo_out_ss85.json", "ss 85 °C", RED), ("lo_out_ff-40.json", "ff -40 °C", GREEN)]
    rows = [(n, c, jload(DATA / f)) for f, n, c in files]
    fig, axs = plt.subplots(1, 3, figsize=(13.5, 4.6))
    x = np.arange(3)
    for k, (key, ylab) in enumerate((("p_lo{}_dBm", "輸出功率 (dBm)"), ("h2_lo{}_dBc", "二次諧波 (dBc)"), ("s22_lo{}_dB", "S22 (dB)"))):
        ax = axs[k]
        for m in (1, 2):
            v = [r[key.format(m)] for _, _, r in rows]
            xs = x + (m - 1.5) * 0.36
            ax.bar(xs, v, 0.34, color=[c for _, c, _ in rows], alpha=1.0 if m == 1 else 0.55, hatch="" if m == 1 else "//",
                   edgecolor="white" if m == 1 else K, lw=0.6)
            for xx, vv in zip(xs, v):
                ax.text(xx, vv - 0.3 if vv < 0 else vv + 0.3, f"{vv:.1f}", ha="center", va="top" if vv < 0 else "bottom", fontsize=8.5)
        ax.set_xticks(x, [n for n, _, _ in rows], fontsize=9.5)
        ax.set_ylabel(ylab), ax.grid(axis="y", alpha=0.3)
        lo = min(r[key.format(m)] for _, _, r in rows for m in (1, 2))
        ax.set_ylim(lo * 1.2, 0)
    axs[2].axhline(-10, color=K, ls="--", lw=1.4, label="需求 -10 dB")
    axs[2].legend(loc="lower right", fontsize=9)
    fig.subplots_adjust(wspace=0.32)
    axs[2].set_ylim(-20, 0)
    axs[0].bar([], [], color=GRAY, label="LO1"), axs[0].bar([], [], color=GRAY, alpha=0.55, hatch="//", edgecolor=K, label="LO2")
    axs[0].legend(loc="lower right", fontsize=9)
    save(fig, "f_lo.png")


# ============================================================ 3. ESD path block diagram ==========
def fig_esd():
    d = jload(DATA / "hbm_v31.json")
    r1, r2 = d["vdd18_pad"][0]["r1"], d["vdd18_pad"][0]["r2"]
    rseg = 4 * 0.09 * 24.75 / 2.5
    fig, ax = plt.subplots(figsize=(14, 6.4))
    ax.set_xlim(0, 14), ax.set_ylim(0, 6.4), ax.axis("off")
    y = 4.9
    B(ax, 0.9, y, 1.5, 0.9, "RF 焊墊", fc=LBLUE, ec=BLUE)
    B(ax, 3.0, y, 1.9, 1.0, "pd2nw 二極體\n100 µm", fc=LGRAY)
    B(ax, 5.3, y, 1.9, 1.0, f"2.5 µm 細線\n4 段\n約 {rseg:.1f} Ω", fc=LRED, ec=RED, tc=RED)
    B(ax, 7.5, y, 1.8, 1.0, f"10 µm 粗線\n{d['r_run_v31']:.2f} Ω", fc="white")
    B(ax, 9.5, y, 1.7, 1.0, "vdd18\n垂直匯流排", fc=LGRAY)
    B(ax, 11.4, y, 1.7, 1.0, f"箝位支路\n{d['r_cl_v31']:.2f} Ω", fc="white")
    B(ax, 13.1, y, 1.4, 1.0, "BigFET\n2000 µm", fc=LGRAY)
    for a, b in ((1.65, 2.05), (3.95, 4.35), (6.25, 6.6), (8.4, 8.65), (10.35, 10.55), (12.25, 12.4)):
        A(ax, (a, y), (b, y))
    L(ax, (13.1, y - 0.5), (13.1, 3.5))
    B(ax, 13.1, 3.0, 1.5, 0.9, f"接地回路\n{d['r_gnd_v31']:.2f} Ω", fc="white")
    A(ax, (13.1, 2.55), (13.1, 1.95))
    B(ax, 13.1, 1.5, 1.5, 0.8, "gnd_rf 焊墊", fc=LBLUE, ec=BLUE)
    L(ax, (9.5, y - 0.5), (9.5, 3.5))
    B(ax, 9.5, 3.0, 1.8, 0.9, "去耦電容組\n80 pF", fc=LGRAY, ls="--")
    T(ax, 4.9, 3.6, f"RF 路徑：二極體到立管：v3 是 2.5 µm 細線 {d["r_run_v3"]:.2f} Ω，v3.1 加寬成 10 µm 為 {d["r_run_v31"]:.2f} Ω", c=K, size=10.5, ha="left")
    # vdd18 pad path
    y2 = 1.5
    B(ax, 0.9, y2, 1.5, 0.9, "vdd18 焊墊", fc=LBLUE, ec=BLUE)
    B(ax, 3.0, y2, 1.3, 0.8, f"r1\n{r1:.2f} Ω", fc="white")
    B(ax, 5.0, y2, 1.9, 0.9, "去耦電容組\n80 pF", fc=LGRAY)
    B(ax, 7.3, y2, 1.9, 1.0, f"r2：約 500 µm\n6 µm Metal4\n約 {r2:.1f} Ω", fc=LRED, ec=RED, tc=RED)
    B(ax, 9.5, y2, 1.7, 0.8, "箝位", fc=LGRAY)
    for a, b in ((1.65, 2.35), (3.65, 4.05), (5.95, 6.3), (8.25, 8.65)):
        A(ax, (a, y2), (b, y2))
    A(ax, (10.35, y2), (12.35, y2), c=GRAY, ls="--")
    T(ax, 0.2, 0.55, f"vdd18 焊墊路徑：r1 {r1:.2f} Ω，r2 {r2:.1f} Ω（紅色為主要電阻；r2 隨疊接 W 與角落改變，此處取 typ、W = 6 µm）", ha="left", size=10)
    save(fig, "b_esd_v31.png")


# ============================================================ 4. die area ========================
def fig_area():
    a2 = jload(V3 / "data" / "area_v2.json")["die"]["area_um2"] / 1e6
    a3 = jload(V3 / "data" / "area_v3.json")["die"]["area_um2"] / 1e6
    p = DATA / "area_v31.json"
    a31 = jload(p)["die"]["area_um2"] / 1e6 if p.exists() else 1460 * 1365 / 1e6
    vals = [a2, a3, a31]
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    ax.bar(range(3), vals, 0.55, color=[GRAY, ORANGE, GREEN])
    for i, v in enumerate(vals):
        ax.text(i, v + 0.04, f"{v:.3f} mm²", ha="center", fontsize=11, weight="bold", bbox=dict(fc="white", ec="none", pad=1))
    ax.axhline(2.0, color=K, ls="--", lw=1.5, label="目標 2.0 mm²")
    ax.legend(loc="upper right", fontsize=10)
    ax.set_xticks(range(3), ["v2\n（第 5 章）", "v3\n（第 6 章）", "v3.1\n1460 × 1365 µm"])
    ax.set_ylabel("晶粒面積 (mm²)"), ax.set_ylim(0, 3.2), ax.grid(axis="y", alpha=0.3)
    save(fig, "f_area.png")


if __name__ == "__main__":
    fig_hbm()
    fig_lo()
    fig_esd()
    fig_area()
