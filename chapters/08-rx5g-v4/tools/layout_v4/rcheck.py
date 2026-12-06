"""Chapter 8: metal resistance / IR-drop check on the drawn layout (pad -> clamp budgets of data/esd_plan.md).

Each net is cut out of the GDS with KLayout's LayoutToNetlist (Metal1-MetalTop + Via1-4), rasterised on a square grid
(g um; a cell belongs to a layer when its centre is inside the net's metal) and solved as a resistor network:
same-layer neighbours R = sheet resistance (square cells), vias between layers R = R_VIA / (number of vias whose
centre falls in the cell).  Contacts, poly and diffusion are not included (metal only).
  mode "R":  resistance between two terminal regions (all net metal inside the boxes, every layer).
  mode "IR": terminal "feed" held at 0 V, DC currents drawn out of load boxes; reports the drop at each load.
Numbers used: sheet Metal1-4 0.09 ohm/sq, MetalTop (11 kA) 0.04 ohm/sq (the routes_v4.json values); R_VIA 4.5 ohm
per Via1-4 cut (assumed typical; vias are arrays, so the result is insensitive to it).  Paths that leave the
computation window are dropped (conservative).

    glayout-venv python rcheck.py rx5g_top.gds checks.json out.json
"""
import json
import sys

import klayout.db as kdb
import numpy as np
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import spsolve

METAL = [("m1", 34, 0.09), ("m2", 36, 0.09), ("m3", 42, 0.09), ("m4", 46, 0.09), ("mt", 81, 0.04)]
VIAS = [("v1", 35), ("v2", 38), ("v3", 40), ("v4", 41)]
R_VIA = 4.5


def extract(ly, top):
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
    lay = [l2n.make_layer(ly.layer(l, 0), n) for n, l, _ in METAL]
    via = [l2n.make_layer(ly.layer(l, 0), n) for n, l in VIAS]
    for r in lay:
        l2n.connect(r)
    for i, v in enumerate(via):
        l2n.connect(v)
        l2n.connect(lay[i], v)
        l2n.connect(v, lay[i + 1])
    l2n.extract_netlist()
    return l2n, lay, via


def build(l2n, lay, via, net, win, g, dbu):
    x0, y0, x1, y1 = win
    nx, ny = int(np.ceil((x1 - x0) / g)), int(np.ceil((y1 - y0) / g))
    wbox = kdb.Region(kdb.DBox(x0, y0, x1, y1).to_itype(dbu))
    cov = np.zeros((len(METAL), ny, nx), bool)
    for k, r in enumerate(lay):
        reg = (l2n.shapes_of_net(net, r, True) & wbox).merged()
        for p in reg.each():
            for t in p.decompose_trapezoids():
                b = t.bbox()
                bx1, by1, bx2, by2 = b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu
                i1 = int(np.ceil((bx1 - x0) / g - 0.5))
                i2 = int(np.floor((bx2 - x0) / g - 0.5)) + 1
                j1 = int(np.ceil((by1 - y0) / g - 0.5))
                j2 = int(np.floor((by2 - y0) / g - 0.5)) + 1
                if i2 > i1 and j2 > j1:
                    cov[k, max(j1, 0):min(j2, ny), max(i1, 0):min(i2, nx)] = True
    nvia = np.zeros((len(VIAS), ny, nx))
    for k, v in enumerate(via):
        reg = l2n.shapes_of_net(net, v, True) & wbox
        c = np.array([[(p.bbox().center().x * dbu - x0) / g, (p.bbox().center().y * dbu - y0) / g] for p in reg.each()])
        if len(c):
            ix, iy = np.clip(c[:, 0].astype(int), 0, nx - 1), np.clip(c[:, 1].astype(int), 0, ny - 1)
            np.add.at(nvia[k], (iy, ix), 1)
    idx = -np.ones(cov.shape, int)
    idx[cov] = np.arange(cov.sum())
    a, b, gg = [], [], []
    for k, (_, _, rs) in enumerate(METAL):
        for sl1, sl2 in (((slice(None), slice(0, -1)), (slice(None), slice(1, None))),
                         ((slice(0, -1), slice(None)), (slice(1, None), slice(None)))):
            m = cov[k][sl1] & cov[k][sl2]
            a.append(idx[k][sl1][m]); b.append(idx[k][sl2][m]); gg.append(np.full(m.sum(), 1.0 / rs))
    for k in range(len(VIAS)):
        m = cov[k] & cov[k + 1] & (nvia[k] > 0)
        a.append(idx[k][m]); b.append(idx[k + 1][m]); gg.append(nvia[k][m] / R_VIA)
    a, b, gg = np.concatenate(a), np.concatenate(b), np.concatenate(gg)
    n = int(cov.sum())
    G = sp.coo_matrix((np.r_[gg, gg], (np.r_[a, b], np.r_[b, a])), shape=(n, n)).tocsr()
    return G, idx, (x0, y0, g)


def cells_in(idx, frame, boxes):
    x0, y0, g = frame
    out = []
    for bx in boxes:
        i1, i2 = int(np.floor((bx[0] - x0) / g)), int(np.ceil((bx[2] - x0) / g))
        j1, j2 = int(np.floor((bx[1] - y0) / g)), int(np.ceil((bx[3] - y0) / g))
        s = idx[:, max(j1, 0):max(j2, 0), max(i1, 0):max(i2, 0)]
        out.append(s[s >= 0].ravel())
    return np.unique(np.concatenate(out)) if out else np.array([], int)


def solve(G, fixed, vfix, inj):
    n = G.shape[0]
    L = sp.diags(np.asarray(G.sum(axis=1)).ravel()) - G
    nc, lab = connected_components(G, directed=False)
    live = np.isin(lab, np.unique(lab[fixed]))
    free = np.setdiff1d(np.nonzero(live)[0], fixed)
    V = np.full(n, np.nan)
    V[fixed] = vfix
    rhs = inj[free] - L[free][:, fixed] @ vfix
    V[free] = spsolve(L[free][:, free].tocsc(), rhs)
    return V, L, lab


def main():
    gds, spec, out = sys.argv[1:4]
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.top_cell()
    dbu = ly.dbu
    l2n, lay, via = extract(ly, top)
    res, lines = [], []
    for c in json.load(open(spec)):
        net = l2n.probe_net(lay[[m[0] for m in METAL].index(c["probe"][0])], kdb.DPoint(*c["probe"][1:]))
        boxes = [b for k in ("a", "b", "feed") for b in c.get(k, [])] + [ld[1] for ld in c.get("loads", [])]
        m = c.get("margin", 60.0)
        win = (min(b[0] for b in boxes) - m, min(b[1] for b in boxes) - m, max(b[2] for b in boxes) + m,
               max(b[3] for b in boxes) + m)
        g = c.get("grid", 2.0)
        G, idx, fr = build(l2n, lay, via, net, win, g, dbu)
        if c.get("mode", "R") == "R":
            A, B = cells_in(idx, fr, c["a"]), cells_in(idx, fr, c["b"])
            B = np.setdiff1d(B, A)
            fixed = np.r_[A, B]
            V, L, lab = solve(G, fixed, np.r_[np.ones(len(A)), np.zeros(len(B))], np.zeros(G.shape[0]))
            if not len(A) or not len(B) or not np.intersect1d(lab[A], lab[B]).size:
                r = float("inf")
            else:
                Vn = np.nan_to_num(V)
                r = 1.0 / float((L[A] @ Vn).sum())
            ok = r <= c["budget"]
            res.append(dict(name=c["name"], R_ohm=r, budget=c["budget"], ok=ok, grid=g, nodes=G.shape[0]))
            lines.append(f"{c['name']:34s} R = {r:7.3f} ohm   budget {c['budget']:.2f}   {'ok' if ok else 'FAIL'}")
        else:
            F = cells_in(idx, fr, c["feed"])
            inj = np.zeros(G.shape[0])
            ld_cells = []
            for name, bx, amp in c["loads"]:
                s = np.setdiff1d(cells_in(idx, fr, [bx]), F)
                inj[s] -= amp / max(len(s), 1)
                ld_cells.append((name, s, amp))
            V, L, lab = solve(G, F, np.zeros(len(F)), inj)
            for name, s, amp in ld_cells:
                dv = -1e3 * float(np.nanmean(V[s])) if len(s) else float("nan")
                res.append(dict(name=c["name"] + ":" + name, drop_mV=dv, I_mA=amp * 1e3, grid=g))
                lines.append(f"{c['name'] + ': ' + name:34s} IR drop {dv:7.2f} mV  (load {amp * 1e3:.1f} mA)")
    json.dump(res, open(out, "w"), indent=1)
    print("\n".join(lines))
    bad = [r for r in res if r.get("ok") is False]
    print(f"resistance checks {sum('ok' in r for r in res)}, failing {len(bad)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
