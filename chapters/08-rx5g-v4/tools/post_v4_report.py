#!/usr/bin/env python3
"""Phase 5 report: data/post_v4.json, data/post_v4_summary.md, img/f_post_{corners,lna,hbm}.png.  (WSL python3)"""
import glob
import json
import sys
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TUT.parent / "rx5g_v3_tutorial" / "tools"))
from schem_ch6 import BLUE, GRAY, GREEN, LBLUE, LRED, ORANGE, RED, np, plt  # noqa: E402

D = TUT / "data"
jl = lambda p: [json.loads(x) for x in Path(p).read_text().splitlines() if x.strip()]
jf = lambda p: json.loads(Path(p).read_text())
ORDER = [(c, t) for c in ("typical", "ff", "ss", "fs", "sf") for t in (27.0, 85.0, -40.0)]
key = lambda r: (r["corner"], float(r["temp"]))
v4 = {}
for r in jl(D / "iq_corner_post_v4.jsonl"):
    v4[key(r)] = r
v31 = {}
for r in jl(D / "iq_corner_base.jsonl"):
    v31[key(r)] = r
lab = lambda k: f"{k[0]} {k[1]:g}"
rows = [v4[k] for k in ORDER if k in v4]
out = {"corners": {lab(k): v4[k] for k in ORDER if k in v4}}
irr_raw = [r.get("irr_raw_db", np.nan) for r in rows]
irr_cor = [r.get("irr_corr_db", np.nan) for r in rows]
cg_i = [r["cg_i"] for r in rows]
cg_q = [r["cg_q"] for r in rows]
ph = [r["lo_quad_err"] for r in rows]
swI = [r["lo_diff_pk"] for r in rows]
swQ = [r["q_lo_diff_pk"] for r in rows]
vt = [r["vt"] for r in rows]
tot = lambda r: r["i18"] + r["iv"] + r["i33"]
locked = sum(1 for r in rows if r["locked"])
ityp = v4[("typical", 27.0)]
iwc = max(rows, key=tot)
lin = {f"{r['corner']} {r['temp']:g}": r for r in jl(D / "iq_lin_post_v4.jsonl")}
iip3 = {lab(k): v4[k].get("iip3_dbm") for k in ORDER if k in v4}
iip3_w = min((v, k) for k, v in iip3.items() if v is not None)
lna = jf(D / "post_v4_lna_k.json")
lo = jf(D / "post_v4_lo.json")
hbm = jf(D / "post_v4_hbm.json")["cases"]
nfs = sorted(glob.glob(str(D / "nf_sys_full_v4proxy_rdeg80_cd017*.json")))
nf = jf(nfs[0]) if nfs else None
out["summary"] = dict(locked=locked, vt_min=min(vt), vt_max=max(vt), cg_i_typ=v4[("typical", 27.0)]["cg_i"], cg_q_typ=v4[("typical", 27.0)]["cg_q"],
                      cg_min=min(cg_i + cg_q), irr_raw_min=float(np.nanmin(irr_raw)), irr_corr_min=float(np.nanmin(irr_cor)), phase_max=max(ph),
                      lo_swing_min=min(swI + swQ), iip3_full_worst=iip3_w, iip3_lin=lin, lna=dict(worst_s11=lna["worst_s11"], nf_typ=lna["nf_typ_36"], mu_min=lna["mu_min"]),
                      lo=lo, nf=nf, i_typ=dict(i18=ityp["i18"], iv=ityp["iv"], i33=ityp["i33"]), i_worst=dict(corner=lab(key(iwc)), i18=iwc["i18"], iv=iwc["iv"], i33=iwc["i33"]))
(D / "post_v4.json").write_text(json.dumps(out, indent=1, default=float))

# ------------------------------------------------------------------ figures
x = np.arange(len(rows))
fig, axs = plt.subplots(2, 1, figsize=(13, 8), sharex=True)
w = 0.38
ax = axs[0]
ax.bar(x - w / 2, cg_i, w, color=BLUE, label="CG I")
ax.bar(x + w / 2, cg_q, w, color=LBLUE, label="CG Q")
ax.axhline(25, color=RED, ls="--", lw=1.2, label="規格 25 dB（typical）")
ax.set_ylabel("轉換增益 CG（dB）")
ax.set_title("v4 佈局後 15 角落：每路轉換增益（含走線與 k）")
ax.legend(ncol=3, loc="lower left")
ax = axs[1]
ax.bar(x - w / 2, irr_raw, w, color=GREEN, label="IRR 原始")
ax.bar(x + w / 2, irr_cor, w, color=ORANGE, label="IRR（扣除 LNA 選擇性）")
ax.axhline(25, color=RED, ls="--", lw=1.2, label="規格 25 dB")
ax.set_ylabel("影像抑制 IRR（dB）")
ax.set_xticks(x, [lab(key(r)) for r in rows], rotation=45, ha="right")
ax.legend(ncol=3, loc="lower left")
for a in axs:
    a.grid(axis="y", alpha=.3)
fig.tight_layout()
fig.savefig(TUT / "img" / "f_post_corners.png", dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(13, 5))
cs = lna["corners"]
cols = [BLUE, RED, GRAY, GREEN, ORANGE, LBLUE]
for c, col in zip(cs, cols):
    axs[0].plot(c["f_GHz"], c["s11_db"], color=col, label=c["corner"])
    axs[1].plot(c["f_GHz"], c["nf_db"], color=col, label=c["corner"])
axs[0].axhline(-10, color="k", ls="--", lw=1)
axs[0].axvspan(3.3, 3.8, color="#ddd", alpha=.5)
axs[0].set_xlim(2.5, 4.5); axs[0].set_ylim(-30, 0)
axs[0].set_xlabel("頻率（GHz）"); axs[0].set_ylabel("S11（dB）"); axs[0].set_title("LNA S11，六角落（含 v4 ESD、焊墊金屬、k）"); axs[0].legend()
axs[1].axvspan(3.3, 3.8, color="#ddd", alpha=.5); axs[1].set_xlim(2.5, 4.5); axs[1].set_ylim(2, 6)
axs[1].set_xlabel("頻率（GHz）"); axs[1].set_ylabel("NF（dB）"); axs[1].set_title("LNA NF，六角落")
for a in axs:
    a.grid(alpha=.3)
fig.tight_layout()
fig.savefig(TUT / "img" / "f_post_lna.png", dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig)

pads = []
for c in hbm:
    if c["pad"] != "rfin_neg" and c["pad"] not in pads:
        pads.append(c["pad"])
get = lambda p, cn, k: next((c.get(k) for c in hbm if c["pad"] == p and c["corner"] == cn), np.nan)
fig, ax = plt.subplots(figsize=(13, 5.5))
xx = np.arange(len(pads))
ax.bar(xx - .2, [get(p, "typical", "vpad_pk") for p in pads], .4, color=BLUE, label="焊墊 typical")
ax.bar(xx + .2, [get(p, "ss", "vpad_pk") for p in pads], .4, color=LBLUE, label="焊墊 ss")
prot = {"rfin": "vg1_pk", "ibias": "vgate_pk"}
for i, p in enumerate(pads):
    if p in prot:
        ax.plot([i - .2, i + .2], [get(p, "typical", prot[p]), get(p, "ss", prot[p])], "kD", ms=6, label="受保護節點（g1／ibias 閘）" if p == "rfin" else None)
ax.axhline(6.5, color=RED, ls="--", lw=1.2, label="閘極 6.5 V")
ax.axhline(10.5, color=ORANGE, ls="--", lw=1.2, label="接面 10.5／11 V")
ax.axhline(6.0, color=GRAY, ls=":", lw=1.2, label="MIM 工作額定 6 V")
ax.set_xticks(xx, pads); ax.set_ylabel("HBM 2 kV 峰值電壓（V）")
ax.set_title("v4 HBM：12 個訊號／電源焊墊（另 8 個地焊墊為回流參考）")
ax.legend(ncol=3, fontsize=9, loc="upper left"); ax.grid(axis="y", alpha=.3); ax.set_ylim(0, 12)
fig.tight_layout()
fig.savefig(TUT / "img" / "f_post_hbm.png", dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig)
print(json.dumps(out["summary"], default=float)[:1500])

# ------------------------------------------------------------------ summary table
f2 = lambda v, n=2: f"{v:.{n}f}"
b31 = lambda k, f: v31[k][f]
vt31 = [r["vt"] for r in v31.values()]
nbad_raw = [lab(key(r)) for r in rows if r["irr_raw_db"] < 25]
nbad_cor = [lab(key(r)) for r in rows if r["irr_corr_db"] < 25]
cgw = min(rows, key=lambda r: min(r["cg_i"], r["cg_q"]))
sww = min(rows, key=lambda r: min(r["lo_diff_pk"], r["q_lo_diff_pk"]))
phw = max(rows, key=lambda r: r["lo_quad_err"])
rw = min(rows, key=lambda r: r["irr_raw_db"]); cw = min(rows, key=lambda r: r["irr_corr_db"])
lc = {c["corner"]: c for c in lna["corners"]}
lnaw = max(lna["corners"], key=lambda c: c["s11_worst"])
nfw = max(lna["corners"], key=lambda c: c["nf_36"])
lv31 = {c["corner"]: c for c in jf(D / "lna_retune_before_0.27_1.json")["corners"]}
l31 = [json.loads(x) for x in (D / "iq_lin_v31.jsonl").read_text().splitlines()]
l31 = {(r["corner"], r["temp"]): r["iip3"] for r in l31 if r.get("rdeg", 180) in (180, 180.0)} if l31 else {}
H = lambda p, cn, k="vpad_pk": get(p, cn, k)
nfv = nf["nf_ssb_dB"] if nf else None
P, Fl = "通過", "**未過**"
T = []
T.append("| 項目 | 規格 | v3.1 | v4 typical | v4 最差角落 | 判定 |\n|---|---|---|---|---|---|")
T.append(f"| 15 角落鎖定 3.600 GHz | 15/15 | 15/15 | 鎖定（V_TUNE {f2(ityp['vt'], 3)} V） | {locked}/15；V_TUNE {f2(min(vt), 3)}–{f2(max(vt), 3)} V | {P} |")
T.append(f"| 轉換增益 CG（I／Q） | typical ≥ 25 dB | 25.10（單路） | {f2(ityp['cg_i'])} / {f2(ityp['cg_q'])} dB | {f2(min(cgw['cg_i'], cgw['cg_q']))} dB（{lab(key(cgw))}） | {P}（typical） |")
T.append(f"| LO 擺幅（差動峰值，I／Q） | 目標 1.145 V | 1.345 V | {f2(ityp['lo_diff_pk'], 3)} / {f2(ityp['q_lo_diff_pk'], 3)} V | {f2(min(sww['lo_diff_pk'], sww['q_lo_diff_pk']), 3)} V（{lab(key(sww))}） | {Fl}（typical 差 0.7%，ss 85 差 38%） |")
T.append(f"| LO I/Q 相位誤差 | ≤ 3° | 不適用（單路） | {f2(ityp['lo_quad_err'])}° | {f2(phw['lo_quad_err'])}°（{lab(key(phw))}） | {P} |")
T.append(f"| IRR 原始 | ≥ 25 dB 全 15 角落 | 不適用（單混頻器） | {f2(ityp['irr_raw_db'], 1)} dB | {f2(rw['irr_raw_db'], 1)} dB（{lab(key(rw))}）；低於 25 的角落 {len(nbad_raw)} 個：{'、'.join(nbad_raw) or '無'} | {Fl if nbad_raw else P} |")
T.append(f"| IRR 扣除 LNA 選擇性 | ≥ 25 dB 全 15 角落 | 不適用 | {f2(ityp['irr_corr_db'], 1)} dB | {f2(cw['irr_corr_db'], 1)} dB（{lab(key(cw))}）；低於 25 的角落 {len(nbad_cor)} 個：{'、'.join(nbad_cor) or '無'} | {Fl if nbad_cor else P} |")
T.append(f"| LNA S11，3.3–3.8 GHz，六角落（含 k） | ≤ −10 dB | −10.66（ss，無 k） | {f2(lc['typical']['s11_worst'])} dB | {f2(lnaw['s11_worst'])} dB（{lnaw['corner']}） | {Fl if lnaw['s11_worst'] > -10 else P} |")
T.append(f"| LNA NF @3.6 GHz | v3.1 +0.2 dB 以內 | {f2(lv31['typical']['nf_36'], 3)} dB | {f2(lc['typical']['nf_36'], 3)} dB（+{f2(lc['typical']['nf_36'] - lv31['typical']['nf_36'], 3)}） | {f2(nfw['nf_36'], 3)} dB（{nfw['corner']}；v3.1 同角 {f2(lv31[nfw['corner']]['nf_36'], 3)}） | {Fl if lc['typical']['nf_36'] - lv31['typical']['nf_36'] > 0.2 else P} |")
T.append(f"| LNA μ，1–8 GHz | > 1 | 1.037 | {f2(lc['typical']['mu_min'], 3)} | {f2(lna['mu_min'], 3)} | {P} |")
li, lt = lin["ff -40"], lin["typical 27"]
T.append(f"| IIP3，lin_tb 理想 LO | ≥ −11 dBm | −10.97（ff −40） | {f2(lt['iip3'])} dBm | {f2(li['iip3'])} dBm（ff −40） | {P} |")
fa, fb = v4[("ff", -40.0)], v4[("fs", -40.0)]
T.append(f"| IIP3，全鏈（I 路，兩音） | ≥ −11 dBm | −13.63（最差） | {f2(ityp['iip3_dbm'])} dBm | ff −40：{f2(fa['iip3_dbm'])}；fs −40：{f2(fb['iip3_dbm'])}（15 角最差 {f2(iip3_w[0])}，{iip3_w[1]}） | {Fl} |")
T.append(f"| LO 洩漏到 RF 焊墊（含 k） | 無規格；比 v3.1 | −24.9 dBm | {f2(lo['lo_leak_rfin_dBm'], 1)} dBm | 只跑 typical | 改善 11.7 dB |")
T.append(f"| lo1／lo2 不平衡（含 k） | 無規格；比 v3.1 | 0.79 dB／−10.9° | {f2(lo['dA_dB'])} dB／{f2(lo['dphi_deg'], 1)}° | 只跑 typical | 幅度同；相位 0.7° 改善 |")
for p, lim, what in (("rfin", 6.5, "rfin 焊墊"),):
    T.append(f"| HBM {what}（正脈衝） | ≤ 6.5 V | 8.88／9.20 V（typ／ss） | {f2(H(p, 'typical'))} V | ss {f2(H(p, 'ss'))} V | {Fl if H(p, 'ss') > 6.5 else P} |")
T.append(f"| HBM rfin 受保護節點 g1（閘極） | ≤ 6.5 V | 6.19／6.37 V | {f2(H('rfin', 'typical', 'vg1_pk'))} V | ss {f2(H('rfin', 'ss', 'vg1_pk'))} V | {P} |")
T.append(f"| HBM rfin 負脈衝（焊墊／g1） | ≤ 6.5 V | −5.26／−3.87 V | {f2(get('rfin_neg', 'typical', 'vpad_pk'))}／{f2(get('rfin_neg', 'typical', 'vg1_pk'))} V | ss {f2(get('rfin_neg', 'ss', 'vpad_pk'))}／{f2(get('rfin_neg', 'ss', 'vg1_pk'))} V | {P} |")
T.append(f"| HBM 電源焊墊 vdd18／vddv／vdd33（箝位節點 ≤ 6.5） | ≤ 6.5 V | 見 ch7 | {f2(H('vdd18', 'typical'))}／{f2(H('vddv', 'typical'))}／{f2(H('vdd33', 'typical'))} V | ss {f2(H('vdd18', 'ss'))}／{f2(H('vddv', 'ss'))}／{f2(H('vdd33', 'ss'))} V | {P} |")
ifp = ["ifp", "ifn", "q_ifp", "q_ifn"]
lop = ["lo1", "lo2"]
T.append(f"| HBM IF 焊墊 ifp／ifn／q_ifp／q_ifn（接面 11 V；MIM 另列） | 接面 ≤ 11 V | 6.81／7.43（ifp，規劃） | {'／'.join(f2(H(p, 'typical')) for p in ifp)} V | ss {'／'.join(f2(H(p, 'ss')) for p in ifp)} V | 接面{P}；**MIM（CL）ss 超過 6 V 工作額定**（列代工確認） |")
T.append(f"| HBM LO 焊墊 lo1／lo2（接面 11 V；MIM 另列） | 接面 ≤ 11 V | 6.81／7.44（規劃） | {'／'.join(f2(H(p, 'typical')) for p in lop)} V | ss {'／'.join(f2(H(p, 'ss')) for p in lop)} V | 接面{P}；MIM（CW）typical 低於 6 V，**ss 超過 6 V**（列代工確認） |")
T.append(f"| HBM vtune（接面 10.5 V） | ≤ 10.5 V | 8.46／8.81（規劃） | {f2(H('vtune', 'typical'))} V | ss {f2(H('vtune', 'ss'))} V | {P}（變容器氧化層以規劃值 3.6 V 計，未重算） |")
T.append(f"| HBM ibias（焊墊；Rs 後閘極 ≤ 6.5） | 閘極 ≤ 6.5 V | 5.27／5.61（規劃） | 焊墊 {f2(H('ibias', 'typical'))}；閘極 {f2(H('ibias', 'typical', 'vgate_pk'))} V | 焊墊 {f2(H('ibias', 'ss'))}；閘極 {f2(H('ibias', 'ss', 'vgate_pk'))} V | {P} |")
T.append("| HBM 8 個地焊墊 | — | — | 回流參考，未單獨模擬 | — | 不適用 |")
if nfv:
    T.append(f"| 系統 SSB NF（typical） | 無規格；比 v3.1 | 7.08 dB（R_DEG 180） | **{f2(nfv)} dB（單混頻器代理，R_DEG 80、LNA 重調，非 I/Q 全鏈；±0.12 dB）**；同一單混頻器用 C_D 0.065 則 LNA 失諧、r = 1.79、NF 9.35 dB（台面失諧，不代表晶片） | 只跑 typical | 代理值 |")
T.append(f"| 供電電流 VDD18／VDDV／VDD33 | 無規格 | {f2(b31(('typical', 27.0), 'i18') * 1e3, 2)}／{f2(b31(('typical', 27.0), 'iv') * 1e3, 2)}／{f2(b31(('typical', 27.0), 'i33') * 1e3, 2)} mA | {f2(ityp['i18'] * 1e3, 1)}／{f2(ityp['iv'] * 1e3, 1)}／{f2(ityp['i33'] * 1e3, 1)} mA | {lab(key(iwc))}：{f2(iwc['i18'] * 1e3, 1)}／{f2(iwc['iv'] * 1e3, 1)}／{f2(iwc['i33'] * 1e3, 1)} mA（總 {f2(tot(iwc) * 1e3, 1)}） | 資訊 |")
(D / "post_v4_summary.md").write_text("# v4 佈局後規格表（第五階段）\n\n" + "\n".join(T) + "\n")
print("\n".join(T))
