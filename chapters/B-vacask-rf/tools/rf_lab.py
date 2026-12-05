"""Appendix B: harmonic balance (VACASK) vs transient + FFT (VACASK, ngspice) on chapter 0's LNA.

Run in WSL after appendix A (needs ~/.vacask_env and appendix A's sim/lna/lna_body.inc):
    python3 rf_lab.py setup                 # copy the LNA, write BSIM4.8 ngspice cards
    python3 rf_lab.py hb1                   # single-tone HB power sweep  -> data/hb1.json
    python3 rf_lab.py hb2 <df_MHz>          # two-tone HB power sweep     -> data/hb2_<df>.json
    python3 rf_lab.py tran <sim> <kind> <pav_dBm> <df_MHz> <tstop_ns> <reltol>
        sim = vacask | ngspice, kind = 1tone | 2tone   -> data/tran_*.json

Power is the available power of a 50 ohm source: EMF amplitude = sqrt(8 * 50 * Pav).
Gain is transducer gain P_load / Pav = (2 |Vout| / EMF)^2.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

H = Path(__file__).resolve().parent.parent              # docs/vacask_rf_tutorial
A = H.parent / "vacask_tutorial"                         # appendix A
REPO = H.parents[1]
PDK = REPO / "pdk/Chipathon2025/models_updated_2025.07.19/ngspice"
SIM, DATA = H / "sim", H / "data"
F0 = 3.5e9
TIGHT = "reltol=1e-7 vntol=1e-12 abstol=1e-15"          # see guide: IM3 needs tight tolerances


def emf(pav_dbm: float) -> float:
    return float(np.sqrt(8 * 50 * 1e-3 * 10 ** (pav_dbm / 10)))


def dbm(v_peak) -> float:
    return float(10 * np.log10(np.abs(v_peak) ** 2 / 2 / 50 / 1e-3))


def tones(kind: str, df_mhz: float) -> list[float]:
    return [F0] if kind == "1tone" else [F0, F0 + df_mhz * 1e6]


# ---------------------------------------------------------------- setup
def setup():
    for d in ("hb", "tran", "ngspice/v48"):
        (SIM / d).mkdir(parents=True, exist_ok=True)
    DATA.mkdir(exist_ok=True)
    for f in ("lna_common.inc", "lna_body.inc"):
        for d in ("hb", "tran"):
            shutil.copy(A / "sim/lna" / f, SIM / d / f)
    sys.path.insert(0, str(A / "tools"))
    import make_sims                                     # appendix A: chapter 0's LNA netlist
    for f in ("design.ngspice", "sm141064.ngspice", "sm141064_mim.ngspice", "smbb000149.ngspice"):
        t = (PDK / f).read_text(encoding="latin1")
        t = re.sub(r"version\s*=\s*4\.[56]", "version = 4.8", t)   # same BSIM4 version as VACASK
        t = re.sub(r"\s+mulu0\s*=\s*'[^']*'", "", t)
        (SIM / "ngspice/v48" / f).write_text(t, encoding="latin1")
    (SIM / "ngspice/lna_body.cir").write_text(make_sims.lna_body())
    print("setup done")


# ---------------------------------------------------------------- VACASK HB
def vacask_hb(name: str, kind: str, df_mhz: float, pavs: list[float], nharm: int, immax: int,
              tol: str = TIGHT, truncate: str = "hybrid") -> str:
    """HB power sweep. Both tones use the EMF amplitude parameter `a`, which the sweep changes."""
    fs = tones(kind, df_mhz)
    src = (f'  vs1 (p n) v type="sine" sinedc=0 ampl=a freq={fs[0]:.6e}\n' if kind == "1tone" else
           f'  vs1 (p m) v type="sine" sinedc=0 ampl=a freq={fs[0]:.6e}\n'
           f'  vs2 (m n) v type="sine" sinedc=0 ampl=a freq={fs[1]:.6e}\n')
    fr = "[" + ", ".join(f"{f:.6e}" for f in fs) + "]"
    vals = "[" + ", ".join(f"{emf(p):.6e}" for p in pavs) + "]"
    what = "3.5 GHz" if kind == "1tone" else f"3.5 GHz + {df_mhz:g} MHz"
    return f"""{name}: chapter 0 LNA, {kind} HB power sweep ({what})

include "lna_common.inc"

// one or two series sine sources with the same EMF amplitude a (swept below)
subckt tones(p n)
  parameters a=1e-3
{src}ends

xsrc (src 0) tones a={emf(pavs[0]):.6e}
rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50

control
  options temp=27 {tol}
  save v(out)
  // A 1-harmonic HB converges easily from scratch and seeds the full HB (nodeset).
  // Each sweep step then starts from the previous step's solution (store = nodeset).
  analysis h0 hb freq={fr} nharm=1 immax=1 store="hs"
  sweep pw instance="xsrc" parameter="a" values={vals}
    analysis hb hb freq={fr} nharm={nharm} immax={immax} truncate="{truncate}" nodeset="hs" store="hs"
endc
"""


def run_hb(kind: str, df_mhz: float, pavs, nharm=7, immax=7, tol=TIGHT, tag="", truncate="hybrid"):
    name = f"hb{'1' if kind == '1tone' else '2_%g' % df_mhz}{tag}"
    d = SIM / "hb"
    (d / f"{name}.sim").write_text(vacask_hb(name, kind, df_mhz, pavs, nharm, immax, tol, truncate))
    t0 = time.perf_counter()
    p = subprocess.run(["vacask", "-qp", f"{name}.sim"], cwd=d, capture_output=True, text=True)
    wall = time.perf_counter() - t0
    if p.returncode or not (d / "hb.raw").exists():
        raise SystemExit(p.stdout[-2000:] + p.stderr[-2000:])
    from rawfile import rawread
    r = rawread(str(d / "hb.raw")).get()
    f = r["frequency"].real
    n = len(f) // len(pavs)
    f, v = f[:n], r["out"].reshape(len(pavs), n)
    fs = tones(kind, df_mhz)
    out = {"kind": kind, "df_MHz": df_mhz, "nharm": nharm, "immax": immax, "tol": tol, "truncate": truncate,
           "n_freq": int(n),
           "wall_s": wall, "pav_dBm": list(pavs), "rows": []}
    for pav, vi in zip(pavs, v):
        at = lambda x: vi[int(np.argmin(np.abs(f - x)))]
        row = {"pav": pav, "gain_dB": 20 * np.log10(2 * abs(at(fs[0])) / emf(pav)),
               "p_fund_dBm": dbm(at(fs[0]))}
        if kind == "1tone":
            row.update({f"hd{k}_dBc": 20 * np.log10(abs(at(k * F0)) / abs(at(F0))) for k in (2, 3)})
        else:
            f1, f2 = fs
            row.update({"p_fund2_dBm": dbm(at(f2)), "im3_lo_dBm": dbm(at(2 * f1 - f2)),
                        "im3_hi_dBm": dbm(at(2 * f2 - f1))})
        out["rows"].append({k: float(x) for k, x in row.items()})
    (DATA / f"{name}.json").write_text(json.dumps(out, indent=1))
    return out


# ---------------------------------------------------------------- transient references
def tran_netlist(sim: str, kind: str, pav: float, df_mhz: float, tstop: float, reltol: float) -> str:
    fs, a = tones(kind, df_mhz), emf(pav)
    if sim == "vacask":
        src = (f'vs1 (src 0) v type="sine" sinedc=0 ampl={a:.6e} freq={fs[0]:.6e}\n' if kind == "1tone" else
               f'vs1 (s1 0) v type="sine" sinedc=0 ampl={a:.6e} freq={fs[0]:.6e}\n'
               f'vs2 (src s1) v type="sine" sinedc=0 ampl={a:.6e} freq={fs[1]:.6e}\n')
        return f"""Transient reference ({kind}, {pav} dBm)

include "lna_common.inc"

{src}rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50

control
  options temp=27 reltol={reltol}
  save v(out)
  analysis tr tran step=1e-12 stop={tstop:.6e} maxstep=1e-12
endc
"""
    src = (f"Vs1 src 0 dc 0 sin(0 {a:.6e} {fs[0]:.6e})\n" if kind == "1tone" else
           f"Vs1 s1 0 dc 0 sin(0 {a:.6e} {fs[0]:.6e})\nVs2 src s1 dc 0 sin(0 {a:.6e} {fs[1]:.6e})\n")
    p = "v48"
    return f"""* transient reference ({kind}, {pav} dBm), BSIM4 4.8 cards
.include {p}/design.ngspice
.lib {p}/sm141064.ngspice typical
.lib {p}/sm141064.ngspice mimcap_typical
.lib {p}/sm141064.ngspice res_typical
.include lna_body.cir
{src}Rs src rfin 50
RL out 0 50
.options reltol={reltol}
.control
tran 1p {tstop:.6e} 0 1p
wrdata tr_out v(out)
.endc
.end
"""


def spectrum(t, v, t_end, window, freqs):
    """Phasors at freqs from the last `window` seconds before t_end (coherent: freqs * window integer)."""
    n = int(round(window / 0.25e-12))
    tg = t_end - window + np.arange(n) * window / n
    try:
        from scipy.interpolate import CubicSpline
        vg = CubicSpline(t, v)(tg)
    except ImportError:
        vg = np.interp(tg, t, v)
    return {f: 2 * np.sum(vg * np.exp(-2j * np.pi * f * (tg - tg[0]))) / n for f in freqs}


def run_tran(sim: str, kind: str, pav: float, df_mhz: float, tstop_ns: float, reltol: float):
    tstop = tstop_ns * 1e-9
    d = SIM / ("tran" if sim == "vacask" else "ngspice")
    name = f"tr_{sim}_{kind}_{pav:g}_{df_mhz:g}_{tstop_ns:g}_{reltol:g}"
    fn = d / (f"{name}.sim" if sim == "vacask" else f"{name}.cir")
    fn.write_text(tran_netlist(sim, kind, pav, df_mhz, tstop, reltol))
    cmd = ["vacask", "-qp", fn.name] if sim == "vacask" else ["ngspice", "-b", fn.name]
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=d, capture_output=True, text=True)
    wall = time.perf_counter() - t0
    if sim == "vacask":
        from rawfile import rawread
        r = rawread(str(d / "tr.raw")).get()
        t, v = r["time"].real, r["out"].real
    else:
        a = np.loadtxt(d / "tr_out")
        t, v = a[:, 0], a[:, 1]
    if len(t) < 100:
        raise SystemExit(p.stdout[-2000:] + p.stderr[-2000:])
    fs = tones(kind, df_mhz)
    window = 10e-9 if kind == "1tone" else 1 / (df_mhz * 1e6)
    want = ([F0, 2 * F0, 3 * F0] if kind == "1tone" else
            [fs[0], fs[1], 2 * fs[0] - fs[1], 2 * fs[1] - fs[0]])

    def metrics(t_end):
        s = spectrum(t, v, t_end, window, want)
        if kind == "1tone":
            a1 = abs(s[F0])
            return {"gain_dB": 20 * np.log10(2 * a1 / emf(pav)), "hd2_dBc": 20 * np.log10(abs(s[2 * F0]) / a1),
                    "hd3_dBc": 20 * np.log10(abs(s[3 * F0]) / a1)}
        return {"gain_dB": 20 * np.log10(2 * abs(s[fs[0]]) / emf(pav)), "p_fund_dBm": dbm(s[fs[0]]),
                "im3_lo_dBm": dbm(s[want[2]]), "im3_hi_dBm": dbm(s[want[3]])}

    last, prev = metrics(t[-1]), metrics(t[-1] - window)
    out = {"sim": sim, "kind": kind, "pav": pav, "df_MHz": df_mhz, "tstop_ns": tstop_ns, "reltol": reltol,
           "wall_s": wall, "points": int(len(t)), "window_ns": window * 1e9, "last": last,
           "settle_delta": {k: float(last[k] - prev[k]) for k in last}}
    out["last"] = {k: float(x) for k, x in last.items()}
    (DATA / f"{name}.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "setup":
        setup()
    elif a[0] == "hb1":
        o = run_hb("1tone", 0, [float(x) for x in np.arange(-40, 10.5, 1)])
        print(f"wall {o['wall_s']:.2f} s")
        for r in o["rows"][::5]:
            print(r)
    elif a[0] == "hb2":
        df = float(a[1])
        o = run_hb("2tone", df, [float(x) for x in np.arange(-40, -4.5, 1)], nharm=5, immax=5)
        print(f"wall {o['wall_s']:.2f} s")
        for r in o["rows"][::5]:
            print(r)
    elif a[0] == "b3":
        # B3: spectrum truncation / order convergence, two tones df = 10 MHz, low power and near P1dB
        res = []
        for tr, orders in (("hybrid", (3, 5, 7, 9)), ("diamond", (3, 5, 7, 9)), ("box", (3, 5, 7))):
            for k in orders:
                try:
                    o = run_hb("2tone", 10, [-30.0, -10.0], nharm=k, immax=k, tag=f"_b3_{tr}{k}", truncate=tr)
                except SystemExit as e:
                    msg = [l for l in str(e).splitlines() if "failed" in l or "aborted" in l][:3]
                    res.append({"truncate": tr, "order": k, "failed": msg})
                    print(f"{tr:8s} {k}  FAILED  {msg}", flush=True)
                    continue
                res.append({"truncate": tr, "order": k, "n_freq": o["n_freq"], "wall_s": o["wall_s"], "rows": o["rows"]})
                r = o["rows"]
                print(f"{tr:8s} {k}  n={o['n_freq']:3d}  {o['wall_s']:6.2f} s  "
                      f"-30: IM3 {r[0]['im3_lo_dBm']:.4f}/{r[0]['im3_hi_dBm']:.4f}  "
                      f"-10: G {r[1]['gain_dB']:.4f} IM3 {r[1]['im3_lo_dBm']:.4f}/{r[1]['im3_hi_dBm']:.4f}", flush=True)
        (DATA / "hb_b3.json").write_text(json.dumps(res, indent=1))
        for f in (DATA.glob("hb2_10_b3_*.json")):
            f.unlink()
    elif a[0] == "tran":
        o = run_tran(a[1], a[2], float(a[3]), float(a[4]), float(a[5]), float(a[6]))
        print(json.dumps(o, indent=1))
