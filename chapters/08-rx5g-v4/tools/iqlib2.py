import numpy as np
def win(n, kind="bh"):
    k = np.arange(n) / (n - 1)
    if kind == "bh":
        return 0.35875 - 0.48829 * np.cos(2*np.pi*k) + 0.14128 * np.cos(4*np.pi*k) - 0.01168 * np.cos(6*np.pi*k)
    return np.hanning(n)
def li(t, v, t0, t1, f, dt=2e-12, kind="bh"):
    """lock-in complex amplitude of real or complex v at signed frequency f (peak amplitude for real v at +f)."""
    tu = np.arange(t0, t1, dt)
    vu = np.interp(tu, t, v.real) + (1j * np.interp(tu, t, v.imag) if np.iscomplexobj(v) else 0)
    w = win(len(tu), kind)
    vu = vu - (vu * w).sum() / w.sum()
    c = (vu * w * np.exp(-2j * np.pi * f * tu)).sum() / w.sum()
    return c * (2 if not np.iscomplexobj(v) else 1)
