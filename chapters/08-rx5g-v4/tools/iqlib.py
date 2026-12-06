"""Small helpers shared by the chapter-8 I/Q scripts (lock-in amplitude/phase, corner patching)."""
import numpy as np


def lockin(t, v, t0, t1, f, dt=1e-12):
    """Complex amplitude (peak volts, phase rad, cos reference) of v at frequency f over [t0, t1), Hann window."""
    tu = np.arange(t0, t1, dt)
    vu = np.interp(tu, t, v)
    w = np.hanning(len(tu))
    vu = vu - (vu * w).sum() / w.sum()
    return 2 * (vu * w * np.exp(-2j * np.pi * f * tu)).sum() / w.sum()


def lockin_c(t, z, t0, t1, f, dt=2e-12):
    """Complex-signal version: z(t) complex, returns the coefficient at (signed) frequency f."""
    tu = np.arange(t0, t1, dt)
    zu = np.interp(tu, t, z.real) + 1j * np.interp(tu, t, z.imag)
    w = np.hanning(len(tu))
    zu = zu - (zu * w).sum() / w.sum()
    return (zu * w * np.exp(-2j * np.pi * f * tu)).sum() / w.sum()


def zero_cross_freq(t, v, t0):
    sel = t >= t0
    tt, vv = t[sel], v[sel]
    i = np.where((vv[:-1] < 0) & (vv[1:] >= 0))[0]
    z = tt[i] - vv[i] * (tt[i + 1] - tt[i]) / (vv[i + 1] - vv[i])
    return (len(z) - 1) / (z[-1] - z[0])


def quad(t, vi, vq, t0, t1, f):
    """(phase of Q minus phase of I in degrees, amplitude ratio Q/I in dB, I peak, Q peak)."""
    ci, cq = lockin(t, vi, t0, t1, f), lockin(t, vq, t0, t1, f)
    dphi = np.degrees(np.angle(cq / ci))
    return float(dphi), float(20 * np.log10(abs(cq) / abs(ci))), float(abs(ci)), float(abs(cq))
