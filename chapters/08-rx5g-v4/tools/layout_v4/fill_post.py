"""Chapter 8 phase 4b: post-process the PDK dummy fill (filler_generation/fill_all.rb) of the v4 chip.

The PDK filler puts floating dummy squares (datatype 4) as instances of small fill cells into seven container
cells (COMP_FILL, POLY2_FILL, METAL1..5_FILL).  It ignores IND_MK on metal, the RF nets and the pad keep-out, and
its grid is not symmetric about the I/Q axis.  This script keeps the hierarchy (fill cells placed as row arrays):
  1. removes every fill square touching the exclusion region:
       IND_MK + 20 um, PAD opening + 20 um (pad keep-out), MIM top plate (FuseTop 75/0) + 2 um,
       metal of the RF / LO nets (labels below) + 10 um;
  2. I/Q window (x 800-1400, y 470-1070): removes all fill, then puts back each upper-half metal fill square
     together with its mirror image about y = 770 when the mirror position is clear (2 um from same-layer metal,
     outside the exclusion); COMP / Poly2 fill is left out of the window (symmetric by being empty).
All box tests are done as region operations on the whole set of fill squares of one layer.

    klayout -b -r fill_post.py -rd src=filled.gds -rd dst=out.gds -rd log=report.json
"""
import json
from collections import defaultdict

import klayout.db as kdb

src, dst, logf = globals()["src"], globals()["dst"], globals()["log"]
AX = 770.0
WIN = (800.0, 470.0, 1400.0, 1070.0)
RF = ["rfin", "n1", "g1", "lnaout", "tp", "tn", "iso_p", "iso_n", "i_xp", "i_xn", "q_yp", "q_yn", "i_op", "i_on",
      "q_op", "q_on", "bo", "fo", "lo1", "lo2"]
METAL = [(34, "METAL1_FILL"), (36, "METAL2_FILL"), (42, "METAL3_FILL"), (46, "METAL4_FILL"), (81, "METAL5_FILL")]
VIAS = [35, 38, 40, 41]

ly = kdb.Layout()
ly.read(src)
top = ly.top_cell()
dbu = ly.dbu


def um(v):
    return int(round(v / dbu))


def reg(l, d=0):
    return kdb.Region(top.begin_shapes_rec(ly.layer(l, d)))


# ---------------------------------------------------------------- exclusion region
excl = reg(151, 5).merged().sized(um(20.0))
excl += reg(37, 0).merged().sized(um(20.0))
excl += reg(75, 0).merged().sized(um(2.0))
# RF nets: metal with the inductor areas (IND_MK) cut out, otherwise the spirals tie the RF nodes to the supplies
ind = reg(151, 5).merged()
l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
ml = []
for l, _ in METAL:
    r = reg(l, 0) - ind
    l2n.register(r, "m%d" % l)
    ml.append(r)
vl = []
for l in VIAS:
    r = reg(l, 0)
    l2n.register(r, "v%d" % l)
    vl.append(r)
for r in ml:
    l2n.connect(r)
for i, v in enumerate(vl):
    l2n.connect(v)
    l2n.connect(ml[i], v)
    l2n.connect(v, ml[i + 1])
l2n.extract_netlist()
nets = {}
for k, (l, _) in enumerate(METAL):
    it = top.begin_shapes_rec(ly.layer(l, 10))
    while not it.at_end():
        sh = it.shape()
        if sh.is_text() and sh.text.string in RF:
            p = it.trans() * sh.text.trans.disp
            for mr in ml:   # the label point may sit on a different metal than the route: probe all
                n = l2n.probe_net(mr, kdb.Point(p.x, p.y))
                if n is not None:
                    nets[(sh.text.string, n.cluster_id)] = n
        it.next()
rf = kdb.Region()
skipped, good = set(), set()
for (lab, cid), n in nets.items():
    s = kdb.Region()
    for r in ml:
        s += l2n.shapes_of_net(n, r, True)
    if s.area() * dbu * dbu > 1.0e5:   # label probed onto the ground / supply mesh (2.5 mm2), not an RF net
        skipped.add(lab)
        continue
    good.add(lab)
    rf += s
excl += rf.merged().sized(um(10.0))
excl = excl.merged()
print("RF net metal area %.0f um2, exclusion area %.0f um2, die bbox %s" % (
    rf.merged().area() * dbu * dbu, excl.area() * dbu * dbu, top.dbbox()), flush=True)
win = kdb.Region(kdb.DBox(*WIN).to_itype(dbu))
win_in = win.sized(um(-2.0))
ax2 = um(2 * AX)

rep = {"rf_nets_found": sorted({k[0] for k in nets}), "rf_labels_excluded": sorted(good),
       "rf_labels_without_own_net": sorted(set(RF) - good), "mesh_probes_ignored": sorted(skipped),
       "rf_metal_um2": round(rf.merged().area() * dbu * dbu), "exclusion_um2": round(excl.area() * dbu * dbu),"fill": "floating (not connected)", "layers": {}}
cells = {c.name: c for c in ly.each_cell()}
for name in ("COMP_FILL", "POLY2_FILL") + tuple(n for _, n in METAL):
    cont = cells.get(name)
    if cont is None:
        continue
    metal_layer = dict((n, l) for l, n in METAL).get(name)
    # explode to (cell, x, y)
    pos = []
    for inst in cont.each_inst():
        cia = inst.cell_inst
        t0 = cia.trans
        assert t0.rot == 0 and not t0.is_mirror()
        for i in range(max(cia.na, 1) if cia.is_regular_array() else 1):
            for j in range(max(cia.nb, 1) if cia.is_regular_array() else 1):
                d = t0.disp + (cia.a * i + cia.b * j if cia.is_regular_array() else kdb.Vector())
                pos.append((cia.cell_index, d.x, d.y))
    n0 = len(pos)
    cbb = {ci: ly.cell(ci).bbox() for ci in {p[0] for p in pos}}
    boxes = kdb.Region()
    boxes.merged_semantics = False
    key = {}
    for p in pos:
        b = cbb[p[0]].moved(p[1], p[2])
        boxes.insert(b)
        key[(b.left, b.bottom, b.right, b.top)] = p

    def keys_of(r):
        return {key[(q.bbox().left, q.bbox().bottom, q.bbox().right, q.bbox().top)] for q in r.each()}
    boxes_np = boxes
    bad = keys_of(boxes_np.interacting(excl)) | keys_of(boxes_np.interacting(win))
    kept = [p for p in pos if p not in bad]
    mirrored = []
    if metal_layer:
        drawn = reg(metal_layer, 0).merged().sized(um(2.0))
        up = boxes_np.inside(win_in).not_interacting(excl)
        up = [q.bbox() for q in up.each() if q.bbox().bottom >= um(AX + 1.0)]
        mreg = kdb.Region()
        mreg.merged_semantics = False
        mk = {}
        for b in up:
            m = kdb.Box(b.left, ax2 - b.top, b.right, ax2 - b.bottom)
            mreg.insert(m)
            mk[(m.left, m.bottom, m.right, m.top)] = b
        okm = mreg.inside(win_in).not_interacting(excl).not_interacting(drawn)
        for q in okm.each():
            m = q.bbox()
            b = mk[(m.left, m.bottom, m.right, m.top)]
            p = key[(b.left, b.bottom, b.right, b.top)]
            kept.append(p)
            mirrored.append(p)
    # rebuild: row arrays of equal pitch for the kept squares, single mirrored instances
    for inst in list(cont.each_inst()):
        inst.delete()
    rows = defaultdict(list)
    for ci, x, y in kept:
        rows[(ci, y)].append(x)
    n_arr = 0
    for (ci, y), xs in rows.items():
        xs.sort()
        k = 0
        while k < len(xs):
            m = k + 1
            pitch = xs[m] - xs[k] if m < len(xs) else 0
            while m < len(xs) and xs[m] - xs[m - 1] == pitch:
                m += 1
            if m - k > 1:
                cont.insert(kdb.CellInstArray(ci, kdb.Trans(xs[k], y), kdb.Vector(pitch, 0), kdb.Vector(0, 0), m - k, 1))
            else:
                cont.insert(kdb.CellInstArray(ci, kdb.Trans(xs[k], y)))
            n_arr += 1
            k = m
    for ci, x, y in mirrored:
        cont.insert(kdb.CellInstArray(ci, kdb.Trans(0, True, kdb.Vector(0, ax2)) * kdb.Trans(x, y)))
    rep["layers"][name] = dict(squares_before=n0, squares_after=len(kept) + len(mirrored),
                               removed=n0 - (len(kept) - len(mirrored)), iq_mirror_pairs=len(mirrored),
                               instances=n_arr + len(mirrored))
    print(name, rep["layers"][name], flush=True)
for c in list(ly.top_cells()):
    if c.cell_index() != top.cell_index():
        c.prune_cell()
ly.write(dst)
json.dump(rep, open(logf, "w"), indent=1)
print("wrote", dst)
