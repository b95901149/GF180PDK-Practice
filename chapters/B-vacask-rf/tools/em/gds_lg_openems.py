#!/usr/bin/env python
"""openEMS model of inductor LG *as drawn* in the v3.1 chip GDS (docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds).

  python gds_lg_openems.py count|run|combine|figure --name gds ...

What is imported (GF180 layer numbers from gf180mcu.map: Metal1 34/0, Via1 35/0, Metal2 36/0, Via2 38/0,
Metal3 42/0, Via3 40/0, Metal4 46/0, Via4 41/0, Metal5=MetalTop 81/0), window = LG's IND_MK box + --window um:
  * every metal and via polygon in the window, extruded to the Magic heights (gf180mcuD.tech):
    M1 1.23-1.78, V1 -2.38, M2 -2.93, V2 -3.53, M3 -4.08, V3 -4.68, M4 -5.23, V4 -5.83, MT -6.8325 um
  * the polygons that touch LG (spiral, outer lead, inner exit and their routes) are cut at the LG box
    enlarged by 14 um: LG keeps its own leads (about 14 um beyond the IND_MK box), the rest of the routes
    (cap, FET, pads) is dropped. All other metal in the window stays, as floating metal.
  * the Metal1 ground plane (ground_fill of lay_lib.py, with its 8 um keep-out around the inductor) is the
    reference: modelled as PEC from the silicon surface up to its top (an ASSUMED ohmic substrate tie), like
    the synthetic model's ring.
  * lumped 50 ohm z-ports from the plane top to the bottom of the lowest lead metal at each cut tip (same
    convention as the synthetic model's stubs over the ring).
  * via layers: vias dilated by 0.2 um and merged (arrays become blocks), clipped to the metals above and
    below, conductivity 9e6 S/m (W, ~52 % filled).  Poly/diffusion/wells are NOT imported.
  * all coordinates snapped to --grid um (default 0.5), displacement reported.
"""
import argparse, json, os, sys, time
import numpy as np
import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spiral_openems as S  # noqa: E402

GDS = os.environ.get("LG_GDS", "/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds")
CENTER = (340.0, 740.0)                      # layout_top.py: C.spiral(SP["LG"], 340, 740, "LG")
LAYERS = dict(M1=(34, 0), V1=(35, 0), M2=(36, 0), V2=(38, 0), M3=(42, 0), V3=(40, 0), M4=(46, 0), V4=(41, 0),
              MT=(81, 0))
ZS = dict(M1=(1.23, 1.78), V1=(1.78, 2.38), M2=(2.38, 2.93), V2=(2.93, 3.53), M3=(3.53, 4.08), V3=(4.08, 4.68),
          M4=(4.68, 5.23), V4=(5.23, 5.83), MT=(5.83, 6.8325))
RSH = dict(M1=0.090, M2=0.090, M3=0.090, M4=0.090, MT=0.040)
SIG = {k: 1.0 / (RSH[k] * (ZS[k][1] - ZS[k][0]) * 1e-6) for k in RSH}
SIG_VIA = 9.0e6
VIA_BETWEEN = dict(V1=("M1", "M2"), V2=("M2", "M3"), V3=("M3", "M4"), V4=("M4", "MT"))
ENLARGE = 14.0                                # cut box = IND_MK box + 14 um (6 um beyond the 8 um keep-out)
Z_OX_TOP = 10.0


def load(a):
    """Returns dict(rects=[(layer,x0,x1,y0,y1,z0,z1)], ports=[...], info) from the GDS."""
    ly = kdb.Layout()
    ly.read(GDS)
    top = ly.top_cell()
    dbu = ly.dbu
    I = lambda v: int(round(v / dbu))
    mk = kdb.Region(top.begin_shapes_rec(ly.find_layer(151, 5)))
    lg_box = None
    for p in mk.each():
        b = p.bbox()
        if b.contains(kdb.Point(I(CENTER[0]), I(CENTER[1]))):
            lg_box = b
    assert lg_box is not None, "no IND_MK at the LG position"
    win = lg_box.enlarged(I(a.window), I(a.window))
    cut = lg_box.enlarged(I(ENLARGE), I(ENLARGE))
    winR, cutR, lgR = kdb.Region(win), kdb.Region(cut), kdb.Region(lg_box)
    reg = {}
    for k, (l, d) in LAYERS.items():
        li = ly.find_layer(l, d)
        r = (kdb.Region(top.begin_shapes_rec(li)) & winR).merged() if li is not None else kdb.Region()
        reg[k] = r
    # LG-connected polygons are cut at the enlarged box, other polygons stay whole
    for k in ("M3", "M4", "MT"):
        r = reg[k]
        mine = r.interacting(lgR)
        reg[k] = (mine & cutR) + r.not_interacting(lgR)
    for k in ("V1", "V2", "V3", "V4"):      # vias in the cut-away routes: drop those interacting with removed metal
        pass
    # vias -> merged blocks inside both neighbouring metals
    for k, (lo, hi) in VIA_BETWEEN.items():
        v = reg[k].sized(I(0.2)).merged() & reg[lo] & reg[hi]
        reg[k] = v
    g = I(a.grid)
    shift = 0.0
    out = {}
    for k, r in reg.items():
        r2 = r.snapped(g, g).merged()
        out[k] = r2
    # snap error of the spiral polygon (MT inside LG box)
    d0 = reg["MT"] & lgR
    d1 = out["MT"] & lgR
    shift = abs(d0.area() - d1.area()) * dbu * dbu / max(d0.area() * dbu * dbu, 1e-9)
    rects = []
    for k, r in out.items():
        for p in r.each():
            for t in p.decompose_trapezoids(kdb.Polygon.TD_simple):
                b = t.bbox()
                if b.width() > 0 and b.height() > 0:
                    z0, z1 = ZS[k]
                    rects.append((k, b.left * dbu, b.right * dbu, b.bottom * dbu, b.top * dbu, z0, z1))
    # drawn spiral parameters: crossings of MT along a vertical line through the centre, inside the LG box
    mt_lg = (reg["MT"] & lgR)
    cl = kdb.Region(kdb.Box(I(CENTER[0]) - 100, lg_box.bottom, I(CENTER[0]) + 100, lg_box.top)) & mt_lg
    widths = sorted([(p.bbox().bottom * dbu, p.bbox().top * dbu) for p in cl.each()])
    # ports at the tips of the cut box
    ports = []
    lead = (out["M3"] + out["M4"] + out["MT"]).merged()
    for name, side in (("p1", "left"), ("p2", "top")):
        if side == "left":
            strip = kdb.Box(cut.left, cut.bottom, cut.left + I(0.6), cut.top)
        else:
            strip = kdb.Box(cut.left, cut.top - I(0.6), cut.right, cut.top)
        sr = lead & kdb.Region(strip)
        sr = sr.interacting(kdb.Region(lg_box.enlarged(I(ENLARGE), I(ENLARGE)))) if False else sr
        bb = [p.bbox() for p in sr.each()]
        assert bb, "no lead at the %s tip" % side
        # the lead of LG: take the polygon whose strip piece is nearest the LG box edge
        b = min(bb, key=lambda q: abs((q.top + q.bottom) / 2 - (lg_box.bottom + lg_box.top) / 2) if side == "left"
                else abs((q.left + q.right) / 2 - (lg_box.left + lg_box.right) / 2) - 0)
        if side == "left":
            x0, x1 = cut.left * dbu, cut.left * dbu + 5.0
            y0, y1 = b.bottom * dbu, b.top * dbu
        else:
            x0, x1 = b.left * dbu, b.right * dbu
            y0, y1 = cut.top * dbu - 5.0, cut.top * dbu
        # lowest lead metal at the footprint
        fp = kdb.Region(kdb.Box(I(x0), I(y0), I(x1), I(y1)))
        fpp = fp & out["M1"]                  # keep the part of the footprint that lies over the ground plane
        if fpp.area() > 0:
            bq = fpp.bbox()
            x0, x1, y0, y1 = bq.left * dbu, bq.right * dbu, bq.bottom * dbu, bq.top * dbu
            fp = kdb.Region(bq)
        zb = None
        for k in ("M3", "M4", "MT"):
            if (out[k] & fp).area() > 0:
                zb = ZS[k][0]
                break
        plane = (out["M1"] & fp).area() / max(fp.area(), 1)
        ports.append(dict(name=name, x=(x0, x1), y=(y0, y1), z=(ZS["M1"][1], zb), plane_cover=plane))
    info = dict(window=[win.left * dbu, win.bottom * dbu, win.right * dbu, win.top * dbu],
                lg_box=[lg_box.left * dbu, lg_box.bottom * dbu, lg_box.right * dbu, lg_box.top * dbu],
                cut=[cut.left * dbu, cut.bottom * dbu, cut.right * dbu, cut.top * dbu],
                snap_area_change_MT_pct=100 * shift, mt_crossings_vertical_line=widths,
                n_rects=len(rects), layer_area_um2={k: out[k].area() * dbu * dbu for k in out})
    return rects, ports, info, out


def build_mesh(rects, ports, a):
    m = S.MESH[a.mesh]
    xs, ys = set(), set()
    for _, x0, x1, y0, y1, _, _ in rects:
        xs |= {x0, x1}; ys |= {y0, y1}
    for p in ports:
        xs |= set(p["x"]); ys |= set(p["y"])
    xs, ys = sorted(round(v, 4) for v in xs), sorted(round(v, 4) for v in ys)

    def axis_xy(req):
        lines = list(req)
        for u, v in zip(req[:-1], req[1:]):
            lines += S.fill(u, v, m["h_edge"], m["h_in"])
        lines = sorted(lines)
        first, last = lines[1] - lines[0], lines[-1] - lines[-2]
        out_hi = S.grade(lines[-1], lines[-1] + a.margin, max(last, m["h_edge"]), a.hout, 1.3)
        out_lo = S.grade(lines[0], lines[0] - a.margin, max(first, m["h_edge"]), a.hout, 1.3)
        pml_hi = [out_hi[-1] + a.hout * (k + 1) for k in range(a.pml)]
        pml_lo = [out_lo[-1] - a.hout * (k + 1) for k in range(a.pml)]
        return np.array(sorted(set(np.round(lines + out_hi + out_lo + pml_hi + pml_lo, 5))))

    x, y = axis_xy(xs), axis_xy(ys)
    zi = [(0.0, 1.23, 3), (1.23, 1.78, 1), (1.78, 2.38, 2), (2.38, 2.93, 1), (2.93, 3.53, 2), (3.53, 4.08, 1),
          (4.08, 4.68, 2), (4.68, 5.23, 1), (5.23, 5.83, 2), (5.83, 6.8325, 2), (6.8325, Z_OX_TOP, 4)]
    z = [0.0]
    for u, v, n in zi:
        z += list(np.linspace(u, v, n * m["zdiv"] + 1)[1:])
    up = S.grade(Z_OX_TOP, Z_OX_TOP + a.air, 0.8, a.hout, 1.3)
    z += up + [up[-1] + a.hout * (k + 1) for k in range(a.pml)]
    dn = S.grade(0.0, -a.si_thick, 0.6, a.hout, 1.3)
    z = sorted(set(np.round(dn + z, 5)))
    return x, y, np.array(z)


def cmd_run(a):
    rects, ports, info, _ = load(a)
    x, y, z = build_mesh(rects, ports, a)
    st = S.mesh_stats(x, y, z)
    dt_fs = S.est_timestep_fs(x, y, z)
    print("import", json.dumps({k: v for k, v in info.items() if k != "layer_area_um2"}), flush=True)
    print("ports", ports, flush=True)
    print("mesh", st, "est dt %.3f fs" % dt_fs, flush=True)
    if a.cmd == "count":
        return
    from CSXCAD import ContinuousStructure
    from openEMS import openEMS
    FDTD = openEMS(NrTS=int(a.nrts), EndCriteria=10 ** (a.end_db / 10.0))
    FDTD.SetGaussExcite(0, a.fc)
    pm = "PML_%d" % a.pml
    FDTD.SetBoundaryCond([pm] * 4 + ["PEC", pm])
    CSX = ContinuousStructure()
    FDTD.SetCSX(CSX)
    mesh = CSX.GetGrid()
    mesh.SetDeltaUnit(1e-6)
    mesh.AddLine("x", list(x)); mesh.AddLine("y", list(y)); mesh.AddLine("z", list(z))
    xa, xb, ya, yb, za = x[0], x[-1], y[0], y[-1], z[0]
    CSX.AddMaterial("oxide", epsilon=S.ER_OX).AddBox([xa, ya, 0], [xb, yb, Z_OX_TOP], priority=1)
    CSX.AddMaterial("silicon", epsilon=S.ER_SI, kappa=S.SIG_SI).AddBox([xa, ya, za], [xb, yb, 0], priority=1)
    mats = {k: CSX.AddMaterial("mat_" + k, epsilon=S.ER_OX, kappa=(SIG[k] if k in SIG else SIG_VIA)) for k in LAYERS}
    gnd = CSX.AddMetal("gnd_plane")
    for k, x0, x1, y0, y1, z0, z1 in rects:
        if k == "M1":
            gnd.AddBox([x0, y0, 0.0], [x1, y1, z1], priority=10)       # plane + substrate ties (assumption)
        else:
            mats[k].AddBox([x0, y0, z0], [x1, y1, z1], priority=10)
    prt = []
    for i, p in enumerate(ports):
        prt.append(FDTD.AddLumpedPort(i + 1, S.Z0, [p["x"][0], p["y"][0], p["z"][0]], [p["x"][1], p["y"][1], p["z"][1]],
                                      "z", 1.0 if (i + 1) == a.exc else 0.0, priority=5))
    sim = os.path.join(a.work, "%s_e%d" % (a.name, a.exc))
    t0 = time.time()
    FDTD.Run(sim, cleanup=True, numThreads=a.threads, verbose=1, engine="gpu")
    wall = time.time() - t0
    f = np.arange(a.fstart, 15e9 + 1, a.fstep)
    for p in prt:
        p.CalcPort(sim, f, ref_impedance=S.Z0)
    inc = prt[a.exc - 1].uf_inc
    np.savez(os.path.join(a.work, "%s_e%d.npz" % (a.name, a.exc)), f=f,
             S=np.array([prt[j].uf_ref / inc for j in range(2)]), exc=a.exc)
    json.dump(dict(name=a.name, exc=a.exc, mesh=a.mesh, si_thick=a.si_thick, bottom="pec", threads=0, wall_s=wall,
                   dt_est_fs=dt_fs, engine="gpu", stack="pdk-gds", nitride=False, **st),
              open(os.path.join(a.work, "%s_e%d.json" % (a.name, a.exc)), "w"), indent=1)
    print("done wall %.1f s" % wall)


def cmd_figure(a):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    rects, ports, info, _ = load(a)
    col = dict(M1="#b2bec3", M2="#fdcb6e", M3="#e17055", M4="#74b9ff", MT="#0984e3")
    fig, axs = plt.subplots(1, 2, figsize=(14, 7))
    for ax, only in ((axs[0], ("M1", "M2", "M3", "M4", "MT")), (axs[1], ("M3", "M4", "MT"))):
        for k in only:
            for kk, x0, x1, y0, y1, z0, z1 in rects:
                if kk == k:
                    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=col[k], ec="none", alpha=0.85 if k != "M1" else 0.5,
                                           zorder={"M1": 1, "M2": 2, "M3": 3, "M4": 4, "MT": 5}[k]))
        for p in ports:
            ax.add_patch(Rectangle((p["x"][0], p["y"][0]), p["x"][1] - p["x"][0], p["y"][1] - p["y"][0], fc="#d63031",
                                   ec="k", zorder=9))
        w = info["window"]
        ax.set_xlim(w[0], w[2]); ax.set_ylim(w[1], w[3]); ax.set_aspect("equal")
        ax.set_xlabel("x (um)"); ax.set_ylabel("y (um)")
        ax.grid(alpha=0.2)
    axs[0].set_title("imported window: M1 (grey plane), M2, M3, M4, MetalTop; red = ports")
    axs[1].set_title("M3 (orange), M4 and MetalTop (blue) only: drawn LG, its leads and nearby metal")
    c = info["cut"]
    for ax in axs:
        ax.add_patch(Rectangle((c[0], c[1]), c[2] - c[0], c[3] - c[1], fill=False, ec="k", ls="--", lw=1, zorder=10))
    fig.suptitle("LG as drawn in rx5g_top_v31.gds (dashed: cut box, LG IND_MK + 14 um)")
    fig.tight_layout()
    fig.savefig(os.path.join(a.img, "em_lg_gds_geometry.png"), dpi=140)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["count", "run", "combine", "figure"])
    ap.add_argument("--name", default="gds")
    ap.add_argument("--mesh", default="coarse", choices=list(S.MESH))
    ap.add_argument("--window", type=float, default=60.0, help="um around the IND_MK box")
    ap.add_argument("--grid", type=float, default=0.5)
    ap.add_argument("--si-thick", type=float, default=200.0)
    ap.add_argument("--margin", type=float, default=40.0)
    ap.add_argument("--air", type=float, default=40.0)
    ap.add_argument("--pml", type=int, default=6)
    ap.add_argument("--hout", type=float, default=40.0)
    ap.add_argument("--exc", type=int, default=1)
    ap.add_argument("--fc", type=float, default=25e9)
    ap.add_argument("--fstart", type=float, default=0.1e9)
    ap.add_argument("--fstep", type=float, default=0.1e9)
    ap.add_argument("--nrts", type=float, default=4e6)
    ap.add_argument("--end-db", type=float, default=-50.0)
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--work", default="/root/em_work")
    ap.add_argument("--data", default=os.path.join(HERE, "..", "..", "data", "em"))
    ap.add_argument("--img", default=os.path.join(HERE, "..", "..", "img"))
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    if a.cmd in ("run", "count"):
        cmd_run(a)
    elif a.cmd == "figure":
        cmd_figure(a)
    else:
        # analytic reference for the DRAWN spiral (n=4.5, w=12, s=2, dout=209: chapter 5 optimised LG)
        S.N_TURNS, S.W, S.S, S.DOUT = 4.5, 12.0, 2.0, 209.0
        S.cmd_combine(a)


if __name__ == "__main__":
    main()
