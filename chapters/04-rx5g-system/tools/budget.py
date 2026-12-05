#!/usr/bin/env python3
"""Receiver budget for the planning stage: cascaded gain, NF (Friis) and IIP3 of LNA + mixer.

Before any block is designed you split the system specification into block targets. This script
does that arithmetic and shows the central trade-off: more LNA gain hides the mixer's noise but
makes the mixer compress first.

    python3 tools/budget.py                 # table for the planning values below + img/b1_budget.png

The block numbers below are PLANNING ASSUMPTIONS (typical values for a 0.18 um CMOS LNA and
Gilbert mixer), not simulation results. Section 2 of the chapter compares them with what the
finished RX-5G design actually achieved.
"""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

IMG = Path(__file__).resolve().parents[1] / "img"
IMG.mkdir(exist_ok=True)

# ----- planning assumptions (edit these) -----------------------------------------------------
LNA = dict(gain_db=15.0, nf_db=2.5, iip3_dbm=-5.0)       # inductively degenerated cascode LNA
MIX = dict(gain_db=10.0, nf_db=12.0, iip3_dbm=5.0)        # active Gilbert mixer, SSB NF
SPEC = dict(nf_db=4.0, gain_db=25.0, iip3_dbm=-20.0)      # system targets of the RX-5G project


def db2lin(x):
    return 10 ** (x / 10)


def lin2db(x):
    return 10 * math.log10(x)


def cascade(stages):
    """stages: list of dict(gain_db, nf_db, iip3_dbm) -> (gain_db, nf_db, iip3_dbm)."""
    g_tot, f_tot, inv_ip3 = 1.0, 1.0, 0.0
    for i, s in enumerate(stages):
        f = db2lin(s["nf_db"])
        f_tot = f if i == 0 else f_tot + (f - 1) / g_tot          # Friis
        inv_ip3 += g_tot / (db2lin(s["iip3_dbm"]) * 1.0)          # input-referred, mW
        g_tot *= db2lin(s["gain_db"])
    return lin2db(g_tot), lin2db(f_tot), lin2db(1 / inv_ip3)


def main():
    g, nf, ip3 = cascade([LNA, MIX])
    print("planning values  LNA: G=%.1f dB NF=%.1f dB IIP3=%.1f dBm | mixer: G=%.1f dB NF=%.1f dB IIP3=%.1f dBm"
          % (LNA["gain_db"], LNA["nf_db"], LNA["iip3_dbm"], MIX["gain_db"], MIX["nf_db"], MIX["iip3_dbm"]))
    print(f"cascade          G = {g:5.1f} dB (spec > {SPEC['gain_db']})   NF = {nf:4.2f} dB (spec < {SPEC['nf_db']})   "
          f"IIP3 = {ip3:6.1f} dBm (spec > {SPEC['iip3_dbm']})")
    share = (db2lin(MIX["nf_db"]) - 1) / db2lin(LNA["gain_db"]) / (db2lin(nf) - 1)
    print(f"mixer share of (F-1): {100*share:.0f} %")

    gl = np.linspace(5, 30, 101)
    nfs, ip3s = [], []
    for x in gl:
        _, n, i = cascade([dict(LNA, gain_db=x), MIX])
        nfs.append(n)
        ip3s.append(i)
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    ax[0].plot(gl, nfs, lw=2)
    ax[0].axhline(LNA["nf_db"], color="k", ls=":", lw=1, label="LNA alone")
    ax[0].axhline(SPEC["nf_db"], color="C3", ls="--", lw=1, label="system spec")
    ax[0].set(xlabel="LNA gain (dB)", ylabel="system NF (dB)", title="More LNA gain hides the mixer noise")
    ax[0].legend()
    ax[1].plot(gl, ip3s, lw=2, color="C1")
    ax[1].axhline(SPEC["iip3_dbm"], color="C3", ls="--", lw=1, label="system spec")
    ax[1].set(xlabel="LNA gain (dB)", ylabel="system IIP3 (dBm)", title="...but the mixer then overloads first")
    ax[1].legend()
    for a in ax:
        a.axvline(LNA["gain_db"], color="0.5", lw=.8)
        a.grid(alpha=.35)
    fig.tight_layout()
    fig.savefig(IMG / "b1_budget.png", dpi=110)
    print("figure img/b1_budget.png")


if __name__ == "__main__":
    main()
