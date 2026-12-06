"""GDS -> spiral centerlines. Run inside KLayout batch mode:

    klayout -b -r kx_geom.py -rd gds=<file.gds> -rd out=<geom.json>

For each IND_MK (151/5) box: take the MetalTop (81/0) polygon inside it, erode it by w/2-5 nm so the
trace collapses to a ~10 nm line, read the line segments back from the polygon edges and chain them
into one polyline from the outer lead to the inner end.  The Metal3 underpass (42/0) that carries the
inner end out of the coil is found the same way.  Only w (from the design table, matched on the box
size) is assumed; turns, pitch, position and orientation come from the GDS.
"""
import json
import math

import klayout.db as kdb

# design table (design.py SPIRALS): name -> (n, w, s, dout)
TABLE = {"LG": (4.5, 12, 2, 209), "LS": (2.5, 14, 2, 111.5), "LD": (3.5, 14, 2, 236.5),
         "LT": (2.5, 14, 2, 161), "LF": (3.5, 12, 2, 184), "LW": (3.5, 12, 2, 194)}
EXIT_LEAD = 20.0
TOL = 0.05


def thin_segments(region, w, dbu):
    """Erode by w/2 - 5 nm; return list of ('H'|'V', fixed, lo, hi) centerline segments (um)."""
    d = int(round((w / 2 - 0.005) / dbu))
    er = region.sized(-d)
    hs, vs = [], []
    for poly in er.each():
        for e in poly.each_edge():
            x1, y1, x2, y2 = e.x1 * dbu, e.y1 * dbu, e.x2 * dbu, e.y2 * dbu
            if abs(y1 - y2) < 1e-9 and abs(x1 - x2) > 0.05:
                hs.append((y1, min(x1, x2), max(x1, x2)))
            elif abs(x1 - x2) < 1e-9 and abs(y1 - y2) > 0.05:
                vs.append((x1, min(y1, y2), max(y1, y2)))
    out = []
    for kind, lst in (("H", hs), ("V", vs)):
        lst.sort()
        clusters = []
        for f, a, b in lst:
            for c in clusters:
                if abs(c["f"] - f) < 0.02 and a <= c["hi"] + TOL and b >= c["lo"] - TOL:
                    c["fs"].append(f); c["lo"] = min(c["lo"], a); c["hi"] = max(c["hi"], b)
                    break
            else:
                clusters.append(dict(f=f, fs=[f], lo=a, hi=b))
        for c in clusters:
            out.append((kind, sum(c["fs"]) / len(c["fs"]), c["lo"], c["hi"]))
    return out


def chain(segs):
    """Chain H/V segments into a polyline (list of (x, y)); starts at the free end with smaller x+y."""
    def ends(s):
        k, f, a, b = s
        return ((a, f), (b, f)) if k == "H" else ((f, a), (f, b))
    n = len(segs)
    near = lambda p, q: abs(p[0] - q[0]) < 0.1 and abs(p[1] - q[1]) < 0.1
    deg = []
    for i, s in enumerate(segs):
        for e in ends(s):
            cnt = sum(1 for j, t in enumerate(segs) if j != i and any(near(e, f) for f in ends(t)))
            deg.append((i, e, cnt))
    free = [(i, e) for i, e, c in deg if c == 0]
    if not free:
        raise RuntimeError("no free end in spiral polyline")
    # corners: two perpendicular segments meet where the H end x equals the V line and V end y equals H line
    def corner(sh, sv):
        (_, y, a, b), (_, x, c, d) = sh, sv
        return x if (abs(x - a) < 0.1 or abs(x - b) < 0.1) else None, \
               y if (abs(y - c) < 0.1 or abs(y - d) < 0.1) else None
    used = [False] * n
    start_i = free[0][0]
    pts = []
    cur = start_i
    used[cur] = True
    # orient first segment so that its free end is the start
    k, f, a, b = segs[cur]
    fe = [e for i, e in free if i == cur][0]
    first = fe
    pts.append(first)
    while True:
        k, f, a, b = segs[cur]
        e0, e1 = ends(segs[cur])
        e_far = e1 if near(first, e0) else e0
        # next segment: perpendicular one whose line passes through e_far
        nxt = None
        for j, t in enumerate(segs):
            if used[j] or t[0] == k:
                continue
            kj, fj, aj, bj = t
            if kj == "V":   # vertical line x=fj, spans [aj,bj] in y; current is H at y=f
                if abs(fj - e_far[0]) < 0.1 and aj - 0.1 <= f <= bj + 0.1:
                    nxt = j; corner_pt = (fj, f); break
            else:           # H at y=fj spans [aj,bj] in x; current is V at x=f
                if abs(fj - e_far[1]) < 0.1 and aj - 0.1 <= f <= bj + 0.1:
                    nxt = j; corner_pt = (f, fj); break
        if nxt is None:
            pts.append(e_far)
            break
        pts.append(corner_pt)
        used[nxt] = True
        cur, first = nxt, corner_pt
    return pts


def extract(gds, out):
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.top_cell()
    dbu = ly.dbu
    reg = lambda l, d: kdb.Region(top.begin_shapes_rec(ly.find_layer(l, d)))
    mt, m3, mk = reg(81, 0), reg(42, 0), reg(151, 5)
    boxes = sorted([p.bbox() for p in mk.each()], key=lambda b: (b.left, b.bottom))
    res = []
    for b in boxes:
        wd, ht = sorted([b.width() * dbu, b.height() * dbu])[0:2]
        dout = wd - 22.0
        match = [k for k, v in TABLE.items() if abs(v[3] - dout) < 0.6]
        if not match:
            raise RuntimeError(f"box {b} dout {dout} not in table")
        key = match[0]
        n, w, s, do = TABLE[key]
        box = kdb.Region(b)
        spiral = thin_segments(mt & box, w, dbu)
        # keep only segments longer than the width (drops stack-corner dots)
        spiral = [t for t in spiral if t[3] - t[2] > 1.0]
        pts = chain(spiral)
        # orient: start = outer lead end (the end that touches the IND_MK box edge)
        def edge_dist(p):
            return min(p[0] - b.left * dbu, b.right * dbu - p[0], p[1] - b.bottom * dbu, b.top * dbu - p[1])
        if edge_dist(pts[-1]) < edge_dist(pts[0]):
            pts = pts[::-1]
        assert edge_dist(pts[0]) < 8.0 < edge_dist(pts[-1]), (key, pts[0], pts[-1])
        # underpass: Metal3 bar that touches the inner end
        und = [t for t in thin_segments(m3 & box, w, dbu) if t[3] - t[2] > 1.0]
        ie = pts[-1]
        under = None
        for k_, f, a, b_ in und:
            p = (f, a) if k_ == "V" else (a, f)
            q = (f, b_) if k_ == "V" else (b_, f)
            for e0, e1 in ((p, q), (q, p)):
                if abs(e0[0] - ie[0]) < 0.3 and abs(e0[1] - ie[1]) < 0.3:
                    under = [list(ie), list(e1)]
        # The M3 detection above fails where M3 straps merge with the underpass.  In the generator the
        # underpass always runs along local +y, which is the direction of the first coil segment
        # (pts[1] -> pts[2]), to 1 um inside the IND_MK edge.  Use that and check it against the
        # detected bar where there is one.
        (x1, y1), (x2, y2) = pts[1], pts[2]
        dx, dy = (x2 - x1), (y2 - y1)
        L_ = math.hypot(dx, dy)
        dx, dy = dx / L_, dy / L_
        bx = [b.left * dbu, b.bottom * dbu, b.right * dbu, b.top * dbu]
        if abs(dx) > 0.5:
            tgt = (bx[2] - 1.0) if dx > 0 else (bx[0] + 1.0)
            u_end = [tgt, ie[1]]
        else:
            tgt = (bx[3] - 1.0) if dy > 0 else (bx[1] + 1.0)
            u_end = [ie[0], tgt]
        if under is not None:
            assert abs(under[1][0] - u_end[0]) < 8 and abs(under[1][1] - u_end[1]) < 8, (key, under, u_end)
        res.append(dict(key=key, bbox=bx, n=n, w=w, s=s, dout=do, pts=[list(p) for p in pts],
                        under=[list(ie), u_end], under_detected=under is not None))
    # names: LT/LW pairs by x
    cnt = {}
    for r in sorted(res, key=lambda r: r["bbox"][0]):
        k = r["key"]
        if k in ("LT", "LW"):
            cnt[k] = cnt.get(k, 0) + 1
            r["name"] = {("LT", 1): "LT1", ("LT", 2): "LT2", ("LW", 1): "LWB", ("LW", 2): "LWC"}[(k, cnt[k])]
        else:
            r["name"] = k
    json.dump(dict(gds=gds, layers=dict(coil="81/0", under="42/0", marker="151/5"), spirals=res),
              open(out, "w"), indent=1)
    for r in res:
        print(r["name"], "bbox", [round(v, 1) for v in r["bbox"]], "pts", len(r["pts"]), "under", r["under"])


extract(gds, out)  # noqa: F821  (gds/out come from -rd)
