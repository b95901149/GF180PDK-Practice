#!/usr/bin/env python3
"""Data plots of chapter 6 (RX-5G v3), matplotlib only.

    MSYS_NO_PATHCONV=1 wsl -d Ubuntu -- bash -c 'cd /mnt/d/cursor/openPDK/docs/rx5g_v3_tutorial && python3 tools/figs_ch6.py'

Writes img/f_rdeg.png, f_nf_steps.png, f_clamp.png, f_area.png and (when v3-layout rows exist)
f_corners_v3.png.  Block diagrams / schematics are in schem_ch6.py (run it separately).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matplotlib.ticker import FuncFormatter  # noqa: E402
from schem_ch6 import (BLUE, DATA, GRAY, GREEN, IMG, K, ORANGE, RED, jl, plt, save, patches, np)  # noqa: E402

V2_LOCK = Path(__file__).resolve().parents[2] / "rx5g_improve_tutorial" / "data" / "corner_lock.jsonl"


def jload(name):
    return json.loads((DATA / name).read_text())


# ================================================================ 2. R_DEG sweep ================
def fig_rdeg():
    rows = jl(DATA / "rdeg_sweep.jsonl")
    v3 = [r for r in jl(DATA / "corner_lock.jsonl") if r["tag"] == "v3r180"]
    v2 = [r for r in jl(V2_LOCK) if r["tag"] == "v2"]
    t = lambda rs: next(r["cg"] for r in rs if r["corner"] == "typical" and r["temp"] == 27.0)
    cg2, cg3 = t(v2), t(v3)
    w2, w3 = min(r["cg"] for r in v2), min(r["cg"] for r in v3)
    fig, axs = plt.subplots(1, 2, figsize=(13.5, 5.6))
    sty = {"typical": ("typ 27 °C", BLUE, "o"), "ss": ("ss 85 °C", RED, "s"), "ff": ("ff -40 °C", GREEN, "^")}
    for key, (lab, c, mk) in sty.items():
        pts = sorted((r["rdeg"], r["cg"], r["iip3"]) for r in rows if r["corner"] == key)
        x, cg, ip = zip(*pts)
        axs[0].plot(x, cg, mk + "-", color=c, label=lab, lw=2 if key == "typical" else 1.4)
        axs[1].plot(x, ip, mk + "-", color=c, label=lab, lw=2 if key == "typical" else 1.4)
    ax = axs[0]
    ax.set_title("(a) 單獨混頻器測試台：增益隨 R_DEG 上升而下降", fontsize=12)
    ax.set_xlabel("R_DEG (Ω)"), ax.set_ylabel("轉換增益 CG（板上測試台）(dB)")
    ax.set_ylim(16.0, 27.6)
    ax.legend(loc="center right", bbox_to_anchor=(0.99, 0.62)), ax.grid(alpha=0.3)
    ax.text(0.03, 0.03, "整條 RF 鏈鎖頻模擬（typ）：\n"
            f"v2（200 Ω）{cg2:.2f} dB → v3（180 Ω）{cg3:.2f} dB（目標 >= 25）\n"
            f"15 角落最差：v2 {w2:.2f} → v3 {w3:.2f} dB（ss 85 °C）",
            transform=ax.transAxes, fontsize=10, va="bottom",
            bbox=dict(boxstyle="round", fc="#e6efff", ec=BLUE))
    ax = axs[1]
    ax.set_title("(b) IIP3 隨 R_DEG 上升而變好，但 ff -40 °C 餘裕最小", fontsize=12)
    ax.axhline(-11, color=K, ls="--", lw=1.4)
    ax.text(150.5, -11.03, "規格 -11 dBm", va="top", fontsize=10)
    ax.axhspan(-13, -11, color=RED, alpha=0.07)
    ff180 = next(r["iip3"] for r in rows if r["rdeg"] == 180 and r["corner"] == "ff")
    ax.annotate(f"ff -40 °C 在 180 Ω：{ff180:.2f} dBm\n（只過 {ff180 + 11:.2f} dB，再小就不合格）",
                (180, ff180), xytext=(150.5, -8.5), va="top", fontsize=9.5, color=GREEN,
                arrowprops=dict(arrowstyle="-|>", color=GREEN))
    ax.set_xlabel("R_DEG (Ω)"), ax.set_ylabel("IIP3 (dBm)")
    ax.set_ylim(-12.4, -8.2), ax.grid(alpha=0.3), ax.legend(loc="lower right")
    for a in axs:
        a.axvline(180, color=ORANGE, lw=2.2, alpha=0.8)
        a.axvline(200, color=GRAY, lw=1.2, ls=":")
        a.set_xlim(148, 202)
    axs[0].text(180.8, axs[0].get_ylim()[1] - 0.15, "選 180 Ω", color=ORANGE, fontsize=11, weight="bold", va="top")
    axs[0].text(199.3, axs[0].get_ylim()[1] - 0.15, "v2", color=GRAY, fontsize=10, va="top", ha="right")
    save(fig, "f_rdeg.png")


# ================================================================ 5. NF waterfall ===============
def fig_nf_steps():
    nf = jload("nf_v2.json")
    it = nf["itemized_hand_calc"]
    dc = jload("nf_decomp_v2.json")
    hand = nf["hand_nf_dB"]
    sc = (2.11, 1.41)  # asymmetric 1-sigma from nf_v2.json text
    fig, axs = plt.subplots(1, 2, figsize=(13.8, 5.8), gridspec_kw=dict(width_ratios=[1.45, 1]))
    ax = axs[0]
    a, b, c = it["lna_alone_dB"], it["plus_image_folding_dB"], it["plus_mixer_dB"]
    ax.bar(0, a, color=BLUE, width=0.6)
    ax.bar(1, b - a, bottom=a, color=ORANGE, width=0.6)
    ax.bar(2, c - b, bottom=b, color=RED, width=0.6)
    ax.bar(3, c, color=GRAY, width=0.6)
    ax.errorbar(3, c, yerr=[[c - hand["low"]], [hand["high"] - c]], color=K, capsize=6, lw=1.6)
    ax.bar(4, nf["sim_nf_ssb_dB"], color=GREEN, width=0.6)
    ax.errorbar(4, nf["sim_nf_ssb_dB"], yerr=[[sc[0]], [sc[1]]], color=K, capsize=6, lw=1.6)
    for x, y, s in ((0, a / 2, f"{a:.2f}"), (1, (a + b) / 2, f"+{b - a:.2f}\n鏡像摺疊"), (2, (b + c) / 2, f"+{c - b:.2f}\n混頻器"),
                    (3, 1.5, f"{c:.2f}"), (4, 1.5, f"{nf['sim_nf_ssb_dB']:.2f}")):
        ax.text(x, y, s, ha="center", va="center", color="white", fontsize=11, weight="bold")
    ax.axhline(nf["sim_nf_if_lna_noise_fully_injected_dB"], color=RED, ls="--", lw=1.3)
    ax.text(-0.35, nf["sim_nf_if_lna_noise_fully_injected_dB"] + 0.12,
            f"LNA 雜訊完整注入的模擬 {nf['sim_nf_if_lna_noise_fully_injected_dB']:.2f} dB", color=RED, ha="left", fontsize=9.5)
    ax.set_xticks(range(5), ["LNA 單獨\n(SP)", "＋鏡像\n摺疊", "＋混頻器", "手算合計\n（範圍：LO 開關\n雜訊 0–100 %）", "瞬態模擬\n（±1σ 散布）"])
    ax.set_ylabel("SSB 噪音指數 (dB)"), ax.set_ylim(0, 10.2), ax.grid(axis="y", alpha=0.3)
    ax.set_title("(a) 逐項手算 vs 模擬（v2，R_DEG 200 Ω，typ，RF 3.5 GHz）", fontsize=12)
    ax2 = axs[1]
    names = ["手算", "模擬"]
    chain = [it["plus_image_folding_dB"], dc["F_lna_chain"]]
    chain = [10 ** (chain[0] / 10), dc["F_lna_chain"]]
    mix = [nf["sim_decomposition"]["hand_mixer_term_F"], dc["mixer_term"]]
    ax2.bar(names, chain, color=ORANGE, width=0.5, label="訊號源 + LNA 鏈（含鏡像）")
    ax2.bar(names, mix, bottom=chain, color=RED, width=0.5, label="混頻器項")
    for i in range(2):
        ax2.text(i, chain[i] / 2, f"{chain[i]:.2f}", ha="center", color="white", fontsize=11, weight="bold")
        ax2.text(i, chain[i] + mix[i] / 2, f"{mix[i]:.2f}", ha="center", color="white", fontsize=11, weight="bold")
        ax2.text(i, chain[i] + mix[i] + 0.1, f"F = {chain[i] + mix[i]:.2f}\n（{10 * np.log10(chain[i] + mix[i]):.2f} dB）", ha="center", fontsize=10)
    ax2.set_ylim(0, 6.6), ax2.set_ylabel("噪音因數 F（倍）"), ax2.grid(axis="y", alpha=0.3)
    ax2.legend(loc="upper center", fontsize=9, bbox_to_anchor=(0.5, -0.06), ncol=1)
    ax2.set_title("(b) 為什麼剛好吻合：兩個誤差互相抵消", fontsize=12)
    fig.text(0.5, -0.08,
             f"模擬的 LNA 鏈偏低 {abs(nf['gap_dB']['lna_chain_sim_minus_hand']):.2f} dB（暫態模擬少注入 LNA 的雜訊），混頻器項偏高 "
             f"{nf['gap_dB']['mixer_term_sim_minus_hand_F']:.2f}（F 差）；兩者相抵，總差距只有 {nf['gap_dB']['total_sim_minus_hand']:.2f} dB。\n"
             f"把 LNA 雜訊補足後模擬變成 {nf['sim_nf_if_lna_noise_fully_injected_dB']:.2f} dB，落在手算範圍的上緣——吻合有一部分是巧合。",
             ha="center", fontsize=10.5, color=RED)
    save(fig, "f_nf_steps.png")


# ================================================================ 8. clamp ======================
def fig_clamp():
    hbm = jload("clamp_hbm.json")
    ramp = jload("clamp_ramp.json")
    extra = jload("clamp_extra.json")
    leak = jload("clamp_leak.json")
    fig, axs = plt.subplots(1, 3, figsize=(17, 5.6))
    ax = axs[0]
    limit = 6.5
    cfg = [("near", 20, GREEN, "o", "近 / 20 µm（選用）"), ("far", 20, BLUE, "s", "遠 / 20 µm"),
           ("near", 2.5, ORANGE, "^", "近 / 2.5 µm"), ("far", 2.5, RED, "v", "遠 / 2.5 µm")]
    for loc, st, c, mk, lab in cfg:
        pts = sorted((d["wbig"], d["vdiode_pk"]) for d in hbm if d["loc"] == loc and d["strap_w"] == st and d["wbig"] > 0)
        ax.plot(*zip(*pts), mk + "-", color=c, label=lab, lw=2 if lab.endswith("選用）") else 1.4)
    for st, ls in ((20, "-."),):
        v = next(d["vdiode_pk"] for d in hbm if d["wbig"] == 0 and d["strap_w"] == st)
        ax.axhline(v, color=GRAY, ls=ls, lw=1.2)
        ax.text(4050, v + 0.12, f"無箝位：約 {v:.1f} V（匯流排 2.5 / 20 µm 皆相同）", ha="right", fontsize=9.5, color=GRAY)
    ax.axhline(limit, color=K, ls="--", lw=1.5)
    ax.text(4100, limit + 0.12, "假設上限 6.5 V（初估 6–7 V，待查 PDK）", fontsize=9.5, ha="right")
    ax.plot([2000], [next(d["vdiode_pk"] for d in hbm if d["wbig"] == 2000 and d["loc"] == "near" and d["strap_w"] == 20)], "*",
            color=K, ms=16, mfc="none", mew=1.6)
    ax.set_xscale("log"), ax.set_xticks([1000, 2000, 4000], ["1000", "2000", "4000"]), ax.minorticks_off()
    ax.set_xlabel("BigFET 寬度 W (µm)"), ax.set_ylabel("二極體端 VDD18 峰值電壓 (V)")
    ax.set_ylim(0, 12), ax.grid(alpha=0.3), ax.legend(loc="lower left", title="箝位位置 / 匯流排寬", fontsize=9)
    ax.set_title("(a) HBM 2 kV：箝位越大、越近、匯流排越寬越好", fontsize=11.5)
    # ramp
    ax = axs[1]
    for w, c in ((1000, BLUE), (2000, GREEN), (4000, ORANGE)):
        pts = sorted((d["tramp"], d["ipk"]) for d in ramp if d["wbig"] == w)
        ax.loglog(*zip(*pts), "o-", color=c, label=f"W = {w} µm")
    cr = [d for d in extra if d.get("tag") == "ramp_corner" and "tramp" in d]
    names = {("ff", 85.0): "ff 85 °C", ("ss", -40.0): "ss -40 °C", ("ff", -40.0): "ff -40 °C"}
    for d, mk in zip(cr, "xD+" * 4):
        pass
    seen = set()
    for d in cr:
        k = (d["corner"], d["temp"])
        ax.plot([d["tramp"]], [max(d["ipk"], 1e-12)], {"ff": "x", "ss": "D"}.get(d["corner"], "x"),
                color=GRAY if k != ("ff", -40.0) else K, ms=8, label=None if k in seen else f"W = 2000，{names.get(k, k)}")
        seen.add(k)
    ax.axvspan(0.6e-6, 1.7e-6, color=RED, alpha=0.1)
    ax.text(1e-6, 1e-5, "1 µs ~ RC\n（熱插拔，\n必定導通）", ha="center", fontsize=9, color=RED)
    ax.axvspan(8e-6, 1.2e-3, color=GREEN, alpha=0.06)
    ax.text(1e-4, 3e-1, "驗收範圍 10 µs – 1 ms", ha="center", fontsize=9.5, color=GREEN)
    ax.set_xlabel("電源斜坡時間 t_ramp (s)"), ax.set_ylabel("箝位峰值電流 (A)")
    ax.grid(alpha=0.3), ax.legend(fontsize=8.5, loc="lower left")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0e}")), ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0e}"))
    ax.minorticks_off()
    ax.set_title("(b) 上電斜坡：斜坡越慢，箝位越不誤觸發", fontsize=11.5)
    # leakage
    ax = axs[2]
    conds = [("typical", 27.0, "typ 27 °C", BLUE), ("typical", 85.0, "typ 85 °C", ORANGE), ("ff", 85.0, "ff 85 °C", RED)]
    ws = [1000, 2000, 4000]
    for i, (cn, tp, lab, c) in enumerate(conds):
        vals = [next(d["ileak"] for d in leak if d["wbig"] == w and d["corner"] == cn and d["temp"] == tp) * 1e9 for w in ws]
        xs = np.arange(3) + (i - 1) * 0.26
        ax.bar(xs, vals, width=0.25, color=c, label=lab)
        for x, v in zip(xs, vals):
            ax.text(x, v * 1.15, f"{v:.1f}" if v < 100 else f"{v:.0f}", ha="center", fontsize=8.5)
    ax.axhline(1000, color=K, ls="--", lw=1.5)
    ax.text(2.45, 1100, "規格 < 1 µA", ha="right", fontsize=10)
    ax.set_yscale("log"), ax.set_ylim(0.3, 40000)
    ax.set_xticks(range(3), [f"W = {w} µm" for w in ws])
    ax.set_ylabel("正常偏壓下漏電流 (nA)"), ax.grid(axis="y", alpha=0.3)
    ax.legend(loc="upper left", fontsize=9)
    ax.set_title("(c) 漏電流：最差 ff 85 °C 仍遠低於 1 µA", fontsize=11.5)
    save(fig, "f_clamp.png")


# ================================================================ 9. area =======================
BLOCKS = ["LNA", "Mixer", "VCO", "LO buffer", "LPF", "Wilkinson", "Bias", "vdd18 decap", "LNA cascode decap",
          "vddv decap", "vdd33 decap", "RF ESD"]
BNAME = {"LNA": "LNA", "Mixer": "混頻器", "VCO": "VCO", "LO buffer": "LO 緩衝器", "LPF": "LPF", "Wilkinson": "Wilkinson",
         "Bias": "Bias", "vdd18 decap": "vdd18 decap", "LNA cascode decap": "LNA 疊接 decap", "vddv decap": "vddv decap",
         "vdd33 decap": "vdd33 decap", "RF ESD": "RF ESD"}


def fig_area():
    a2, a3 = jload("area_v2.json"), jload("area_v3.json")
    die2, die3 = a2["die"]["area_um2"] / 1e6, a3["die"]["area_um2"] / 1e6
    h = 1500.0
    w2, w3 = die2 * 1e6 / h, die3 * 1e6 / h
    s2 = sum(a2[k]["area_um2"] for k in BLOCKS) / 1e6
    s3 = sum(a3[k]["area_um2"] for k in BLOCKS) / 1e6
    fig = plt.figure(figsize=(15, 6.6))
    ax = fig.add_axes([0.03, 0.2, 0.30, 0.68])
    ax.set_aspect("equal"), ax.axis("off")
    ax.add_patch(patches.Rectangle((0, 0), w2, h, fc="#eceef2", ec=GRAY, lw=2))
    ax.add_patch(patches.Rectangle((0, 0), w3, h, fc="#e7f5ec", ec=GREEN, lw=2.4))
    ax.text(w3 / 2, h / 2 + 100, f"v3  {w3:.0f} × {h:.0f} µm\n{die3:.2f} mm²", ha="center", va="center", fontsize=13,
            color=GREEN, weight="bold")
    ax.text((w3 + w2) / 2, h / 2, f"省下\n{w2 - w3:.0f} µm\n{die2 - die3:.2f} mm²", ha="center", va="center", fontsize=10, color=RED)
    ax.annotate("", xy=(0, -80), xytext=(w2, -80), arrowprops=dict(arrowstyle="<|-|>", color=GRAY))
    ax.text(w2 / 2, -170, f"v2  {w2:.0f} µm（{die2:.2f} mm²）", ha="center", va="top", fontsize=11, color=GRAY)
    ax.set_xlim(-40, w2 + 40), ax.set_ylim(-400, h + 120)
    ax.set_title("(a) 晶粒外框（按比例）：高度不變，寬度縮短", fontsize=12)
    ax = fig.add_axes([0.40, 0.2, 0.25, 0.68])
    free2, free3 = die2 - s2, die3 - s3
    ax.bar([0, 1], [s2, s3], color=BLUE, width=0.55, label="區塊面積總和")
    ax.bar([0, 1], [free2, free3], bottom=[s2, s3], color="#d6dae0", width=0.55, label="空白 / 走線")
    for x, s_, f_, d_ in ((0, s2, free2, die2), (1, s3, free3, die3)):
        ax.text(x, s_ / 2, f"{s_:.2f}", ha="center", color="white", fontsize=11, weight="bold")
        ax.text(x, s_ + f_ / 2, f"{f_:.2f}", ha="center", fontsize=10.5)
        ax.text(x, d_ + 0.05, f"{d_:.2f} mm²\n使用率 {s_ / d_ * 100:.1f} %", ha="center", fontsize=11, weight="bold")
    ax.set_xticks([0, 1], ["v2", "v3"]), ax.set_ylabel("面積 (mm²)")
    ax.set_ylim(0, 3.5), ax.legend(loc="upper right", fontsize=9.5)
    ax.set_title("(b) 區塊總和不變，省的是空白", fontsize=12)
    ax = fig.add_axes([0.72, 0.2, 0.26, 0.68])
    ch = [k for k in BLOCKS if abs(a2[k]["area_um2"] - a3[k]["area_um2"]) > 1]
    x = np.arange(len(ch))
    ax.bar(x - 0.18, [a2[k]["area_um2"] / 1e6 for k in ch], 0.34, color=GRAY, label="v2")
    ax.bar(x + 0.18, [a3[k]["area_um2"] / 1e6 for k in ch], 0.34, color=GREEN, label="v3")
    for i, k in enumerate(ch):
        for dx, a in ((-0.18, a2), (0.18, a3)):
            ax.text(i + dx, a[k]["area_um2"] / 1e6 + 0.003, f"{a[k]['area_um2'] / 1e6:.3f}", ha="center", fontsize=9)
    ax.set_xticks(x, [BNAME[k] for k in ch]), ax.set_ylabel("包圍框面積 (mm²)"), ax.legend()
    ax.set_title("(c) 有變動的區塊（包圍框重新量過）", fontsize=12)
    fig.text(0.5, 0.03, "v3 的搬動：LPF 放到 LO 緩衝器下方、Wilkinson 改水平放在右下、IF 焊墊移到右邊緣、LO 焊墊 GSGSG 放下緣。\n"
             "這些搬動是一起做的，沒有逐項分開量，所以不畫逐項省多少的瀑布圖。", ha="center", fontsize=10.5, color=RED)
    save(fig, "f_area.png")


# ================================================================ later: corners v3 layout ======
def fig_corners_v3():
    ref = [r for r in jl(DATA / "corner_lock.jsonl") if r["tag"] == "v3r180"]
    new = []
    post = DATA / "post_v3.json"
    if post.exists():
        d = json.loads(post.read_text())
        new = d if isinstance(d, list) else d.get("rows", [])
    new += [r for r in jl(DATA / "corner_lock.jsonl") if r["tag"] in ("v3", "v3lay", "v3layout", "v3post")]
    if not new:
        print("skip f_corners_v3.png: no v3-layout rows (data/post_v3.json or corner_lock.jsonl tag v3)")
        return
    key = lambda r: (r["corner"], r["temp"])
    order = sorted({key(r) for r in ref} | {key(r) for r in new}, key=lambda k: (k[1], k[0]))
    rr, nn = {key(r): r for r in ref}, {key(r): r for r in new}
    x = np.arange(len(order))
    fig, ax = plt.subplots(figsize=(13, 5.2))
    ax.bar(x - 0.2, [rr[k]["cg"] if k in rr else np.nan for k in order], 0.38, color=GRAY, label="v2 佈局（R_DEG 180 Ω）")
    ax.bar(x + 0.2, [nn[k]["cg"] if k in nn else np.nan for k in order], 0.38, color=GREEN, label="v3 佈局（R_DEG 180 Ω）")
    ax.axhline(25, color=K, ls="--", lw=1.2)
    ax.set_xticks(x, [f"{c}\n{t:g} °C" for c, t in order], fontsize=8.5)
    ax.set_ylabel("系統 CG (dB)"), ax.legend(), ax.grid(axis="y", alpha=0.3)
    ax.set_title("15 角落鎖頻系統 CG：v2 佈局 vs v3 佈局（同一 R_DEG）")
    save(fig, "f_corners_v3.png")


if __name__ == "__main__":
    fig_rdeg()
    fig_nf_steps()
    fig_clamp()
    fig_area()
    fig_corners_v3()
