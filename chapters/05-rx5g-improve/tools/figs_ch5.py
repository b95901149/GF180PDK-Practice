#!/usr/bin/env python3
"""Figures of chapter 5 from the data/ files written by the topic tools.

    python3 tools/figs_ch5.py          (WSL; matplotlib, Microsoft JhengHei from C:\\Windows\\Fonts)
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
import numpy as np  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
D, IMG = TUT / "data", TUT / "img"
IMG.mkdir(exist_ok=True)
for f in ("/mnt/c/Windows/Fonts/msjh.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"):
    if Path(f).exists():
        font_manager.fontManager.addfont(f)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
        break
plt.rcParams.update({"axes.unicode_minus": False, "font.size": 12, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, GRAY, RED = "#2a6fdb", "#e8833a", "#8a8f98", "#c43c39"


def save(fig, name):
    fig.tight_layout()
    fig.savefig(IMG / name, dpi=150)
    plt.close(fig)
    print("wrote", name)


def jl(name):
    return [json.loads(x) for x in (D / name).read_text().splitlines() if x.strip()]


# ---- topic 1: corner CG before / after -------------------------------------------------------
lock = {(r["tag"], r["corner"], r["temp"]): r for r in jl("corner_lock.jsonl")}
corners = ["typical", "ff", "ss", "fs", "sf"]
temps = [-40.0, 27.0, 85.0]
fig, axs = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
x = np.arange(len(corners))
for ax, t in zip(axs, temps):
    b = [lock[("v11", c, t)]["cg"] for c in corners]
    a = [lock[("fix", c, t)]["cg"] for c in corners]
    ax.bar(x - 0.2, b, 0.4, color=GRAY, label="原設計（ppolyf_s）")
    ax.bar(x + 0.2, a, 0.4, color=BLUE, label="修正後（ppolyf_u_1k）")
    for i, v in enumerate(b):
        ax.text(i - 0.2, v + (0.6 if v >= 0 else -2.2), f"{v:.0f}", ha="center", fontsize=9, color="#555")
    for i, v in enumerate(a):
        ax.text(i + 0.2, v + 0.6, f"{v:.0f}", ha="center", fontsize=9, color=BLUE)
    ax.axhline(0, color="k", lw=0.6)
    ax.set_xticks(x, corners)
    ax.set_title(f"{t:g} °C")
axs[0].set_ylabel("系統轉換增益 CG（dB）")
axs[0].legend(loc="lower left", fontsize=10)
fig.suptitle("題目 1：全系統製程角（佈局後，LO 鎖在 3.600 GHz）", fontsize=13)
save(fig, "f1_corner_cg.png")

# ---- topic 1: resistor spread over corners (tools/res_char.py, l/w as in the design) ----------
r = {"ppolyf_s（RL 1 kΩ）": (1024.2, 2094.0, 149.0), "ppolyf_u_1k（l=2, w=2）": (1098.5, 1301.1, 895.8)}
fig, ax = plt.subplots(figsize=(7.5, 4))
lab = ["ff", "typical", "ss"]
for k, (name, (typ, ss, ff)) in enumerate(r.items()):
    vals = np.array([ff, typ, ss]) / typ * 100
    ax.plot(lab, vals, "o-", lw=2, color=[RED, BLUE][k], label=name)
    for xx, v in zip(lab, vals):
        ax.annotate(f"{v:.0f}%", (xx, v), textcoords="offset points", xytext=(8, -4), fontsize=10, color=[RED, BLUE][k])
ax.set_ylabel("電阻值（相對 typical，%）")
ax.set_title("同一顆電阻在三個角落的值（27 °C）")
ax.legend()
save(fig, "f1_res_corner.png")

# ---- topic 3: LVS fixes, matched devices ------------------------------------------------------
steps = ["補 MIM 標記\npoly_res=1k", "去掉 s1 標籤", "內部網路\n用標籤命名", "參數容差 1 %", "MIM 周長 P\n也給容差"]
matched = [17, 37, 49, 60, 60]
nets = [None, None, None, 5, 0]
fig, ax = plt.subplots(figsize=(9.5, 4))
ax.bar(range(len(steps)), matched, color=[GRAY] * 4 + [BLUE])
for i, v in enumerate(matched):
    ax.text(i, v + 1, f"{v}/60" + ("" if nets[i] is None else f"\n不符網路 {nets[i]}"), ha="center", fontsize=10)
ax.set_xticks(range(len(steps)), steps, fontsize=10)
ax.set_ylim(0, 75)
ax.set_ylabel("配對成功的元件數")
ax.set_title("題目 3：全晶片 LVS 一步一步收斂")
save(fig, "f3_lvs_steps.png")

# ---- topic 4: lnaout length ---------------------------------------------------------------------
rows = sorted([r for r in jl("corner_sys.jsonl") if r.get("tag") == "lnaout"], key=lambda r: r["lnaout_scale"])
fig, ax = plt.subplots(figsize=(7, 4))
xs = [r["lnaout_scale"] * 754 for r in rows]
ax.plot(xs, [r["cg"] for r in rows], "o-", color=BLUE, lw=2, label="系統 CG")
ax.plot(xs, [r["g_lna"] for r in rows], "s--", color=ORANGE, lw=1.5, label="LNA 部分")
ax.set_xlabel("lnaout 走線長度（µm，RLC 等比例縮放）")
ax.set_ylabel("dB")
ax.set_ylim(15, 32)
ax.set_title("題目 4：縮短 LNA → 混頻器走線的效益")
ax.legend()
save(fig, "f4_lnaout.png")

# ---- topic 5: ESD size ---------------------------------------------------------------------------
e21 = json.loads((D / "esd_lna_cex0.21.json").read_text())
e27 = json.loads((D / "esd_lna_cex0.27.json").read_text())
fig, axs = plt.subplots(1, 2, figsize=(11, 4))
L = [r["L"] for r in e21]
axs[0].plot(L, [r["worst_s11_in_band"] for r in e21], "o-", color=GRAY, lw=2, label="C_EX 0.21 pF")
axs[0].plot([e27[0]["L"]], [e27[0]["worst_s11_in_band"]], "*", ms=16, color=BLUE, label="C_EX 0.27 pF（重調）")
axs[0].axhline(-10, color=RED, ls=":", lw=1.5)
axs[0].set_xlabel("ESD 二極體長度 L（µm，寬 1 µm）")
axs[0].set_ylabel("六角落最差 S11（3.3–3.8 GHz，dB）")
axs[0].legend()
axs[1].plot(L, [r["typ_nf"] for r in e21], "o-", color=GRAY, lw=2, label="C_EX 0.21 pF")
axs[1].plot([e27[0]["L"]], [e27[0]["typ_nf"]], "*", ms=16, color=BLUE, label="C_EX 0.27 pF")
axs[1].set_xlabel("ESD 二極體長度 L（µm）")
axs[1].set_ylabel("typical NF @ 3.5 GHz（dB）")
axs[1].legend()
fig.suptitle("題目 5：RF 輸入雙二極體 ESD 的代價", fontsize=13)
save(fig, "f5_esd.png")

# ---- topic 6: IRR vs LO phase error ---------------------------------------------------------------
iq = json.loads((D / "iq_tb.json").read_text())
th = np.linspace(0.3, 6, 100)
fig, ax = plt.subplots(figsize=(7.5, 4.2))
for da, c in ((0.0, BLUE), (0.05, ORANGE)):
    ax.plot(th, 10 * np.log10(4 / (da ** 2 + np.radians(th) ** 2)), color=c, lw=1.5, ls="--",
            label=f"理論，振幅誤差 {da*100:.0f} %")
    pts = [r for r in iq if r["da"] == da and r["dphi"] > 0] + ([r for r in iq if r["da"] == da and r["dphi"] == 0] if da else [])
    for r in pts:
        ax.plot(max(r["dphi"], 0.3), r["irr"], "o", ms=9, color=c)
ax.axhline(1.3, color=RED, lw=1.5, label="單顆混頻器（I only）1.3 dB")
ax.set_xlabel("Q 路 LO 相位誤差（度）")
ax.set_ylabel("鏡像抑制比 IRR（dB）")
ax.set_title("題目 6：I/Q 混頻器的鏡像抑制（點 = 電路模擬）")
ax.legend(fontsize=10)
save(fig, "f6_iq.png")

# ---- topic 7: linearity options ---------------------------------------------------------------------
lin = {r["name"]: r for r in jl("lin_tb.jsonl")}
fig, axs = plt.subplots(1, 2, figsize=(12, 4.3))
pins = [-45, -40, -35]
for nm, c, lab in (("base", GRAY, "原設計"), ("rdeg200", BLUE, "R_deg 200 Ω")):
    r = lin[nm]
    xx = np.linspace(-50, -5, 10)
    f0 = r["fund"][1] + (xx + 40)
    i0 = r["im3"][1] + 3 * (xx + 40)
    axs[0].plot(pins, r["fund"], "o", color=c)
    axs[0].plot(pins, r["im3"], "s", color=c)
    axs[0].plot(xx, f0, "-", color=c, lw=1.2, label=f"{lab}：IIP3 {r['iip3']:.1f} dBm")
    axs[0].plot(xx, i0, "--", color=c, lw=1.2)
axs[0].set_xlabel("每音輸入功率（dBm）")
axs[0].set_ylabel("IF 輸出（dBm）")
axs[0].set_ylim(-110, 10)
axs[0].set_title("雙音測試（實線基頻斜率 1、虛線 IM3 斜率 3）")
axs[0].legend(fontsize=10)
opts = [("base", "原設計"), ("rdeg100", "R_deg 100"), ("rdeg200", "R_deg 200"), ("rdeg300", "R_deg 300"), ("rsh300", "lnaout 分流 300")]
for nm, lab in opts:
    r = lin[nm]
    c = BLUE if nm == "rdeg200" else (ORANGE if nm.startswith("rsh") else GRAY)
    axs[1].plot(r["cg"], r["iip3"], "o", ms=10, color=c)
    axs[1].annotate(lab, (r["cg"], r["iip3"]), textcoords="offset points", xytext=(6, 6), fontsize=10)
axs[1].axhline(-10, color=RED, ls=":", lw=1.5)
axs[1].set_xlabel("轉換增益 CG（dB）")
axs[1].set_ylabel("IIP3（dBm）")
axs[1].set_title("增益與線性度的取捨（typical 27 °C）")
save(fig, "f7_lin.png")


# ---- v2: post-layout corners, topic-1 fix vs v2 ------------------------------------------------
lk = {(r["tag"], r["corner"], r["temp"]): r for r in jl("corner_lock.jsonl")}
conds = [(c, t) for c in ("typical", "ff", "ss", "fs", "sf") for t in (-40.0, 27.0, 85.0)]
if all(("v2", c, t) in lk for c, t in conds):
    x = np.arange(len(conds))
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.bar(x - 0.2, [lk[("fix", c, t)]["cg"] for c, t in conds], 0.4, color=GRAY, label="題目 1 修正後（舊電感、無 R_DEG）")
    ax.bar(x + 0.2, [lk[("v2", c, t)]["cg"] for c, t in conds], 0.4, color=BLUE, label="v2 佈局後")
    ax.axhline(25, color=RED, ls="--", lw=1.2, label="規格 25 dB")
    ax.set_xticks(x, [f"{c}\n{t:g}°C" for c, t in conds], fontsize=9)
    ax.set_ylabel("系統轉換增益 CG (dB)")
    ax.set_ylim(0, 36)
    ax.legend(loc="upper right", fontsize=10, ncol=3)
    ax.set_title("全系統 15 個角落（LO 鎖在 3.600 GHz）")
    save(fig, "f10_v2_corners.png")
