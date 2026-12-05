#!/usr/bin/env python3
"""Topic 6: image rejection with a quadrature (I/Q) mixer - circuit-level proof of concept.

    cd /root/rx5g_ch5/projects/rx5g_student && python3 <tutorial>/tools/iq_tb.py

Two copies of the project mixer share the LNA output. The I mixer gets LO = cos, the Q mixer LO = sin
(ideal sources, optional phase error dphi and amplitude error dA on the Q LO). The two IF outputs are
combined as z = I + jQ, which is what an IF polyphase filter (or a digital Hilbert transform) does:
the wanted signal (f_RF = f_LO - 100 MHz) and the image (f_LO + 100 MHz) end up at opposite signs of
the complex IF frequency. IRR = (wanted at its IF) / (image at the same IF), both from -40 dBm inputs.
A single mixer (I only) has no rejection: both land on 100 MHz (chapter 4: image CG only ~3 dB lower).
Theory for gain error e and phase error t (rad): IRR ~ 4 / (e^2 + t^2).
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, os.getcwd())
import numpy as np  # noqa: E402

import blocks as B  # noqa: E402
import design as D  # noqa: E402
import dsp  # noqa: E402
import sim  # noqa: E402
import system as S  # noqa: E402

TUT = Path(__file__).resolve().parents[1]
LOPK = 0.55
PIN = -40.0
F_WANT, F_IMG = D.F_LO - D.F_IF, D.F_LO + D.F_IF


def run(args):
    tag, frf, dphi, da = args
    p = B.params()
    aq = LOPK * (1 + da)
    # ngspice sin(VO VA FREQ TD THETA PHASE): phase in degrees
    lo = [f"Vlip lip 0 dc 0 sin(0 {LOPK} {D.F_LO} 0 0 90)", f"Vlin lin 0 dc 0 sin(0 {LOPK} {D.F_LO} 0 0 270)",
          f"Vlqp lqp 0 dc 0 sin(0 {aq} {D.F_LO} 0 0 {dphi})", f"Vlqn lqn 0 dc 0 sin(0 {aq} {D.F_LO} 0 0 {180 + dphi})"]
    body = [B.lna(p), B.mixer(p), B.bias(p),
            f"Vdd18 vdd18 0 {D.VDD_LNA}", f"Vdd33 vdd33 0 {D.VDD_MIX}", f"Ib vdd33 ibias {D.IBIAS}",
            "Xb ibias vb vbt vcmlo vcmrf vdd33 0 bias", "Xl rfin lnaout vdd18 vb 0 lna",
            "XmI lnaout lip lin iip iin vdd33 vbt vcmrf vcmlo 0 mixer",
            "XmQ lnaout lqp lqn qip qin vdd33 vbt vcmrf vcmlo 0 mixer", *lo,
            f"Crfpad rfin 0 {S.PAD_C}"]
    for n in ("iip", "iin", "qip", "qin"):
        body += [f"C{n} {n} 0 {1e-12 + S.PAD_C}", f"R{n} {n} 0 10k"]
    body += [f"Vrf s0 s1 dc 0 sin(0 {2 * dsp.vpk_from_dbm(PIN):.6e} {frf})", "Vrfg s1 0 0", "Rs s0 rfin 50"]
    B.write_lib(p["SP"])
    name = f"c5_iq_{tag}"
    sim.run(name, "\n".join(body), f"tran 2p 230n 0 2p\nwrdata {sim.wr(name)} v(iip) v(iin) v(qip) v(qin)")
    d = sim.load(name)
    t = d["time"]
    tu = np.arange(30e-9, 230e-9, 2e-12)
    i = np.interp(tu, t, d["v(iip)"] - d["v(iin)"])
    q = np.interp(tu, t, d["v(qip)"] - d["v(qin)"])
    w = np.blackman(len(tu))
    f = np.fft.fftfreq(len(tu), 2e-12)

    def amp(x, f0):
        X = np.fft.fft((x - x.mean()) * w)
        k = int(np.argmin(abs(f - f0)))
        return float(np.sqrt((abs(X[k - 2:k + 3]) ** 2).sum()))
    z = i + 1j * q
    return tag, dict(zpos=amp(z, D.F_IF), zneg=amp(z, -D.F_IF), i_only=amp(i, D.F_IF))


if __name__ == "__main__":
    cases = [(0.0, 0.0), (1.0, 0.0), (3.0, 0.0), (0.0, 0.05), (3.0, 0.05)]
    jobs = []
    for dphi, da in cases:
        for kind, frf in (("w", F_WANT), ("i", F_IMG)):
            jobs.append((f"{kind}_p{dphi:g}_a{da:g}", frf, dphi, da))
    with ProcessPoolExecutor(5) as ex:
        res = dict(ex.map(run, jobs))
    rows = []
    for dphi, da in cases:
        w, im = res[f"w_p{dphi:g}_a{da:g}"], res[f"i_p{dphi:g}_a{da:g}"]
        # the wanted signal sits on one sign of the complex IF; use that sign for both inputs
        key = "zpos" if w["zpos"] > w["zneg"] else "zneg"
        irr = 20 * np.log10(w[key] / im[key])
        irr_single = 20 * np.log10(w["i_only"] / im["i_only"])
        th = np.radians(dphi)
        theory = 10 * np.log10(4 / (da ** 2 + th ** 2)) if (da or dphi) else float("inf")
        rows.append(dict(dphi=dphi, da=da, irr=float(irr), irr_single=float(irr_single), theory=float(theory)))
        print(f"LO phase error {dphi:3.0f} deg, amplitude error {da*100:3.0f} %:  IRR (I+jQ) = {irr:5.1f} dB   "
              f"theory {theory:5.1f} dB   single mixer (I only) {irr_single:4.1f} dB", flush=True)
    (TUT / "data" / "iq_tb.json").write_text(json.dumps(rows, indent=1))
