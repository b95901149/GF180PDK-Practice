#!/usr/bin/env python3
"""Topic B: hand-calc SSB noise figure of the v2 receiver (LNA -> mixer), with image folding and a
voltage-domain interface. Run (any python3):   python3 nf_friis.py [rdeg=200]
Reads data/nf_sys_v2_long.json (or _360ns), data/nf_decomp_v2.json (gm/Sid of the mixer FETs, split sim),
data/nf_lna_v2.json (LNA .sp NF / S21) and the v2 per-stage gains of chapter 5 (read-only).
Writes data/nf_v2.json.

Model (all noise densities one-sided, T = 300.15 K like ngspice; 4kT50 = source thermal noise)
  F_ssb = (1 + r) * F_lna  +  F_mix
  r     = |G_image / G_rf|^2  (system conversion gain at the image 3.72 GHz over that at 3.5 GHz, simulated:
          the image sits inside the LNA band, so LNA + source noise at the image folds onto the same IF)
  F_mix = e_n^2 / (4kT50 * Av^2)  with e_n^2 the mixer noise referred to the LNA output node (V^2/Hz, SSB-folded
          = both sidebands) and Av = V(lnaout) / EMF, in volts (interface is a gate, not 50 ohm).
Mixer noise referred to the lnaout node:
  RF pair   : 2 * (2 kT-folded sidebands) ; gate-referred  e_pair^2 = 2*Sid/gm^2 + 4kT*Rdeg  (differential loop)
  IF load   : 2*4kT*(RL || R_pad)       (thermal, differential)
  LO quad   : 2*Sid_lo*(RL||R_pad)^2*f_sw, f_sw in [0,1] (0 = ideal commutation, 1 = channel noise fully into the load)
"""
import json
import math
import sys
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]
CH5 = TUT.parent / "rx5g_improve_tutorial" / "data"          # read-only
KB, T, RS = 1.380649e-23, 300.15, 50.0
OPT = dict(a.split("=") for a in sys.argv[1:])
RDEG = float(OPT.get("rdeg", 200))
RL, RPAD, CL, F_IF = 1000.0, 10e3, 0.5e-12, 100e6
db = lambda x: 10 * math.log10(x)

sysj = json.loads((TUT / "data" / ("nf_sys_v2_long.json" if (TUT / "data" / "nf_sys_v2_long.json").exists()
                                   else "nf_sys_v2_360ns.json")).read_text())
dec = json.loads((TUT / "data" / "nf_decomp_v2.json").read_text()) if (TUT / "data" / "nf_decomp_v2.json").exists() else None
lna = json.loads((TUT / "data" / "nf_lna_v2.json").read_text())
v2 = {}
for ln in open(CH5 / "corner_lock.jsonl"):
    r = json.loads(ln)
    if r.get("tag") == "v2" and r["corner"] == "typical" and r["temp"] == 27:
        v2 = r
g_lna_db, g_mix_ch5 = v2["g_lna"], v2["g_mix"]               # 23.82 / 0.97 dB (system, VCO LO, typical 27 C)
cg_db = sysj["cg_dB"]                                        # nf_sys bench (ideal LO) CG at 3.5 GHz
h_mix = 10 ** ((cg_db - g_lna_db) / 20)                      # mixer voltage gain lnaout -> diff IF in nf_sys bench
r_img = 10 ** ((sysj["image_cg_dB"] - cg_db) / 10)
f_lna = 10 ** (lna["nf_sp_dB"] / 10)
s21_db = lna["s21_dB"]
av = 10 ** (g_lna_db / 20) / 2                               # lnaout volts per EMF volt
4 * KB * T
kT4 = 4 * KB * T

# ---- mixer noise referred to lnaout --------------------------------------------------------------------------
rload = RL * RPAD / (RL + RPAD)
pole = 1 / math.sqrt(1 + (2 * math.pi * F_IF * rload * CL) ** 2)
r_dl = 2 * rload * pole                                      # differential IF load seen by the commutated current
gm = dec["gm"]["mrf1"] if dec else 7.7e-3
sid_rf = dec["sid"]["mrf1"] if dec else 6.87e-23
sid_lo = dec["sid"]["mlo1"] if dec else 4.19e-23
gm_sig = 1 / (RDEG + 2 / gm)                                 # differential gm of the degenerated pair
k_gate = h_mix / ((2 / math.pi) * gm_sig * r_dl)             # gate / lnaout voltage ratio implied by the simulated gain
e_pair2 = 2 * sid_rf / gm ** 2 + kT4 * RDEG                  # gate-referred, V^2/Hz (two FETs + Rdeg)
pair_out = 2 * (2 / math.pi) ** 2 * gm_sig ** 2 * e_pair2 * r_dl ** 2     # diff V^2/Hz at IF, both sidebands fold
load_out = 2 * kT4 * rload
sw_out = 2 * sid_lo * rload ** 2


def f_mix(f_sw):
    e_n2 = (pair_out + load_out + f_sw * sw_out) / h_mix ** 2    # referred to lnaout
    return e_n2 / (kT4 * RS * av ** 2), e_n2


parts = {}
fm_lo, _ = f_mix(0.0)
fm_hi, _ = f_mix(1.0)
fm_mid, e_n2_mid = f_mix(0.5)
f_chain = lambda fm: (1 + r_img) * f_lna + fm
nf_lo, nf_mid, nf_hi = db(f_chain(fm_lo)), db(f_chain(fm_mid)), db(f_chain(fm_hi))

# ---- naive (textbook) variants, to show what each simplification costs -----------------------------------------
naive_lna_only = db(f_lna)
naive_nofold = db(f_lna + fm_mid)                            # no image term
g_p = 10 ** (s21_db / 10)                                    # LNA power gain into 50 ohm (S21), NOT its gate-load gain
naive_power_friis = db(2 * f_lna + e_n2_mid / (kT4 * RS) / g_p)   # image counted as x2, S21 as the gain

sim_nf = sysj["nf_ssb_dB"]
sig = lambda se: 10 * math.log10(1 + se) if se > 0 else 0.0
sigma_up = db(1 + math.hypot(sysj["se_all"], sysj["se_src"]))
out = dict(
    rdeg=RDEG, band="n78 3.3-3.8 GHz, RF 3.5 GHz, typical 27 C, ideal LO at v2 tank amplitude",
    sim_nf_ssb_dB=sim_nf, sim_nf_scatter_dB=f"+{sigma_up:.2f} / -{db(1/(1-min(0.9, math.hypot(sysj['se_all'], sysj['se_src'])))):.2f} (1 sigma, PSD estimator)",
    sim_cg_dB=cg_db, sim_image_cg_dB=sysj["image_cg_dB"],
    hand_nf_dB=dict(mid=nf_mid, low=nf_lo, high=nf_hi, note="low/high: LO-quad channel noise 0 / 100 % into the IF load"),
    inputs=dict(lna_nf_sp_dB=lna["nf_sp_dB"], lna_s21_dB=s21_db, lna_voltage_gain_dB_vs_halfEMF=g_lna_db,
                av_lnaout_per_EMF=av, mixer_gain_nf_bench_dB=db(h_mix ** 2) / 2, image_ratio_r=r_img,
                gm_rf_S=gm, sid_rf=sid_rf, sid_lo=sid_lo, gm_sig_diff_S=gm_sig, gate_divider_k=k_gate,
                r_if_diff_load=r_dl),
    itemized_hand_calc=dict(
        lna_alone_dB=naive_lna_only,
        plus_image_folding_dB=db((1 + r_img) * f_lna), image_folding_cost_dB=db((1 + r_img) * f_lna) - naive_lna_only,
        plus_mixer_dB=nf_mid, mixer_cost_dB=nf_mid - db((1 + r_img) * f_lna),
        mixer_split_F=dict(pair=pair_out / h_mix ** 2 / (kT4 * RS * av ** 2),
                           load=load_out / h_mix ** 2 / (kT4 * RS * av ** 2),
                           lo_quad_at_50pct=0.5 * sw_out / h_mix ** 2 / (kT4 * RS * av ** 2))),
    simplified_variants_dB=dict(no_image_term=naive_nofold, power_friis_with_S21_and_full_x2_image=naive_power_friis,
                                note="power_friis...: LNA gain taken as S21 into 50 ohm instead of the lnaout voltage gain"),
)
if dec and "F_lna_chain" in dec:
    out["sim_decomposition"] = dict(F_source_plus_lna_chain_dB=db(dec["F_lna_chain"]), F_total_dB=db(dec["F_total"]),
                                    mixer_term_F=dec["mixer_term"], hand_F_lna_chain_dB=db((1 + r_img) * f_lna),
                                    hand_mixer_term_F=fm_mid, se_lna_chain=dec["se_lna"])
    out["gap_dB"] = dict(
        total_sim_minus_hand=sim_nf - nf_mid,
        lna_chain_sim_minus_hand=db(dec["F_lna_chain"]) - db((1 + r_img) * f_lna),
        mixer_term_sim_minus_hand_F=dec["mixer_term"] - fm_mid)
if dec and "F_lna_chain" in dec:
    out["sim_nf_if_lna_noise_fully_injected_dB"] = db(dec["F_total"] + (1 + r_img) * f_lna - dec["F_lna_chain"])
(TUT / "data" / "nf_v2.json").write_text(json.dumps(out, indent=2, default=float))
print(json.dumps(out, indent=2, default=float))
