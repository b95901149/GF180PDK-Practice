#!/usr/bin/env python3
"""Transient-noise noise figure with the full device noise (chapter 8, topic F).

usage (inside WSL, ngspice 45):
    python3 nf_full.py <design_dir> [--corner typical] [--temp 27] [--stage cal|lna|sys|all]
                       [--tstop 300e-9] [--seeds 8] [--K 40] [--tag name]

<design_dir> is a project copy that holds blocks.py, design.py, system.py, tb_lna.py,
nf_sys.py, data/, lay/routes.json (e.g. /root/ch8_nf/projects/rx5g_student).

What the method does, and what was wrong in chapter 6 (numbers: data/nf_lna_check.json, nf_sys_v31_full.json):
  * ngspice 45 produces NO device noise in a .tran run (BSIM4 channel/gate/body noise, resistor thermal
    noise and diode noise exist only in .noise; checked: a biased NMOS and a 1 kohm resistor give 1e-15 V pp).
    Every noise source in a transient run is a TRNOISE source that is added here on purpose: drain current
    noise of every FET (density from a BSIM4 .noise probe at the FET's own bias), gate resistors, spiral
    series/substrate R, poly resistors, layout route R, the 50 ohm source (Norton current).  Not injected (<0.2 %
    of the LNA noise in .noise): ESD diode series R, MOS igs/igd (zero), bias-block devices behind 10 kohm.
  * Chapter-6 divided two single-run periodograms (100 MHz x 240 ns, ~25 degrees of freedom: 30-45 % standard
    error each) and "fitted" a beta to the scatter.  Same records, 8 seeds: that estimator gives 3.0 +- 1.9 dB
    for an LNA whose .noise NF is 2.8 dB; the reported 0.77 dB was one draw.
  * Here the device noise is measured alone (source noise off) and divided by the *exact* source-noise PSD
    (4kT*50*|H(f)|^2 from .ac for the LNA; tone conversion gains for the receiver), Welch averaged over 1 GHz
    (LNA) or 200 MHz (IF band), and averaged over 8 seeds run in parallel.
  * TRNOISE spacing NT = 10 ps (flat to 4 GHz; with NT = 20 ps the density at 3.5 GHz is 12 % below the
    low-frequency value, which weights IF-band sources 12 % too high against RF-band sources).
  * The old "SSB" number was S_all/S_src with both sidebands of source noise in S_src, i.e. F_SSB/(1+r).
    Here F_SSB = 1 + r + sum(device noise)/S_src,signal-sideband (r = image/signal conversion power at the
    same IF, from tones at equal IF; chapter 6 used 3.72 GHz = IF 120 MHz for the image, r = 0.469 was low).
  * sim.PASSIVES is a module-level global that nf_sys.receiver() overwrites; netlists are therefore built
    one at a time and the passives travel inside the netlist body.

To rerun on another design (v4): pass its project dir.  The FET table SYS_FETS (hierarchical instance path of
every FET) and data/vco_pn.json (ideal LO amplitude) belong to the single-mixer v3.1 circuit; edit them for
the I/Q mixer.  Runtime (12 cores, 8 workers): LNA check about 4 min, system about 20 min.

Output: json (data/<tag>.json) and a text report on stdout.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
K_B = 1.380649e-23

ap = argparse.ArgumentParser()
ap.add_argument("design_dir")
ap.add_argument("--corner", default="typical")
ap.add_argument("--temp", type=float, default=27.0)
ap.add_argument("--stage", default="lna", choices=["cal", "lna", "sys", "all"])
ap.add_argument("--tstop", type=float, default=300e-9)
ap.add_argument("--seeds", type=int, default=8)
ap.add_argument("--K", type=float, default=40.0, help="noise amplification (all sources, ratios unaffected)")
ap.add_argument("--nt", type=float, default=10e-12, help="TRNOISE sample spacing")
ap.add_argument("--band", default="3.0e9,4.0e9", help="LNA band for the ratio")
ap.add_argument("--tag", default="")
ap.add_argument("--workers", type=int, default=8)
ap.add_argument("--check-src", action="store_true", help="system: also run source-only transient as a folding check")
ap.add_argument("--rdeg", type=float, default=0.0)
ap.add_argument("--out", default=str(HERE.parent))
args = ap.parse_args()

DESIGN = Path(args.design_dir).resolve()
sys.path.insert(0, str(DESIGN))
os.chdir(DESIGN)
if args.rdeg:
    os.environ["RDEG"] = str(args.rdeg)

import blocks as B           # noqa: E402
import design as D           # noqa: E402
import dsp                   # noqa: E402
import sim                   # noqa: E402
import system as S           # noqa: E402
import tb_lna                # noqa: E402
import nf_sys as N           # noqa: E402

TEMP_K = args.temp + 273.15
NT = args.nt
K = args.K
OUT = Path(args.out)
(OUT / "data").mkdir(exist_ok=True)
(OUT / "logs").mkdir(exist_ok=True)
TAG = args.tag or f"{args.corner}_{int(args.temp)}"
BAND = tuple(float(x) for x in args.band.split(","))
C_NOM = 2.0                      # nominal "one-sided density = C * NA^2 * NT"; real shape is measured
N.NT = NT
N.T_DEV = TEMP_K
N.na_for = lambda dens, c_scale, nt=None: math.sqrt(max(dens, 0.0) / (c_scale * NT))


def _run(name, body, ctl, timeout=7200, corner=None, temp=None):
    return sim.run(name, body, ctl, timeout=timeout, corner=args.corner, temp=args.temp)


# every helper that calls sim.run through its own import must see the corner/temperature
N.run = _run
tb_lna.run = _run
S.run = _run

T0 = time.time()


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


# ----------------------------------------------------------------------------- estimators
def welch(t, v, t0, t1, dt, seg, f_lo, f_hi):
    """One-sided Welch PSD (V^2/Hz) of v(t) on a uniform grid; Hann, 50 % overlap."""
    tu = np.arange(t0, t1, dt)
    vu = np.interp(tu, t, v)
    n = int(round(seg / dt))
    w = np.hanning(n)
    f = np.fft.rfftfreq(n, dt)
    enbw_den = np.sum(w * w) * dt                       # sum(w^2) / fs
    acc, cnt = 0.0, 0
    for a in range(0, len(vu) - n + 1, n // 2):
        x = vu[a:a + n]
        x = (x - x.mean()) * w
        acc = acc + np.abs(np.fft.rfft(x)) ** 2
        cnt += 1
    s = 2 * acc / cnt * dt / np.sum(w * w)
    m = (f >= f_lo) & (f <= f_hi)
    return f[m], s[m], cnt


def tran_psd(name, body, tstop, seed, expr, f_lo, f_hi, seg=50e-9, skip=40e-9):
    ctl = f"""
setseed {seed}
option method=gear reltol=1e-4
tran 2p {tstop} 0 2p
wrdata {sim.wr(name)} {expr}
"""
    t1 = time.time()
    _run(name, body, ctl)
    d = sim.load(name)
    key = [k for k in d if k != "time"][0]
    f, s, cnt = welch(d["time"], d[key], skip, tstop, 2e-12, seg, f_lo, f_hi)
    return f, s, time.time() - t1


# ----------------------------------------------------------------------------- TRNOISE shape
def calibrate_trnoise(nseed=8, tstop=1.2e-6):
    """Spectral shape g(f) = actual density / (C_NOM*NA^2*NT) of a TRNOISE current into 50 ohm."""
    r, na = 50.0, 4e-4
    body = f"I1 1 0 DC 0 TRNOISE({na} {NT} 0 0)\nR1 1 0 {r}\n"

    def one(s):
        f, p, _ = tran_psd(f"nfc_cal{s}", body, tstop, 100 + s, "v(1)", 2.4e9, 4.6e9, seg=100e-9, skip=20e-9)
        return f, p

    with ThreadPoolExecutor(args.workers) as ex:
        res = list(ex.map(one, range(nseed)))
    f = res[0][0]
    p = np.mean([x[1] for x in res], axis=0)
    g = p / (r * r) / (C_NOM * na * na * NT) / 1.0
    # 1/R^2 : the 50 ohm is the only impedance here
    coef = np.polyfit(f / 1e9, g, 2)
    gb = np.polyval(coef, np.array([3.0, 3.5, 4.0]))
    log(f"TRNOISE NT={NT*1e12:.0f} ps: g(3.0/3.5/4.0 GHz)={gb[0]:.3f}/{gb[1]:.3f}/{gb[2]:.3f}  "
        f"(1.0 = C_NOM {C_NOM})  fit resid {np.std(g-np.polyval(coef,f/1e9))/np.mean(g):.3f}")
    return coef


def na_for(dens):
    return math.sqrt(max(dens, 0.0) / (C_NOM * NT))


# ----------------------------------------------------------------------------- LNA netlists
def lna_text(routes, sid, src_noise, dev_noise, load="R"):
    """LNA chain: 50 ohm source -> pad/route -> LNA -> 50 ohm load (noiseless in tran)."""
    p = {**B.params(), "PAR": routes}
    pas = N._augment_spirals(C_NOM, K) if dev_noise else B.passives_lib(D.SPIRALS)
    raw = tb_lna.netlist(p)
    lines = [ln for ln in raw.splitlines() if not ln.startswith(("V1 ", "V2 "))]
    text = "\n".join(lines)
    if dev_noise:
        text = N.inject(text, sid, C_NOM, K)
    text += "\nVrf nsrc 0 DC 0 AC 1\nRs nsrc rfin 50\n"
    text += "Rload out 0 50\n" if load == "R" else "Gload out 0 out 0 0.02\n"
    if src_noise:
        na = na_for((K ** 2) * 4 * K_B * TEMP_K / 50.0)
        text += f"Insrc rfin 0 DC 0 TRNOISE({na:.6e} {NT} 0 0)\n"
    return pas + "\n" + text


def lna_bias_sid(routes):
    """Drain noise density of M1/M2 at the circuit's own bias (BSIM4 .noise, FET alone)."""
    p = {**B.params(), "PAR": routes}
    body = lna_text(routes, {}, False, False)
    ctl = """
op
print @m.xlna.xm1.m0[vgs] @m.xlna.xm1.m0[vds] @m.xlna.xm1.m0[vbs]
print @m.xlna.xm2.m0[vgs] @m.xlna.xm2.m0[vds] @m.xlna.xm2.m0[vbs]
"""
    op = N._opmap(_run("nfc_lna_op", body, ctl, timeout=300))
    sid, info = {}, {}
    for inst, key in (("m1", "M1"), ("m2", "M2")):
        path = f"@m.xlna.x{inst}.m0"
        i = N.mos_sid(f"nfc_sid_{inst}", D.FET[key], op[f"{path}[vgs]"], op[f"{path}[vds]"], op[f"{path}[vbs]"])
        sid[inst] = i["sid"]
        info[inst] = {k: i[k] for k in ("sid", "gamma", "gm", "flicker_hz")}
        log(f"  {inst}: gm={i['gm']*1e3:.2f} mS gamma={i['gamma']:.2f} Sid={i['sid']:.3e} A2/Hz")
    return sid, info


# ----------------------------------------------------------------------------- .noise reference
def noise_reference(routes, freqs):
    """.noise at each frequency; returns per-class output noise (V2/Hz) and source/total."""
    body = lna_text(routes, {}, False, False, load="G")
    fl = " ".join(f"{f:.6e}" for f in freqs)
    ctl = f"""
foreach fx {fl}
  noise v(out) Vrf lin 1 $fx $fx 1
  setplot noise1
  print all
  destroy all
end
"""
    # print all inside a foreach prints the whole vector table each time
    txt = _run("nfc_noise_ref", body, ctl, timeout=900)
    blocks = re.split(r"^frequency = ", txt, flags=re.M)[1:]
    rows = []
    for blk in blocks:
        head, *rest = blk.split("\n")
        f = float(head.split()[0])
        d = {}
        for ln in rest:
            m = re.match(r"^(\S+) = (\S+)$", ln.strip())
            if m:
                try:
                    d[m.group(1)] = float(m.group(2))
                except ValueError:
                    pass
        rows.append((f, d))
    # ac gain for exact source noise
    ctl2 = "ac lin 41 2.5e9 4.5e9\nwrdata " + sim.wr("nfc_ac") + " v(out)\n"
    _run("nfc_ac", body, ctl2, timeout=300)
    return rows, sim.load("nfc_ac")


def classify(name):
    if name in ("onoise_rs", "onoise_rs_thermal"):
        return "source"
    n = name
    if n.endswith(("_thermal", "_1overf")):
        return None
    if n.startswith("onoise.m.xlna.") and n.endswith(".id"):
        return "mos_channel"
    if n.startswith("onoise.m.xlna.") and n.endswith(".1overf"):
        return "mos_flicker"
    if re.match(r"onoise\.m\.xlna\.xm\d\.m0\.(rg|rd|rs|rb\w+|ig\w)$", n):
        return "mos_other"
    if re.match(r"onoise_r\.xlna\.rm\dg$", n):
        return "gate_res"
    if re.match(r"onoise_r\.xlna\.x(lg|ld|ls)\.", n) and not n.endswith(("_thermal", "_1overf")):
        return "spiral_loss"
    if re.match(r"onoise_r\.xlna\.rp_", n) or n == "onoise_rp_rfin":
        return "routes"
    if "xrbg" in n:
        return "bias_res"
    if re.match(r"onoise_d\.xlna\.desd\w+$", n) or re.match(r"onoise_d\.xlna\.desd\w+_rs$", n):
        return "esd_diode" if not n.endswith("_rs") else None
    return None


def class_sums(d):
    out = {}
    for k, v in d.items():
        c = classify(k)
        if c is None or c == "source":
            continue
        out[c] = out.get(c, 0.0) + v * v
    return out


# ----------------------------------------------------------------------------- LNA stage
def stage_lna():
    log(f"LNA stage  corner={args.corner} T={args.temp} C  K={K}  NT={NT*1e12:.0f} ps  tstop={args.tstop*1e9:.0f} ns  seeds={args.seeds}")
    routes = S.load_routes()
    B.write_lib()
    sim.PASSIVES = ""                       # passives are put into each netlist (parallel runs)
    coef = calibrate_trnoise()
    sid, sid_info = lna_bias_sid(routes)

    # --- reference from .noise / .sp
    p = {**B.params(), "PAR": routes}
    sp = tb_lna.evaluate(p, name="nfc_sp", corner=args.corner, temp=args.temp)
    sim.PASSIVES = ""
    nf_sp = sp["at"]["nf"]
    log(f".sp NF(3.5 GHz) = {nf_sp:.3f} dB, S21={sp['at']['s21']:.2f} dB")
    fgrid = np.linspace(BAND[0], BAND[1], 11)
    rows, ac = noise_reference(routes, list(fgrid))
    kt4 = 4 * K_B * TEMP_K
    ref = []
    for f, d in rows:
        s_src = d["onoise_rs"] ** 2
        s_tot = d["onoise_spectrum"] ** 2
        ref.append(dict(f=f, F=s_tot / s_src, s_src=s_src, s_tot=s_tot, cls=class_sums(d),
                        nf_dB=10 * math.log10(s_tot / s_src)))
    r35 = [r for r in ref if abs(r["f"] - D.F_RF) < 1e3][0]
    log(f".noise F at 3.5 GHz = {r35['nf_dB']:.3f} dB (circuit temperature {args.temp} C; "
        f".sp uses T0=290 K)")
    cls35 = {k: v / r35["s_src"] for k, v in r35["cls"].items()}
    for k, v in sorted(cls35.items(), key=lambda x: -x[1]):
        log(f"   .noise  {k:12s} F-contribution {v:.4f}")
    rb = [r for r in ref if BAND[0] - 1 <= r["f"] <= BAND[1] + 1]
    F_ref_band = sum(r["s_tot"] for r in rb) / sum(r["s_src"] for r in rb)

    fa = ac["frequency"].real if "frequency" in ac else ac[list(ac)[0]].real
    h2 = np.abs(ac["v(out)"]) ** 2          # |out/Vrf|^2
    # --- transient runs
    seeds = list(range(1, args.seeds + 1))

    def meas(kind, s):
        src = kind in ("src", "all")
        dev = kind in ("dev", "all")
        body = lna_text(routes, sid, src, dev)
        f, pxx, dur = tran_psd(f"nfc_lna_{kind}{s}", body, args.tstop, s, "v(out)", BAND[0], BAND[1])
        return f, pxx, dur

    res = {}
    for kind in ("dev", "src", "all"):
        t1 = time.time()
        with ThreadPoolExecutor(args.workers) as ex:
            out = list(ex.map(lambda s: meas(kind, s), seeds))
        res[kind] = out
        durs = [o[2] for o in out]
        log(f"transient '{kind}': {len(seeds)} seeds, wall {time.time()-t1:.0f} s, per-run {np.mean(durs):.0f} s")
    f = res["dev"][0][0]
    h2f = np.interp(f, fa, h2)
    g = np.polyval(coef, f / 1e9)
    s_src_exact = (K ** 2) * kt4 * 50.0 * h2f * g          # V2/Hz at out, source noise exactly

    def band_ratio(kind, extra=0.0):
        vals = []
        for (_, pxx, _) in res[kind]:
            vals.append(pxx.sum() / s_src_exact.sum())
        a = np.array(vals)
        return float(a.mean()), float(a.std(ddof=1) / math.sqrt(len(a)))

    dev_r, dev_e = band_ratio("dev")
    src_r, src_e = band_ratio("src")
    all_r, all_e = band_ratio("all")
    F_tran = 1 + dev_r
    F_tran_all = all_r
    e_F = dev_e
    nf_tran = 10 * math.log10(F_tran)
    nf_ref = 10 * math.log10(F_ref_band)
    lo = 10 * math.log10(1 + max(dev_r - 1.0 * dev_e, 1e-9))
    hi = 10 * math.log10(1 + dev_r + dev_e)
    log(f"source-only transient / exact source PSD = {src_r:.3f} +- {src_e:.3f} (1 = estimator and TRNOISE shape OK)")
    log(f"band {BAND[0]/1e9:.1f}-{BAND[1]/1e9:.1f} GHz:  NF(.noise) = {nf_ref:.3f} dB   NF(transient dev/src) = {nf_tran:.3f} dB (+{hi-nf_tran:.2f}/-{nf_tran-lo:.2f})")
    log(f"                    NF(transient all/exact src) = {10*math.log10(F_tran_all):.3f} dB (cross-check)")
    # sub-bands: transient (mean +- s.e. over seeds) against .noise at the same frequencies
    subs = {}
    for lo_b, hi_b in ((BAND[0], BAND[1]), (3.4e9, 3.6e9), (3.0e9, 3.4e9), (3.6e9, 4.0e9)):
        m = (f >= lo_b) & (f <= hi_b)
        arr = np.array([pxx[m].sum() / s_src_exact[m].sum() for (_, pxx, _) in res["dev"]])
        rr = [r for r in ref if lo_b - 1 <= r["f"] <= hi_b + 1]
        fr = sum(r["s_tot"] for r in rr) / sum(r["s_src"] for r in rr)
        n_t = 10 * math.log10(1 + arr.mean())
        se = arr.std(ddof=1) / math.sqrt(len(arr))
        subs[f"{lo_b/1e9:.1f}-{hi_b/1e9:.1f}GHz"] = dict(
            nf_noise_dB=10 * math.log10(fr), nf_tran_dB=n_t,
            se_dB=10 * math.log10(1 + arr.mean() + se) - n_t, diff_dB=n_t - 10 * math.log10(fr))
        log(f"  band {lo_b/1e9:.1f}-{hi_b/1e9:.1f} GHz: .noise {10*math.log10(fr):.3f}  transient {n_t:.3f} "
            f"(+-{subs[f'{lo_b/1e9:.1f}-{hi_b/1e9:.1f}GHz']['se_dB']:.2f}) dB")
    # the chapter-6 estimator on the same records: one 'all' and one 'src' periodogram, 100 MHz wide
    old = []
    for s_ in seeds:
        da = sim.load(f"nfc_lna_all{s_}")
        ds = sim.load(f"nfc_lna_src{s_}")
        pa = N.psd_band(da["time"], da["v(out)"], args.tstop * 0.2, args.tstop, 2e-12, 3.45e9, 3.55e9)[0]
        ps = N.psd_band(ds["time"], ds["v(out)"], args.tstop * 0.2, args.tstop, 2e-12, 3.45e9, 3.55e9)[0]
        old.append(10 * math.log10(pa / ps))
    old = np.array(old)
    log(f"chapter-6 estimator (single periodogram ratio, 3.45-3.55 GHz) over {len(old)} seeds: "
        f"mean {old.mean():.2f} dB, std {old.std(ddof=1):.2f} dB, min {old.min():.2f}, max {old.max():.2f}")
    nf_c_t = subs["3.4-3.6GHz"]["nf_tran_dB"]
    out = dict(
        corner=args.corner, temp_C=args.temp, K=K, NT_s=NT, tstop_s=args.tstop, seeds=args.seeds, band_Hz=BAND,
        nf_sp_3p5GHz_dB=nf_sp, nf_noise_3p5GHz_dB=r35["nf_dB"],
        nf_noise_band_dB=nf_ref, nf_tran_band_dB=nf_tran, nf_tran_band_hi_dB=hi, nf_tran_band_lo_dB=lo,
        nf_tran_allcheck_band_dB=10 * math.log10(F_tran_all),
        src_only_over_exact=src_r, src_only_se=src_e,
        nf_tran_3p4_3p6_dB=nf_c_t, subbands=subs,
        old_estimator_nf_dB=dict(values=old.tolist(), mean=float(old.mean()), std=float(old.std(ddof=1))),
        diff_band_dB=nf_tran - nf_ref, sid=sid_info,
        noise_contrib_3p5GHz_F=cls35,
        ref_by_freq=[dict(f=r["f"], nf_dB=r["nf_dB"]) for r in ref],
        runtime_s=time.time() - T0,
        per_run_s=float(np.mean([o[2] for o in res["all"]])),
    )
    (OUT / "data" / f"nf_lna_check_{TAG}.json").write_text(json.dumps(out, indent=2, default=float))
    log("wrote", OUT / "data" / f"nf_lna_check_{TAG}.json")
    return out


# ----------------------------------------------------------------------------- system stage
IF_BAND = (40e6, 240e6)
IF_TONES = [50e6, 80e6, 110e6, 140e6, 170e6, 200e6, 230e6]      # multiples of 10 MHz (T = 100 ns window)
SYS_FETS = {   # name: (design key, hierarchical instance path, probe frequency)
    "m1": ("M1", "xlna.xm1", 3.5e9), "m2": ("M2", "xlna.xm2", 3.5e9),
    "mrf1": ("MRF", "xmix.xmrf1", 3.5e9), "mrf2": ("MRF", "xmix.xmrf2", 3.5e9),
    "mtma": ("MTMH", "xmix.xmtma", 1e8), "mtmb": ("MTMH", "xmix.xmtmb", 1e8),
    "mlo1": ("MLO", "xmix.xmlo1", 1e8), "mlo2": ("MLO", "xmix.xmlo2", 1e8),
    "mlo3": ("MLO", "xmix.xmlo3", 1e8), "mlo4": ("MLO", "xmix.xmlo4", 1e8),
}


def sys_sid(routes, apk):
    """Drain noise density of every FET at its own operating point (FET alone, .noise)."""
    body = N.receiver(routes, apk, {}, C_NOM, 0.0)
    pas = sim.PASSIVES
    sim.PASSIVES = ""
    probes = " ".join(f"@m.{p}.m0[vgs] @m.{p}.m0[vds] @m.{p}.m0[vbs]" for _, p, _ in SYS_FETS.values())
    op = N._opmap(_run("nfs_op", pas + "\n" + body, f"op\nprint {probes}\n", timeout=600))
    sid, info = {}, {}
    for name, (key, path, fr) in SYS_FETS.items():
        i = N.mos_sid(f"nfs_sid_{name}", D.FET[key], op[f"@m.{path}.m0[vgs]"], op[f"@m.{path}.m0[vds]"],
                      op[f"@m.{path}.m0[vbs]"], fr)
        sid[name] = i["sid"]
        info[name] = dict(sid=i["sid"], gm=i["gm"], gamma=i["gamma"], f_probe=fr)
        log(f"  {name:5} gm={i['gm']*1e3:6.2f} mS gamma={i['gamma']:.2f} Sid={i['sid']:.3e} A2/Hz @ {fr/1e9:.1f} GHz")
    return sid, info


def sys_text(routes, apk, sid, variant, tones=None):
    """variant: tone | src | lna | mix | fix.
    lna = every noise source except the mixer subcircuit and the IF test load (LNA devices, spirals, routes, bias),
    mix = noise sources inside .subckt mixer, fix = the two 10 kohm IF test loads, src = 50 ohm source only.
    The source noise is a Norton current: the chapter-6 code used a TRNOISE *voltage* source with the
    current-source calibration constant, which is 1.3x off (C_voltage 2.28 vs C_low 1.75 in nf_cal.json)."""
    if variant in ("tone", "src"):
        text = N.receiver(routes, apk, {}, C_NOM, 0.0)
    else:
        text = N.receiver(routes, apk, sid, C_NOM, K)
    pas = sim.PASSIVES
    sim.PASSIVES = ""          # N.receiver() overwrites this global; the passives travel inside the body instead
    out, sub = [], None
    for ln in (pas + "\n" + text).splitlines():
        if ln.startswith(".subckt"):
            sub = ln.split()[1]
        elif ln.startswith(".ends"):
            sub = None
        if ln.startswith("In"):
            fix = ln.startswith(("Inifpl", "Inifnl"))
            grp = "fix" if fix else ("mix" if sub == "mixer" else "lna")
            if variant in ("lna", "mix", "fix") and grp != variant:
                continue
        if re.match(r"^Vrf s0 0", ln):
            if variant == "tone":
                emf = 2 * dsp.vpk_from_dbm(-45.0)
                q = "s0"
                for i, ftn in enumerate(tones):
                    out.append(f"Vt{i} {q} q{i} SIN(0 {emf:.6e} {ftn:.8e})")
                    q = f"q{i}"
                out.append(f"Vtend {q} 0 0")
            else:
                out.append("Vrf s0 0 DC 0")
                if variant == "src":
                    na = na_for((K ** 2) * 4 * K_B * TEMP_K / 50.0)
                    out.append(f"Insrc rfin 0 DC 0 TRNOISE({na:.6e} {NT} 0 0)")
            continue
        out.append(ln)
    return "\n".join(out)


def sys_gains(routes, apk):
    """Conversion gain (diff IF peak / matched-input peak) versus IF frequency, signal and image side."""
    res = {}
    for side, sgn in (("sig", -1), ("img", +1)):
        tones = [D.F_LO + sgn * fi for fi in IF_TONES]
        body = sys_text(routes, apk, {}, "tone", tones)
        ctl = f"tran 2p 200n 0 2p\nwrdata {sim.wr('nfs_tone_'+side)} v(ifp) v(ifn)\n"
        _run("nfs_tone_" + side, body, ctl, timeout=3600)
        d = sim.load("nfs_tone_" + side)
        vif = d["v(ifp)"] - d["v(ifn)"]
        fa, aa = dsp.spectrum(d["time"], vif, 100e-9, 200e-9, window="bh")
        vin = dsp.vpk_from_dbm(-45.0)
        res[side] = np.array([dsp.tone(fa, aa, fi) / vin for fi in IF_TONES])
        log(f"  CG {side}: " + " ".join(f"{20*math.log10(g):.2f}" for g in res[side]) + " dB at IF " +
            "/".join(f"{x/1e6:.0f}" for x in IF_TONES) + " MHz")
    return res


def sys_other_paths(routes, apk, gains):
    """Extra conversion paths of source noise to the IF band: direct feedthrough and k*LO +- IF (k=2..4).
    One multitone run; each tone has its own IF line.  Returns the power ratio to the signal-sideband path."""
    probes = [("direct", 0, 0, 60e6), ("2LO-IF", 2, -1, 90e6), ("2LO+IF", 2, +1, 120e6), ("3LO-IF", 3, -1, 150e6),
              ("3LO+IF", 3, +1, 180e6), ("4LO-IF", 4, -1, 210e6), ("4LO+IF", 4, +1, 240e6)]
    tones = [fi if k == 0 else k * D.F_LO + sg * fi for (_, k, sg, fi) in probes]
    body = sys_text(routes, apk, {}, "tone", tones)
    _run("nfs_tone_other", body, f"tran 2p 200n 0 2p\nwrdata {sim.wr('nfs_tone_other')} v(ifp) v(ifn)", timeout=3600)
    d = sim.load("nfs_tone_other")
    fa, aa = dsp.spectrum(d["time"], d["v(ifp)"] - d["v(ifn)"], 100e-9, 200e-9, window="bh")
    vin = dsp.vpk_from_dbm(-45.0)
    c = np.polyfit(np.array(IF_TONES) / 1e6, np.log(gains["sig"]), 2)
    rho, tot = {}, 0.0
    for (name, k, sg, fi), ft in zip(probes, tones):
        gk = dsp.tone(fa, aa, fi) / vin
        gs = math.exp(np.polyval(c, fi / 1e6))
        rho[name] = (gk / gs) ** 2
        tot += rho[name]
        log(f"  other path {name:7s} tone {ft/1e9:7.3f} GHz -> IF {fi/1e6:.0f} MHz: {20*math.log10(gk):7.2f} dB "
            f"({10*math.log10(rho[name]+1e-30):7.2f} dB rel. signal path)")
    return rho, tot


def stage_sys():
    log(f"SYSTEM stage  corner={args.corner} T={args.temp} C  R_DEG={D.R['RDEG']:.0f}  K={K}  tstop={args.tstop*1e9:.0f} ns seeds={args.seeds}")
    routes = S.load_routes()
    B.write_lib()
    sim.PASSIVES = ""
    coef = calibrate_trnoise()
    vco = json.loads((DESIGN / "data" / "vco_pn.json").read_text())
    apk = vco["amp"]["vpk"] / 2
    log(f"ideal LO: {2*apk:.3f} Vpk differential (from data/vco_pn.json)")
    sid, sid_info = sys_sid(routes, apk)
    gains = sys_gains(routes, apk)
    others = sys_other_paths(routes, apk, gains) if args.check_src else None
    kt = K_B * TEMP_K
    seeds = list(range(1, args.seeds + 1))
    kinds = ["lna", "mix", "fix"] + (["src"] if args.check_src else [])
    res = {}
    for kind in kinds:
        t1 = time.time()
        nsd = seeds if kind in ("lna", "mix") else seeds[:4]
        body_k = sys_text(routes, apk, sid, kind)        # built once, in this thread (sim.PASSIVES is global)

        def one(s, kind=kind, body_k=body_k):
            body = body_k
            ctl = f"""
setseed {s}
option method=gear reltol=1e-4
tran 2p {args.tstop} 0 2p
wrdata {sim.wr(f'nfs_{kind}{s}')} v(ifp) v(ifn)
"""
            t2 = time.time()
            _run(f"nfs_{kind}{s}", body, ctl)
            d = sim.load(f"nfs_{kind}{s}")
            f, p, _ = welch(d["time"], d["v(ifp)"] - d["v(ifn)"], 40e-9, args.tstop, 2e-12, 40e-9, *IF_BAND)
            return f, p, time.time() - t2

        with ThreadPoolExecutor(args.workers) as ex:
            res[kind] = list(ex.map(one, nsd))
        log(f"transient '{kind}': {len(nsd)} seeds, wall {time.time()-t1:.0f} s, per-run {np.mean([o[2] for o in res[kind]]):.0f} s")
    f = res["lna"][0][0]

    def gfun(side):
        c = np.polyfit(np.array(IF_TONES) / 1e6, np.log(gains[side]), 2)
        return np.exp(np.polyval(c, f / 1e6))

    gs, gi = gfun("sig"), gfun("img")
    s_sig = K ** 2 * kt * 50 * np.polyval(coef, (D.F_LO - f) / 1e9) * gs ** 2
    s_img = K ** 2 * kt * 50 * np.polyval(coef, (D.F_LO + f) / 1e9) * gi ** 2
    r_img = s_img.sum() / s_sig.sum()
    log(f"image / signal conversion power ratio r = {r_img:.3f}  (chapter 6: 0.469)")

    def stat(kind):
        a = np.array([p.sum() / s_sig.sum() for (_, p, _) in res[kind]])
        return float(a.mean()), float(a.std(ddof=1) / math.sqrt(len(a)))

    d_lna, e_lna = stat("lna")
    d_mix, e_mix = stat("mix")
    d_fix, e_fix = stat("fix")
    F_ssb = 1 + r_img + d_lna + d_mix + d_fix
    F_chip = F_ssb - d_fix
    se = math.sqrt(e_lna ** 2 + e_mix ** 2 + e_fix ** 2)
    se_chip = math.sqrt(e_lna ** 2 + e_mix ** 2)
    nf = 10 * math.log10(F_ssb)
    nf_chip = 10 * math.log10(F_chip)
    out = dict(
        corner=args.corner, temp_C=args.temp, rdeg=D.R["RDEG"], K=K, NT_s=NT, tstop_s=args.tstop, seeds=args.seeds,
        if_band_Hz=IF_BAND, lo_vpk_diff=2 * apk, r_image=r_img,
        cg_sig_dB=[20 * math.log10(g) for g in gains["sig"]], cg_img_dB=[20 * math.log10(g) for g in gains["img"]],
        if_tones_Hz=IF_TONES,
        F_terms_rel_to_signal_source=dict(source=1.0, image=r_img, lna_chain=d_lna, mixer=d_mix, if_test_load_10k=d_fix),
        F_terms_se=dict(lna_chain=e_lna, mixer=e_mix, if_test_load_10k=e_fix),
        F_ssb_with_test_load=F_ssb, nf_ssb_with_test_load_dB=nf,
        F_ssb_chip=F_chip, nf_ssb_dB=nf_chip,
        nf_ssb_hi_dB=10 * math.log10(F_chip + se_chip), nf_ssb_lo_dB=10 * math.log10(F_chip - se_chip),
        nf_ratio_definition_dB=10 * math.log10(F_chip / (1 + r_img)),
        sid=sid_info, runtime_s=time.time() - T0,
        per_run_s={k: float(np.mean([o[2] for o in v])) for k, v in res.items()},
    )
    if "src" in res:
        sm = np.mean([p.sum() for (_, p, _) in res["src"]])
        out["src_transient_over_exact_sig_plus_img"] = float(sm / (s_sig.sum() + s_img.sum()))
        out["other_paths_rel_signal"] = others[0]
        out["other_paths_predicted_over_sig_plus_img"] = others[1] / (1 + r_img)
        log(f"source-only transient / (exact signal+image conversion) = {out['src_transient_over_exact_sig_plus_img']:.3f};"
            f" other paths from the tone probes would add {out['other_paths_predicted_over_sig_plus_img']:.3f}")
    log(f"F terms (relative to signal-band source noise): source 1, image {r_img:.3f}, LNA chain {d_lna:.3f}+-{e_lna:.3f}, "
        f"mixer {d_mix:.3f}+-{e_mix:.3f}, IF test load {d_fix:.3f}")
    log(f"SSB NF (chip) = {nf_chip:.2f} dB  (+{out['nf_ssb_hi_dB']-nf_chip:.2f}/-{nf_chip-out['nf_ssb_lo_dB']:.2f}); with the 10k IF test load {nf:.2f} dB; "
        f"ratio-type (chapter-6 style, S_all/S_src) {out['nf_ratio_definition_dB']:.2f} dB")
    (OUT / "data" / f"nf_sys_full_{TAG}.json").write_text(json.dumps(out, indent=2, default=float))
    return out


if __name__ == "__main__":
    if args.stage in ("lna", "all"):
        stage_lna()
    if args.stage in ("sys", "all"):
        stage_sys()
    if args.stage == "cal":
        sim.PASSIVES = ""
        calibrate_trnoise()
