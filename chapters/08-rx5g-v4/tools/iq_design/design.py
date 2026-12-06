"""Single source of truth for every component value of the n78 receiver front-end.

Both the SPICE netlists (blocks.py) and the layout generator (layout_top.py) read this file.
"""

from __future__ import annotations

from spiral import Spiral

F_RF = 3.5e9
F_LO = 3.6e9
F_IF = 100e6

VDD_LNA = 1.8
VDD_VCO = 1.8
VDD_MIX = 3.3
IBIAS = 100e-6
# ch5: RF input ESD, one strip of ESD_L x 1 um per diode (pd2nw to VDD18, nd2ps to GND)
ESD_L = 100.0
ESD_N = 1

# On-chip spirals: (turns, width um, spacing um, outer dimension um)
SPIRALS = {
    "LG":   Spiral("ind_lg", 4.5, 12, 2, 209),
    "LS":   Spiral("ind_ls", 2.5, 14, 2, 111.5),
    "LD":   Spiral("ind_ld", 3.5, 14, 2, 236.5),
    "LT":   Spiral("ind_lt", 2.5, 14, 2, 161),     # VCO tank, one per side
    "LF":   Spiral("ind_lf", 3.5, 12, 2, 184),     # LO harmonic lowpass
    "LW":   Spiral("ind_lw", 3.5, 12, 2, 194),     # Wilkinson arm
}

# Transistors: (w total um, nf, m), L in um. W is total width per instance (BSIM4 convention).
FET = {
    "M1":   dict(w=100, nf=10, m=2, l=0.28),     # LNA input
    "M2":   dict(w=100, nf=10, m=1, l=0.28),     # LNA cascode
    "MRF":  dict(w=80, nf=8, m=1, l=0.28),       # mixer RF pair, each
    "MLO":  dict(w=20, nf=4, m=1, l=0.28),       # mixer LO quad, each
    "MTM":  dict(w=80, nf=8, m=1, l=1.0),        # mixer tail, 20 x MR2 (v1.1; ch5 uses MTMH)
    "MTMH": dict(w=40, nf=4, m=1, l=1.0),        # ch5: half tail, one per RF transistor
    "MX":   dict(w=60, nf=6, m=1, l=0.28),       # VCO cross-coupled, each
    "MTV":  dict(w=60, nf=6, m=3, l=1.0),        # VCO tail, 45 x MR2
    "MV":   dict(w=40, nf=8, m=6, l=0.5),        # MOS varactor, each
    "MB":   dict(w=60, nf=6, m=1, l=0.28),       # LO buffer pair, each side
    "MTB":  dict(w=80, nf=8, m=2, l=1.0),        # LO buffer tail, 40 x MR2
    "MR1":  dict(w=5, nf=1, m=1, l=0.28),        # RF reference diode
    "MC":   dict(w=5, nf=1, m=1, l=0.28),        # copy to PMOS mirror
    "MP1":  dict(w=10, nf=1, m=1, l=1.0),        # PMOS mirror diode
    "MP2":  dict(w=10, nf=1, m=1, l=1.0),        # PMOS mirror out
    "MR2":  dict(w=4, nf=1, m=1, l=1.0),         # tail reference diode
    # ch8 (v4): quadrature LO chain  tank -> isolation buffer -> RC-CR -> I and Q buffers -> two mixers
    "MBI":  dict(w=80, nf=8, m=1, l=0.28),       # isolation buffer pair, each side (iter 2: was 40/4)
    "MTBI": dict(w=80, nf=8, m=6, l=0.5),        # isolation buffer tail, 60 x MQR1 (6 mA)
    "MQ":   dict(w=40, nf=4, m=1, l=0.28),       # I / Q buffer pair, each side (VDD33)
    "MTQ":  dict(w=80, nf=8, m=6, l=0.5),        # I / Q buffer output tail, 60 x MQR1 (6 mA)
    "MQP":  dict(w=24, nf=4, m=1, l=0.28),       # I / Q buffer preamp pair, each side (iter 2: was 32)
    "MTQP": dict(w=60, nf=6, m=4, l=0.5),        # I / Q buffer preamp tail, 30 x MQR1 (3 mA; iter 2: was 1.5 mA)
    # ch8 iteration 2: dedicated bias branch (vbq) and re-sized buffer tails (L = 0.5 um, lower overdrive)
    "MQR1": dict(w=8, nf=2, m=1, l=0.5),         # vbq diode, W/L = 16 (4 x MR2); the iso / I / Q tails mirror it
    "MPQ":  dict(w=10, nf=1, m=1, l=1.0),        # PMOS mirror out of the vbq branch (= MP2)
}

# Capacitors (F) are realised as MIM 2 fF/um^2 squares; resistors in ohm.
C = {
    "CIN": 3.0e-12,      # LNA input DC block
    "CEX": 0.27e-12,     # extra gate-source capacitance (ch5: 0.13 -> 0.21 ff band, -> 0.27 with ESD)
    "CD": 0.065e-12,     # LNA drain tank trim (ch8 comp: 0.10 -> 0.065, retunes the drain tank against the v4 route C)
    "CC": 1.40e-12,      # LNA to mixer RF gate
    "CRFN": 4.0e-12,     # mixer RF- AC ground
    "CL": 0.5e-12,       # mixer IF load, each side (pole ~ 265 MHz with RL)
    "CLO": 1.0e-12,      # VCO to mixer LO gate, each
    "CT": 0.362e-12,      # VCO fixed tank cap (differential; ch5: -11 fF for the new LT)
    "CBI": 0.5e-12,      # VCO to buffer gate
    "CBO": 2.0e-12,      # buffer output DC block
    "CF1": 0.70e-12,     # pi lowpass shunt caps
    "CF2": 0.70e-12,
    "CW": 0.64e-12,      # Wilkinson shunt caps
    "CDEC": 20e-12,      # supply / bias decoupling, each
    "CDL": 7e-12,        # local decoupling of the LNA cascode gate
    "CBI2": 0.5e-12,     # ch8: tank to isolation buffer gate
    "CPHI": 0.10e-12,    # ch8: RC-CR, I path (low pass) shunt C, each leg
    "CPHQ": 0.10e-12,    # ch8: RC-CR, Q path (high pass) series C, each leg
    "CDC": 1.0e-12,      # ch8: RC-CR node to I/Q buffer gate DC block
}
R = {
    "RBG": 10e3,         # LNA gate bias
    "RBM": 10e3,         # mixer RF gate bias
    "RDEG": 80.0,        # ch8 comp: 100 -> 80 (post-route CG, v4 I/Q routes)
    "RBL": 10e3,         # mixer LO gate bias
    "RBB": 10e3,         # buffer gate bias
    "RL": 1000.0,        # mixer IF load, each side
    "RDIV1": 28.0e3,     # VDD33 -> VCM_LO
    "RDIV2": 19.6e3,     # VCM_LO -> VCM_RF
    "RDIV3": 44.8e3,     # VCM_RF -> GND
    "RD": 50.0,          # LO buffer back-termination
    "RISO": 100.0,       # Wilkinson isolation
    "RDUM": 50.0,        # dummy buffer load
    "RDI": 500.0,        # ch8: isolation buffer load, each side
    "RPHI": 426.0,       # ch8: RC-CR I path series R, each leg
    "RPHQ": 413.0,       # ch8: RC-CR Q path shunt R, each leg
    "RDQP": 1000.0,       # ch8: I / Q buffer preamp load, each side
    "RDQ": 750.0,        # ch8: I / Q buffer load, each side
    "RDQPQ": 1000.0,     # ch8 iter 2: Q buffer preamp load (trim: I and Q swing equal at typical)
    "RVQ1": 27e3,        # ch8: vcmiq divider, VDD33 -> vcmiq
    "RVQ2": 25.4e3,      # ch8: vcmiq divider, vcmiq -> GND
}
V = {
    "VCM_RF": 1.6,       # mixer RF common mode
    "VCM_LO": 2.3,       # mixer LO common mode
    "BQ": 1.0,           # ch8 iter 2: 1 = iso / I / Q tails on the dedicated bias branch vbq, 0 = shared vbt (then tail L must be 1.0 um)
    "VOS_I": 0.0,        # ch8 sensitivity only: Vth offset injected in the I buffer
    "VOS_Q": 0.0,        # ch8 sensitivity only: Vth offset injected in the Q buffer
    "VTUNE": 0.68,       # 3.600 GHz from the tuning curve (PLL-locked value)
}

MIM_DENSITY = 2.0e-15    # F/um^2, cap_mim_2f0_m2m3
MIM_BP = 0.017e-15       # F/um^2, Metal2 bottom plate to substrate (2 um oxide)


def mim_side(c: float) -> float:
    """Square side in um for capacitance c (F)."""
    return (c / MIM_DENSITY) ** 0.5
