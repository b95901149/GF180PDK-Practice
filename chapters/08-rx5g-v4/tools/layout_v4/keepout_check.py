"""Chapter 8: pad keep-out check of the v4 chip.

Rule (PLAN_v8 phase 2): within 20 um of every pad opening (PAD 37/0) there may only be the pad's own lead
(conductors on the pad's net) and its ESD diodes (the diode blocks listed in terminals.json "esd").
Checked layers: every conductor and device-forming layer (COMP, Poly2, N-well, LVPWELL, contacts, Metal1-5, vias,
MIM top plate).  Own-net shapes come from KLayout's LayoutToNetlist (same connectivity as lvs_lite.py).

    glayout-venv python keepout_check.py rx5g_top.gds terminals.json report.txt [keepout_um=20]
Exit status 0 when there are no violations.
"""
import json
import sys

import klayout.db as kdb

METAL = [("m1", 34), ("m2", 36), ("m3", 42), ("m4", 46), ("mt", 81)]
VIAS = [("v1", 35, "m1", "m2"), ("v2", 38, "m2", "m3"), ("v3", 40, "m3", "m4"), ("v4", 41, "m4", "mt")]
DEVICE = [("comp", 22), ("poly", 30), ("nwell", 21), ("lvpwell", 204), ("cont", 33), ("mimtop", 75)]
FILL = [("fill_comp", 22), ("fill_poly", 30), ("fill_m1", 34), ("fill_m2", 36), ("fill_m3", 42), ("fill_m4", 46), ("fill_mt", 81)]   # dummy fill, datatype 4: never allowed


def main():
    gds, term, rep = sys.argv[1:4]
    ko = float(sys.argv[4]) if len(sys.argv) > 4 else 20.0
    ly = kdb.Layout()
    ly.read(gds)
    top = ly.top_cell()
    dbu = ly.dbu
    l2n = kdb.LayoutToNetlist(kdb.RecursiveShapeIterator(ly, top, []))
    lay = {n: l2n.make_layer(ly.layer(l, 0), n) for n, l in METAL}
    via = {}
    for n, l, a, b in VIAS:
        via[n] = l2n.make_layer(ly.layer(l, 0), n)
    for n in lay:
        l2n.connect(lay[n])
    for n, l, a, b in VIAS:
        l2n.connect(via[n])
        l2n.connect(lay[a], via[n])
        l2n.connect(via[n], lay[b])
    l2n.extract_netlist()
    esd = kdb.Region()
    for b in json.load(open(term))["esd"]:
        esd.insert(kdb.Box(*[round(v / dbu) for v in b]))
    dev = {n: kdb.Region(top.begin_shapes_rec(ly.layer(l, 0))) for n, l in DEVICE}
    dev.update({n: kdb.Region(top.begin_shapes_rec(ly.layer(l, 4))) for n, l in FILL})
    flat = {n: kdb.Region(top.begin_shapes_rec(ly.layer(l, 0))) for n, l in METAL + [(v[0], v[1]) for v in VIAS]}
    openings = kdb.Region(top.begin_shapes_rec(ly.layer(37, 0))).merged()
    lines, nviol = [], 0
    for op in openings.each():
        c = op.bbox().center()
        zone = kdb.Region(op).sized(round(ko / dbu)) - kdb.Region(op)
        net = l2n.probe_net(lay["mt"], kdb.DPoint(c.x * dbu, c.y * dbu))
        name = net.expanded_name() if net is not None else "?"
        bad = []
        for n, r in list(lay.items()) + list(via.items()):
            own = l2n.shapes_of_net(net, r, True) if net is not None else kdb.Region()
            v = ((flat[n] & zone) - own - esd).merged()
            v = v.with_area(round(0.01 / dbu / dbu), None, False)        # ignore numerical slivers
            if not v.is_empty():
                bad.append((n, v))
        for n, r in dev.items():
            v = ((r & zone) - esd).merged()
            if not v.is_empty():
                bad.append((n, v))
        cnt = sum(v.count() for _, v in bad)
        nviol += cnt
        lines.append(f"pad {name:10s} opening centre ({c.x * dbu:.1f}, {c.y * dbu:.1f}): {cnt} violation(s)")
        for n, v in bad:
            for p in list(v.each())[:5]:
                bb = p.bbox()
                lines.append(f"    {n:7s} ({bb.left * dbu:.2f}, {bb.bottom * dbu:.2f}) - ({bb.right * dbu:.2f}, {bb.top * dbu:.2f})")
    lines.append(f"pads {openings.count()}  keep-out {ko:g} um  violations {nviol}")
    open(rep, "w").write("\n".join(lines) + "\n")
    print(lines[-1])
    sys.exit(1 if nviol else 0)


if __name__ == "__main__":
    main()
