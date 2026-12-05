#!/usr/bin/env python
"""openEMS (FDTD) model of the on-chip square spiral inductor "LG" (projects/rx5g/spiral.py).

Sub-commands
  run      one FDTD run (one excited port) -> <work>/<name>_e<k>.npz + .json
  combine  merge the two excitations -> Touchstone .s2p, Y/L/Q/SRF metrics, per-run summary json
  count    mesh statistics only (cells, estimated timesteps), no simulation

Units: all geometry in um (CSX delta unit 1e-6).  Constants are taken from projects/rx5g/spiral.py.

Layer stack (z, um, silicon top = 0):
  silicon  z < 0            er 11.9, kappa 10 S/m (about 10 ohm*cm)
  ground ring (PEC)         z 0..1.0   (Metal1 + contacts, ohmic contact to the silicon)
  oxide    0 .. 10          er 4.0 (air above 10)
  Metal3 underpass          z 3.05..3.60  (0.55 um; 1.6 um oxide below the Metal4 bottom)
  strap (Metal4 + Via4 + MetalTop modelled as ONE conductor)  z 5.2..6.85 (1.65 um)
        sheet resistance = 0.040 || 0.090 ohm/sq = 0.02769 ohm/sq  -> sigma = 1/(Rsh*t)
Ports: two lumped 50 ohm z-directed ports from the ground ring top (z=1.0) to the stub
(port 1: strap bottom z=5.2 of the outer-end stub; port 2: Metal3 bottom z=3.05 of the underpass stub).
"""
import argparse, json, os, re, sys, time
import numpy as np

SP_DIR = os.environ.get("SPIRAL_PY_DIR", "/mnt/d/cursor/openPDK/projects/rx5g")

# ---------------------------------------------------------------- geometry / constants (um)
N_TURNS, W, S, DOUT = 3.5, 10.0, 2.0, 223.5
PITCH = W + S
H0 = (DOUT - W) / 2                      # outer centre-line half size
RSH_MT, RSH_M4, RSH_M3 = 0.040, 0.090, 0.090
T_M3 = 0.55
ER_OX, ER_SI, SIG_SI = 4.0, 11.9, 10.0
Z_RING_TOP = 1.0
Z_OX_TOP = 10.0
NITRIDE = False                          # sensitivity run only: ASSUMED nitride cover, er 7.0, 1.0 um on the oxide
ER_NIT, T_NIT = 7.0, 1.0
SIG_M3 = 1.0 / (RSH_M3 * T_M3 * 1e-6)


def set_stack(name, nitride=False):
    """'pdk': gf180mcuD.tech extract heights (M3 3.53-4.08, Via3 4.08-4.68, M4 4.68-5.23, Via4 5.23-5.83,
    MetalTop 5.83-6.8325).  'old': the earlier estimate (M4 bottom 5.2, 1.6 um to M3, MetalTop 1.1 um).
    The strap (Metal4 + Via4 + MetalTop) is ONE solid block from the Metal4 bottom to the MetalTop top, with
    sigma chosen so its sheet conductance equals 1/0.040 + 1/0.090 S/sq (the two layers in parallel)."""
    global Z_M3_BOT, Z_M3_TOP, Z_ST_BOT, Z_ST_TOP, T_STRAP, SIG_STRAP, ZN, STACK, NITRIDE, Z_TOP
    STACK, NITRIDE = name, nitride
    if name == "pdk":
        Z_M3_BOT, Z_M3_TOP, Z_ST_BOT, Z_ST_TOP = 3.53, 4.08, 4.68, 6.8325
        ZN = (2, 3, 4)       # z cells: M3top->strap bottom, strap, strap top->oxide top
    else:
        Z_M3_BOT, Z_M3_TOP, Z_ST_BOT, Z_ST_TOP = 3.05, 3.60, 5.2, 6.85
        ZN = (2, 2, 3)
    T_STRAP = Z_ST_TOP - Z_ST_BOT
    SIG_STRAP = (1.0 / RSH_MT + 1.0 / RSH_M4) / (T_STRAP * 1e-6)
    Z_TOP = Z_OX_TOP + (T_NIT if nitride else 0.0)


set_stack("pdk")
RING_GAP, RING_W = 15.0, 15.0            # outer spiral edge -> ring inner edge; ring width
PORT_LEN = 5.0                           # port footprint length along the stub
STUB_OVER = 2.5                          # stub end beyond port footprint
SHIFT = 0.25                             # global x/y shift so every edge lies on a 0.5 um grid
Z0 = 50.0

MESH = {  # edge cell (gap/edge), interior max cell, z cells per interval (xy ratio shared)
    "xc":     dict(h_edge=1.0,  h_in=3.0, zdiv=1),   # runtime test only (gap = 2 cells)
    "coarse": dict(h_edge=0.5,  h_in=2.0, zdiv=1),
    "fine":   dict(h_edge=0.25, h_in=1.0, zdiv=2),
}


def spiral_segments():
    """Centre-line vertices of the 14 segments (3.5 turns), E,N,W,S sequence."""
    p, h = PITCH, H0
    pts = [(-h, -h)]
    d = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    xs = [(h, -h), (h, h), (-h + p, h), (-h + p, -h + p)]  # placeholder, replaced below
    # explicit construction
    pts = [(-h, -h), (h, -h), (h, h), (-h, h), (-h, -h + p),
           (h - p, -h + p), (h - p, h - p), (-h + p, h - p), (-h + p, -h + 2 * p),
           (h - 2 * p, -h + 2 * p), (h - 2 * p, h - 2 * p), (-h + 2 * p, h - 2 * p),
           (-h + 2 * p, -h + 3 * p), (h - 3 * p, -h + 3 * p), (h - 3 * p, h - 3 * p)]
    return pts


def geometry():
    """All conductor boxes as (name, x0,x1,y0,y1,z0,z1)."""
    sh = SHIFT
    pts = [(x + sh, y + sh) for x, y in spiral_segments()]
    boxes = []
    hw = W / 2
    for i in range(len(pts) - 1):
        (xa, ya), (xb, yb) = pts[i], pts[i + 1]
        x0, x1 = min(xa, xb) - hw, max(xa, xb) + hw
        y0, y1 = min(ya, yb) - hw, max(ya, yb) + hw
        boxes.append(("strap", x0, x1, y0, y1, Z_ST_BOT, Z_ST_TOP))
    xo, yo = pts[0]                      # outer terminal (port 1), stub towards -y
    ring_in = DOUT / 2 + RING_GAP
    y_stub_end = -(ring_in + PORT_LEN + STUB_OVER) + sh
    boxes.append(("strap", xo - hw, xo + hw, y_stub_end, yo, Z_ST_BOT, Z_ST_TOP))
    xi, yi = pts[-1]                     # inner terminal -> Via3/Via4 -> Metal3 underpass towards +y
    y_m3_end = (ring_in + PORT_LEN + STUB_OVER) + sh
    boxes.append(("m3", xi - hw, xi + hw, yi - hw, y_m3_end, Z_M3_BOT, Z_M3_TOP))
    boxes.append(("m3", xi - hw + 1, xi + hw - 1, yi - hw + 1, yi + hw - 1, Z_M3_TOP, Z_ST_BOT))  # via stack
    r_in, r_out = ring_in, ring_in + RING_W
    for (a, b, c, d) in [(-r_out, r_out, -r_out, -r_in), (-r_out, r_out, r_in, r_out),
                         (-r_out, -r_in, -r_in, r_in), (r_in, r_out, -r_in, r_in)]:
        boxes.append(("ring", a + sh, b + sh, c + sh, d + sh, 0.0, Z_RING_TOP))
    ports = dict(
        p1=dict(x=(xo - hw, xo + hw), y=(y_stub_end + STUB_OVER, y_stub_end + STUB_OVER + PORT_LEN),
                z=(Z_RING_TOP, Z_ST_BOT)),
        p2=dict(x=(xi - hw, xi + hw), y=(y_m3_end - STUB_OVER - PORT_LEN, y_m3_end - STUB_OVER),
                z=(Z_RING_TOP, Z_M3_BOT)),
    )
    return boxes, ports, dict(ring_in=r_in + sh, ring_out=r_out + sh, ring_inn=-r_in + sh, ring_outn=-r_out + sh,
                              y_stub_end=y_stub_end, y_m3_end=y_m3_end, pts=pts)


# ---------------------------------------------------------------- mesh
def fill(a, b, h0, hmax, r=1.4):
    """Interior points between a and b: cells start at h0 at both ends, grow by r to hmax."""
    L = b - a
    if L <= 1.5 * h0:
        return []
    half, acc, s = [], 0.0, h0
    while acc + s < L / 2 - 1e-9:
        half.append(s)
        acc += s
        s = min(s * r, hmax)
    mid = L - 2 * acc
    if mid < 0.5 * (half[-1] if half else h0) and half:      # absorb a tiny middle cell
        half[-1] += mid / 2
        mid = 0.0
    sizes = list(half)
    if mid > 1e-9:
        n = int(np.ceil(mid / hmax - 1e-9))
        sizes += [mid / n] * n
    sizes += list(reversed(half))
    sizes = np.array(sizes) * (L / sum(sizes))
    return list(a + np.cumsum(sizes)[:-1])


def grade(start, end, h0, hmax, r):
    """Points from start to end (either direction), first cell ~h0, growth r, cap hmax; exact fit."""
    L = abs(end - start)
    sizes, acc, s = [], 0.0, h0
    while acc < L - 1e-9:
        sizes.append(s)
        acc += s
        s = min(s * r, hmax)
    sizes = np.array(sizes)
    sizes *= L / sizes.sum()
    sgn = 1 if end > start else -1
    return list(start + sgn * np.cumsum(sizes))


def build_mesh(level, si_thick, bottom, margin, air, pml_cells=8, h_out=20.0, r_out=1.3):
    m = MESH[level]
    boxes, ports, g = geometry()
    xs, ys = set(), set()
    for _, x0, x1, y0, y1, _, _ in boxes:
        xs |= {x0, x1}
        ys |= {y0, y1}
    for p in ports.values():
        xs |= set(p["x"])
        ys |= set(p["y"])
    xs, ys = sorted(round(v, 4) for v in xs), sorted(round(v, 4) for v in ys)

    def axis_xy(req):
        lines = list(req)
        for a, b in zip(req[:-1], req[1:]):
            lines += fill(a, b, m["h_edge"], m["h_in"])
        lines = sorted(lines)
        lo, hi = lines[0], lines[-1]
        first = lines[1] - lines[0]
        last = lines[-1] - lines[-2]
        out_hi = grade(hi, hi + margin, max(last, m["h_edge"]), h_out, r_out)
        out_lo = grade(lo, lo - margin, max(first, m["h_edge"]), h_out, r_out)
        pml_hi = [out_hi[-1] + h_out * (k + 1) for k in range(pml_cells)]
        pml_lo = [out_lo[-1] - h_out * (k + 1) for k in range(pml_cells)]
        return sorted(set(np.round(lines + out_hi + out_lo + pml_hi + pml_lo, 5)))

    x = axis_xy(xs)
    y = axis_xy(ys)
    # z: required intervals with fixed cell counts
    zi = [(0.0, Z_RING_TOP, 2), (Z_RING_TOP, Z_M3_BOT, 3), (Z_M3_BOT, Z_M3_TOP, 1), (Z_M3_TOP, Z_ST_BOT, ZN[0]),
          (Z_ST_BOT, Z_ST_TOP, ZN[1]), (Z_ST_TOP, Z_OX_TOP, ZN[2])]
    if NITRIDE:
        zi.append((Z_OX_TOP, Z_TOP, 1))
    z = [0.0]
    for a, b, n in zi:
        n = n * m["zdiv"]
        z += list(np.linspace(a, b, n + 1)[1:])
    h_top = (Z_OX_TOP - Z_ST_TOP) / (ZN[2] * m["zdiv"])
    up = grade(Z_TOP, Z_TOP + air, h_top, h_out, r_out)
    z += up
    z += [up[-1] + h_out * (k + 1) for k in range(pml_cells)]
    h_si = (Z_RING_TOP - 0.0) / (2 * m["zdiv"])
    dn = grade(0.0, -si_thick, h_si, h_out, r_out)
    z = dn + z
    if bottom == "pml":
        z = [dn[-1] - h_out * (k + 1) for k in range(pml_cells)] + z
    z = sorted(set(np.round(z, 5)))
    return np.array(x), np.array(y), np.array(z), boxes, ports, g


def mesh_stats(x, y, z):
    dx, dy, dz = np.diff(x), np.diff(y), np.diff(z)
    cells = len(dx) * len(dy) * len(dz)
    return dict(nx=len(dx), ny=len(dy), nz=len(dz), cells=int(cells),
                dmin_xy=float(min(dx.min(), dy.min())), dmin_z=float(dz.min()),
                dx_in_max=float(dx.max()))


def est_timestep_fs(x, y, z):
    """CFL estimate with the smallest cell of each axis (conservative)."""
    c = 299792458.0
    inv = sum(1.0 / (d.min() * 1e-6) ** 2 for d in (np.diff(x), np.diff(y), np.diff(z)))
    return 1.0 / (c * np.sqrt(inv)) * 1e15


# ---------------------------------------------------------------- run
def cmd_run(a):
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    x, y, z, boxes, ports, g = build_mesh(a.mesh, a.si_thick, a.bottom, a.margin, a.air, a.pml, a.hout)
    st = mesh_stats(x, y, z)
    dt_fs = est_timestep_fs(x, y, z)
    print("mesh", st, "est dt %.3f fs" % dt_fs, flush=True)
    if a.count:
        return
    fc, fmax = a.fc, 15e9
    FDTD = openEMS(NrTS=int(a.nrts), EndCriteria=10 ** (a.end_db / 10.0))
    FDTD.SetGaussExcite(0, fc)
    pm = "PML_%d" % a.pml
    bc = [pm] * 4 + [("PEC" if a.bottom == "pec" else pm), pm]
    FDTD.SetBoundaryCond(bc)
    CSX = ContinuousStructure()
    FDTD.SetCSX(CSX)
    mesh = CSX.GetGrid()
    mesh.SetDeltaUnit(1e-6)
    mesh.AddLine("x", list(x)); mesh.AddLine("y", list(y)); mesh.AddLine("z", list(z))
    xa, xb, ya, yb, za, zb = x[0], x[-1], y[0], y[-1], z[0], z[-1]
    ox = CSX.AddMaterial("oxide", epsilon=ER_OX)
    ox.AddBox([xa, ya, 0], [xb, yb, Z_OX_TOP], priority=1)
    if NITRIDE:
        nit = CSX.AddMaterial("nitride", epsilon=ER_NIT)
        nit.AddBox([xa, ya, Z_OX_TOP], [xb, yb, Z_TOP], priority=1)
    si = CSX.AddMaterial("silicon", epsilon=ER_SI, kappa=SIG_SI)
    si.AddBox([xa, ya, za], [xb, yb, 0], priority=1)
    strap = CSX.AddMaterial("strap", epsilon=ER_OX, kappa=SIG_STRAP)
    m3 = CSX.AddMaterial("m3", epsilon=ER_OX, kappa=SIG_M3)
    ring = CSX.AddMetal("ring")
    for nm, x0, x1, y0, y1, z0, z1 in boxes:
        {"strap": strap, "m3": m3, "ring": ring}[nm].AddBox([x0, y0, z0], [x1, y1, z1], priority=10)
    prt = []
    for k, key in enumerate(("p1", "p2")):
        p = ports[key]
        prt.append(FDTD.AddLumpedPort(k + 1, Z0, [p["x"][0], p["y"][0], p["z"][0]],
                                      [p["x"][1], p["y"][1], p["z"][1]], "z",
                                      1.0 if (k + 1) == a.exc else 0.0, priority=5))
    sim = os.path.join(a.work, "%s_e%d" % (a.name, a.exc))
    t0 = time.time()
    kw = dict(engine="gpu") if a.engine == "gpu" else {}
    FDTD.Run(sim, cleanup=True, numThreads=a.threads, verbose=1, **kw)
    wall = time.time() - t0
    f = np.arange(a.fstart, fmax + 1, a.fstep)
    cols = []
    for p in prt:
        p.CalcPort(sim, f, ref_impedance=Z0)
    inc = prt[a.exc - 1].uf_inc
    Scol = np.array([prt[j].uf_ref / inc for j in range(2)])   # S[j, exc]
    np.savez(os.path.join(a.work, "%s_e%d.npz" % (a.name, a.exc)), f=f, S=Scol, exc=a.exc)
    log = ""
    lp = sim + ".log"
    info = dict(name=a.name, exc=a.exc, mesh=a.mesh, si_thick=a.si_thick, bottom=a.bottom, threads=a.threads,
                wall_s=wall, dt_est_fs=dt_fs, engine=a.engine, stack=a.stack, nitride=a.nitride, **st)
    json.dump(info, open(os.path.join(a.work, "%s_e%d.json" % (a.name, a.exc)), "w"), indent=1)
    print("done wall %.1f s" % wall)


# ---------------------------------------------------------------- post-processing
def s2y(S):
    I = np.eye(2)
    Y = np.empty_like(S)
    for i in range(S.shape[0]):
        Y[i] = (I - S[i]) @ np.linalg.inv(I + S[i]) / Z0
    return Y


def metrics(f, Y):
    w = 2 * np.pi * f
    y11, y12 = Y[:, 0, 0], Y[:, 0, 1]
    L = -1.0 / (w * y11.imag)
    Q = -y11.imag / y11.real
    zs = -1.0 / y12
    return dict(L=L, Q=Q, Ls=zs.imag / w, Rs=zs.real)


def srf(f, Y):
    im = Y[:, 0, 0].imag
    idx = np.where((im[:-1] < 0) & (im[1:] >= 0))[0]
    if len(idx) == 0:
        return float("nan")
    i = idx[0]
    return float(f[i] - im[i] * (f[i + 1] - f[i]) / (im[i + 1] - im[i]))


def analytic(stack="old"):
    """spiral.py's Spiral object. stack='pdk': module constants H_OX, T_UNDER, T_MT (and RHO_AL, which spiral.py
    back-computes from RSH_MT*T_MT) are overridden while the object is built, then restored; spiral.py is not edited."""
    sys.path.insert(0, SP_DIR)
    import spiral
    keep = {k: getattr(spiral, k) for k in ("H_OX", "T_UNDER", "T_MT", "RHO_AL")}
    try:
        if stack == "pdk":
            spiral.H_OX, spiral.T_UNDER, spiral.T_MT = 4.68e-6, 0.60e-6, 1.0025e-6
            spiral.RHO_AL = spiral.RSH_MT * spiral.T_MT
        return spiral.Spiral("ind_lg", N_TURNS, W, S, DOUT)
    finally:
        for k, v in keep.items():
            setattr(spiral, k, v)


def at(f, v, f0):
    return float(np.interp(f0, f, v))


def write_s2p(path, f, S):
    with open(path, "w") as fh:
        fh.write("! openEMS FDTD, LG spiral (spiral_openems.py); ports 1=outer end, 2=inner end (underpass); ground ring\n")
        fh.write("# GHz S RI R 50\n")
        for i, fr in enumerate(f):
            s = S[i]
            fh.write("%.6f %.8e %.8e %.8e %.8e %.8e %.8e %.8e %.8e\n" % (
                fr / 1e9, s[0, 0].real, s[0, 0].imag, s[1, 0].real, s[1, 0].imag,
                s[0, 1].real, s[0, 1].imag, s[1, 1].real, s[1, 1].imag))


def parse_log(path):
    d = {}
    if not os.path.exists(path):
        return d
    t = open(path, errors="ignore").read()
    m = re.findall(r"Speed:\s*([\d.]+)\s*MCells/s", t)
    if m:
        d["MCells_per_s_last"] = float(m[-1])
    m = re.findall(r"Timestep:\s*(\d+)", t)
    if m:
        d["timesteps"] = int(m[-1])
    m = re.findall(r"Timestep\s+is:\s*([\d.eE+-]+)", t) or re.findall(r"Timestep.*?:\s*([\d.]+e-?\d+)\s*s", t)
    if m:
        d["dt_s"] = float(m[0])
    m = re.findall(r"Number of cells\s*:?\s*(\d+)", t)
    return d


def cmd_combine(a):
    cols, infos = {}, {}
    for k in (1, 2):
        z = np.load(os.path.join(a.work, "%s_e%d.npz" % (a.name, k)))
        cols[k] = z
        infos[k] = json.load(open(os.path.join(a.work, "%s_e%d.json" % (a.name, k))))
    f = cols[1]["f"]
    S = np.zeros((len(f), 2, 2), complex)
    S[:, :, 0] = cols[1]["S"].T
    S[:, :, 1] = cols[2]["S"].T
    os.makedirs(a.data, exist_ok=True)
    write_s2p(os.path.join(a.data, "lg_%s.s2p" % a.name), f, S)
    Y = s2y(S)
    M = metrics(f, Y)
    sp = analytic("old")
    sp2 = analytic("pdk")
    lo = 0
    r = dict(Lrdc=None)
    res = dict(name=a.name, stack=infos[1].get("stack"), nitride=infos[1].get("nitride"), mesh=infos[1]["mesh"], si_thick_um=infos[1]["si_thick"], bottom=infos[1]["bottom"],
               threads=infos[1]["threads"])
    for k in (1, 2):
        i = infos[k]
        lg = parse_log(os.path.join(a.work, "%s_e%d" % (a.name, k), "..", "%s_e%d.log" % (a.name, k)))
        res["exc%d" % k] = dict(wall_s=i["wall_s"], cells=i["cells"], nx=i["nx"], ny=i["ny"], nz=i["nz"],
                                dmin_xy_um=i["dmin_xy"], dmin_z_um=i["dmin_z"], dt_est_fs=i["dt_est_fs"], **lg)
    res["freq_GHz"] = {}
    for f0 in (1e9, 2.5e9, 3.5e9, 4.5e9):
        res["freq_GHz"]["%.1f" % (f0 / 1e9)] = dict(
            L_nH=at(f, M["L"], f0) * 1e9, Q=at(f, M["Q"], f0), Ls_series_nH=at(f, M["Ls"], f0) * 1e9,
            Rs_series_ohm=at(f, M["Rs"], f0),
            L_analytic_nH=sp.leff(f0) * 1e9, Q_analytic=sp.q(f0),
            L_analytic_pdk_nH=sp2.leff(f0) * 1e9, Q_analytic_pdk=sp2.q(f0))
    res["SRF_GHz"] = srf(f, Y) / 1e9
    res["SRF_analytic_GHz"] = sp.srf() / 1e9
    res["SRF_analytic_pdk_GHz"] = sp2.srf() / 1e9
    res["analytic_pdk_data"] = {k: float(v) for k, v in sp2.data.items()}
    res["analytic_old_data"] = {k: float(v) for k, v in sp.data.items()}
    res["Rdc_check"] = dict(f_GHz=f[0] / 1e9, Re_minus_1_over_Y12_ohm=float((-1 / Y[0, 0, 1]).real),
                            Rdc_analytic_ohm=sp.data["Rdc"], L_series_lowf_nH=float(M["Ls"][0] * 1e9),
                            L_mohan_nH=sp.data["L"] * 1e9)
    res["lowf_L_nH"] = {("%.1f" % (ff / 1e9)): at(f, M["L"], ff) * 1e9 for ff in (0.1e9, 0.2e9, 0.3e9, 0.5e9, 1e9)}
    jp = os.path.join(a.data, "lg_summary.json")
    allr = json.load(open(jp)) if os.path.exists(jp) else {}
    allr[a.name] = res
    json.dump(allr, open(jp, "w"), indent=1)
    np.savez(os.path.join(a.data, "lg_%s_yL.npz" % a.name), f=f, Y=Y, L=M["L"], Q=M["Q"])
    print(json.dumps(res, indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "combine", "count"])
    ap.add_argument("--name", default="coarse")
    ap.add_argument("--mesh", default="coarse", choices=list(MESH))
    ap.add_argument("--si-thick", type=float, default=200.0)
    ap.add_argument("--bottom", default="pec", choices=["pec", "pml"])
    ap.add_argument("--margin", type=float, default=100.0, help="um of graded mesh beyond the ring before the PML")
    ap.add_argument("--air", type=float, default=100.0)
    ap.add_argument("--pml", type=int, default=8)
    ap.add_argument("--hout", type=float, default=20.0)
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--exc", type=int, default=1)
    ap.add_argument("--engine", default="gpu", choices=["gpu", "cpu"], help="FDTD engine (gpu = CUDA via the HIP backend)")
    ap.add_argument("--fc", type=float, default=18e9)
    ap.add_argument("--fstart", type=float, default=0.1e9)
    ap.add_argument("--fstep", type=float, default=0.1e9)
    ap.add_argument("--nrts", type=float, default=4e6)
    ap.add_argument("--end-db", type=float, default=-50.0)
    ap.add_argument("--work", default="/root/em_work")
    ap.add_argument("--data", default="/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial/data/em")
    ap.add_argument("--stack", default="pdk", choices=["pdk", "old"])
    ap.add_argument("--nitride", action="store_true")
    ap.add_argument("--ring-gap", type=float, default=None, help="outer spiral edge -> ground ring inner edge (um)")
    a = ap.parse_args()
    if a.ring_gap is not None:
        global RING_GAP
        RING_GAP = a.ring_gap
    set_stack(a.stack, a.nitride)
    a.count = a.cmd == "count"
    os.makedirs(a.work, exist_ok=True)
    if a.cmd in ("run", "count"):
        cmd_run(a)
    else:
        cmd_combine(a)


if __name__ == "__main__":
    main()
