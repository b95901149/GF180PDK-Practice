#!/usr/bin/env python3
"""Chapter 8 topic A/B: ESD matrix of the v3.1 chip, generated from the drawn geometry (WSL python3, no klayout needed).

    python3 tools/esd_matrix.py          -> data/esd_matrix_v31.json, data/esd_matrix_v31.md

Input  data/segments_v31.json = every wire() call of /root/rx5g_ch7L/.../layout_top.py (v3.1), dumped by
       tools/dump_segments.py (klayout -b -r).  routes.json only keeps one lumped R per net tag, so the path
       resistance is rebuilt here from the real polylines: squares = length / width along the path, R = squares * Rsheet.
Sheet resistance (PDK sm141064.ngspice, res_typical / res_ss / res_ff, lines 410-417 / 441-448 / 472-479):
       Metal1-Metal4 0.09 / 0.102 / 0.078 ohm/sq, MetalTop (tm11k) 0.04 / 0.049 / 0.031 ohm/sq.
Not in routes.json: the C.rect() plates of place_esd (10 um Metal4 strap, Metal1 ground plate) and the clamp; these legs are
       written below with their drawn dimensions and marked "rect".
Diode drops (PDK diode models, series R included) are NOT in the matrix: they come from the ngspice runs of tools/esd_plan.py.
"""
import json
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]
SEG = json.loads((TUT / "data" / "segments_v31.json").read_text())["segs"]
RSH = {"typical": {"M1": .09, "M2": .09, "M3": .09, "M4": .09, "MT": .04},
       "ss": {"M1": .102, "M2": .102, "M3": .102, "M4": .102, "MT": .049},
       "ff": {"M1": .078, "M2": .078, "M3": .078, "M4": .078, "MT": .031}}
LIM_GATE, LIM_MIM, LIM_JN_P, LIM_JN_N = 6.5, 6.0, 10.5, 11.0


def _dist(poly, p):
    """distance along poly (manhattan polyline) of the point on it nearest to p (exact for points on the line)."""
    best, acc = (1e9, 0.0), 0.0
    for a, b in zip(poly, poly[1:]):
        seg = abs(b[0] - a[0]) + abs(b[1] - a[1])
        t = 0.0
        if seg:
            t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / (seg * seg / 1.0 if False else (((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2)))))
        q = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
        d = abs(q[0] - p[0]) + abs(q[1] - p[1])
        if d < best[0] - 1e-9:
            best = (d, acc + t * seg)
        acc += seg
    return best[1], best[0]


def along(net, a, b, layer=None, w=None):
    """length and (layer, width) of the drawn polyline of `net` between the points a and b (both must lie on it)."""
    for s in SEG:
        if s["net"] != net or (layer and s["layer"] != layer) or (w and s["w"] != w):
            continue
        da, ea = _dist(s["pts"], a)
        db, eb = _dist(s["pts"], b)
        if ea < 0.6 and eb < 0.6:
            return abs(db - da), s["layer"], s["w"]
    raise KeyError(f"no segment of {net} contains both {a} and {b}")


def leg(name, net, a, b, **kw):
    L, layer, w = along(net, a, b, **kw)
    return dict(name=name, layer=layer, w=w, L=L, src="routes")


def rect(name, layer, w, L, note=""):
    return dict(name=name, layer=layer, w=w, L=L, src="rect", note=note)


def lump(name, r, note):
    return dict(name=name, layer="-", w=None, L=None, R=r, src="est", note=note)


def finish(legs):
    for g in legs:
        if g["src"] == "est":
            g["R"] = {c: g["R"] * (RSH[c]["M4"] / RSH["typical"]["M4"]) for c in RSH}
            g["sq"] = None
        else:
            g["sq"] = g["L"] / g["w"]
            g["R"] = {c: g["sq"] * RSH[c][g["layer"]] for c in RSH}
    return dict(legs=legs, R={c: sum(g["R"][c] for g in legs) for c in RSH})


# ----------------------------------------------------------------------------- pads (layout_top.place_pads)
PADS = {
    "gnd_rf1": (60, 650, "ground"), "rfin": (60, 750, "signal"), "gnd_rf2": (60, 850, "ground"),
    "gnd_lo_a": (968, 60, "ground"), "lo1": (1068, 60, "signal"), "gnd_lo_b": (1168, 60, "ground"),
    "lo2": (1268, 60, "signal"), "gnd_lo_c": (1368, 60, "ground"),
    "ifp": (1400, 560, "signal"), "ifn": (1400, 660, "signal"), "gnd_r1": (1400, 760, "ground"),
    "vdd18": (620, 1305, "supply"), "gnd_t1": (740, 1305, "ground"), "vddv": (1000, 1305, "supply"),
    "gnd_t2": (1150, 1305, "ground"), "vtune": (1300, 1305, "signal"),
    "ibias": (300, 60, "signal"), "gnd_b1": (450, 60, "ground"), "vdd33": (600, 60, "supply"),
}
# what sits behind each pad: (element, limit name, limit V)
G, M, JN = ("gate oxide (3.3 V device)", LIM_GATE), ("MIM 2 fF/um2 dielectric", LIM_MIM), ("junction (drain/N-well to substrate)", None)
BEHIND = {
    "rfin": [("CIN 3 pF MIM, pad on its top plate", *M), ("LG -> g1: M1 gate (nfet_03v3 100 um x 2), seen through CIN/(CIN+Cg1) = 0.84 x pad", *G),
             ("RF diodes pd2nw -> vdd18, nd2ps -> gnd (100 um each)", "junction bv 10.5 / 11 V", LIM_JN_P)],
    "lo1": [("CW 0.64 pF MIM pad -> gnd, Wilkinson arm LWB, RISO 100 ohm to lo2, CWA 1.28 pF + CF2 0.7 pF MIM on fo, LF/CF1, CBO 2 pF MIM", *M),
            ("DC-floating: no path to a rail except the MIM caps", "-", None)],
    "lo2": [("CW 0.64 pF MIM pad -> gnd, Wilkinson arm LWC, RISO 100 ohm to lo1, CWA/CF2 MIM on fo", *M), ("DC-floating", "-", None)],
    "ifp": [("CL 0.5 pF MIM to gnd", *M), ("MLO drains (nfet_03v3, 2 of 4 in the quad), RL 1 kohm to vdd33", "junction bv 11 V", LIM_JN_N)],
    "ifn": [("CL 0.5 pF MIM to gnd", *M), ("MLO drains (nfet_03v3, 2 of 4), RL 1 kohm to vdd33", "junction bv 11 V", LIM_JN_N)],
    "vtune": [("MV varactor S/D (nfet_03v3 40 um x 8 x 6 each, 2 units): gate oxide to the tank nodes", *G), ("varactor S/D n+ to substrate", "junction bv 11 V", LIM_JN_N)],
    "ibias": [("MR1 (diode-connected) + MC gates: nfet_03v3 5 um, gate on the pad", *G), ("MR1 drain n+ junction", "junction bv 11 V", LIM_JN_N),
              ("RVB 2 kohm poly -> vb -> LNA bias", "-", None)],
    "vdd18": [("LNA cascode M2 gate is tied straight to vdd18 (vdd18_cg)", *G), ("4 x 20 pF + 7 pF decap MIM", *M),
              ("LD centre tap -> M2 drain; clamp BigFET drain; RF-diode N-well", "junction bv 10.5 / 11 V", LIM_JN_P)],
    "vddv": [("4 x 20 pF decap MIM", *M), ("LT1/LT2 centre taps (spirals) -> MX drains; LO buffer RD/RDUM 50 ohm -> MB drains", "junction bv 11 V", LIM_JN_N)],
    "vdd33": [("4 x 20 pF decap MIM", *M), ("MP1/MP2 PMOS sources + N-well ties (pfet_03v3), RDIV1 28 kohm; gate pg floats on MC drain: Vsg", *G),
              ("RL 1 kohm -> ifp/ifn -> MLO drains", "junction bv 11 V", LIM_JN_N)],
}
for g_ in [k for k, v in PADS.items() if v[2] == "ground"]:
    BEHIND[g_] = [("Metal1 ground plane (every ground pad is one net)", "-", None)]
PROTECT_V31 = {
    "rfin": "dual diode 100 um pd2nw + nd2ps; pd2nw -> vdd18 -> clamp (BigFET 2000 um)",
    "vdd18": "one RC clamp (BigFET nfet_03v3 2000 um, 280 kohm / 2.5 pF, 3 inverters) 685 um of 6 um Metal4 away",
    "vddv": "none", "vdd33": "none", "ifp": "none", "ifn": "none", "lo1": "none", "lo2": "none", "vtune": "none", "ibias": "none",
}
for g_ in [k for k, v in PADS.items() if v[2] == "ground"]:
    PROTECT_V31[g_] = "-"


def build():
    rows = {}
    # ---------------------------------------------------------------- RF pad
    # pad -> Metal-Top wire (100,750)->(175,750), 10 um: only the stretch to the two diode stacks (x = 108.8 and 116.8) is on the HBM path
    feed = leg("pad -> diode stacks (MT 10 um, x 100 -> 116.8)", "rfin", (100, 750), (116.8, 750))
    # diode N-well tap stack -> vdd18 strap: Metal4 10 um x (800.1 -> 926) + 11 um to the riser (rect, place_esd)
    run = rect("vdd18 strap, Metal4 10 um from y 800.1 to 926, then 128 - 119.45 um to the riser", "M4", 10.0, (926 - 800.1) + (128 - 119.45), "place_esd rects")
    stack = rect("N-well tap stack Metal1-4, 2.5 um x 99 um, fed at one end: /3 for the distributed diode current", "M4", 2.5 * 4, 99.0 / 3, "4 layers in parallel (ideal vias)")
    clamp_in = lump("vdd18 bus x 100-128 -> clamp drains (5 straps) + gLayout rails", 0.38 - 0.0, "hbm_v31.py r_cl_v31 (0.38 ohm typ.) incl. tie ring")
    gnd_ret = lump("clamp ground return (tie ring + Metal1 plane to gnd_rf2)", 0.10, "hbm_v31.py estimate 0.1 ohm")
    rows["rfin"] = {"PS (pad+ vs gnd): pad -> pd2nw -> vdd18 -> clamp -> gnd": finish([feed, stack, run, clamp_in, gnd_ret])}
    # NS: gnd -> nd2ps (forward) -> pad: Metal1 plate 4.36 um wide x 114 um + 12 um x 4 um to the gnd_rf1 plate; diode N+ stack to the pad wire
    plate = rect("nd2ps P+ tie plate Metal1, 4.36 um x 114 um fed at the pad-side end: /3", "M1", 4.36, 114.0 / 3, "place_esd rect")
    link = rect("Metal1 plate -> gnd_rf1 pad plate (x 96 -> 108.4, 4 um)", "M1", 4.0, 12.4, "place_esd rect")
    rows["rfin"]["NS (pad- vs gnd): gnd -> nd2ps forward -> pad"] = finish([feed, plate, link])
    # PD: pad+ vs vdd18 pad grounded: pd2nw -> strap -> riser -> route to the vdd18 pad
    r_riser = [leg("riser (125,921)->(125,1218) 6 um", "vdd18_casc", (125, 921), (125, 1218)),
               leg("(125,1218)->(300,1218)", "vdd18_casc", (125, 1218), (300, 1218)),
               leg("(300,1218)->(300,1290)", "vdd18_casc", (300, 1218), (300, 1290)),
               leg("bus (300,1290)->(510,1290)", "vdd18_bus", (300, 1290), (510, 1290)),
               leg("(510,1290)->pad edge (580,1290)", "vdd18", (510, 1290), (580, 1290))]
    rows["rfin"]["PD (pad+ vs vdd18 pad grounded): pd2nw -> strap -> riser -> vdd18 pad"] = finish([feed, stack, run] + r_riser)

    # ---------------------------------------------------------------- vdd18 pad
    v18 = [leg("pad edge -> first decap (580 -> 510, 6 um)", "vdd18", (580, 1290), (510, 1290)),
           leg("bus 510 -> 300 (6 um)", "vdd18_bus", (510, 1290), (300, 1290)),
           leg("(300,1290)->(300,1218)", "vdd18_casc", (300, 1290), (300, 1218)),
           leg("(300,1218)->(125,1218)", "vdd18_casc", (300, 1218), (125, 1218)),
           leg("riser (125,1218)->(125,1060) 6 um to the clamp bus", "vdd18_casc", (125, 1218), (125, 1060)),
           lump("clamp bus + drains + gnd return", 0.38 + 0.10 - 0.0, "as RF path")]
    rows["vdd18"] = {"PS (pad+ vs gnd): pad -> riser -> clamp -> gnd": finish(v18)}

    # ---------------------------------------------------------------- unprotected pads: R from the pad to the first element behind it
    rows["vddv"] = {"PS: pad -> trunk -> VCO tank taps (no protection)": finish([
        leg("pad edge -> (1000,1200)", "vddv", (1000, 1265), (1000, 1200)),
        leg("(1000,1200)->(1000,1100)", "vddv_br", (1000, 1200), (1000, 1100)),
        leg("(1000,1100)->(1054,1100)->(1054,1005) LT2 tap", "vddv_br", (1054, 1100), (1054, 1005)),
        ])}
    rows["vdd33"] = {"PS: pad -> trunk -> mixer loads / bias (no protection)": finish([
        leg("pad edge -> (600,275)", "vdd33", (600, 100), (600, 275)),
        leg("(600,275)->(725,450)->(725,745) mixer load branch", "vdd33_br", (600, 275), (725, 745)),
        ])}
    rows["ifp"] = {"PS: pad -> ifp -> mixer (no protection)": finish([
        leg("pad -> (990,636) Metal4 4 um", "ifp", (1360, 560), (990, 636), w=4)])}
    rows["ifn"] = {"PS: pad -> ifn -> mixer (no protection)": finish([
        leg("pad -> (1015,655) Metal4 4 um", "ifn", (1360, 660), (1015, 655), w=4)])}
    rows["lo1"] = {"PS: pad -> Wilkinson arm (no protection, DC floating)": finish([
        leg("pad (1068,100) -> LWB lead (1147,219) MT 8 um", "lo1", (1068, 100), (1147, 219), w=8)])}
    rows["lo2"] = {"PS: pad -> Wilkinson arm (no protection, DC floating)": finish([
        leg("pad (1268,100) -> LWC lead (1189,219) MT 8 um", "lo2", (1268, 100), (1189, 219), w=8)])}
    rows["vtune"] = {"PS: pad -> Metal3 riser -> varactor S/D (no protection)": finish([
        leg("riser (1300,1265)->(650,770) Metal3 2 um", "vtune", (1300, 1265), (650, 850), layer="M3", w=2)])}
    rows["ibias"] = {"PS: pad -> Metal3 1.5 um -> MR1/MC gates (no protection)": finish([
        leg("pad (300,88) -> (300,385)", "ibias", (300, 88), (300, 385), layer="M3", w=1.5)])}
    for g_ in [k for k, v in PADS.items() if v[2] == "ground"]:
        rows[g_] = {"return: pad stack Metal1-MT 80 um square, ties into the Metal1 plane": finish([
            lump("plane spreading to the nearest clamp/diode ground tap (<100 um)", 0.10, "0.09 ohm/sq plane, estimate as hbm_v31.py")])}
    return rows


def main():
    rows = build()
    out = []
    for name, (x, y, kind) in PADS.items():
        out.append(dict(pad=name, x=x, y=y, kind=kind,
                        behind=[dict(element=e, limit=ln, limit_V=lv) for e, ln, lv in BEHIND[name]],
                        protection_v31=PROTECT_V31[name],
                        paths={m: dict(R_typ=p["R"]["typical"], R_ss=p["R"]["ss"], R_ff=p["R"]["ff"],
                                       legs=[{k: v for k, v in g.items() if k != "R"} | {"R_typ": g["R"]["typical"]} for g in p["legs"]])
                               for m, p in rows[name].items()}))
    meta = dict(source="data/segments_v31.json (layout_top.py v3.1)", rsh=RSH,
                limits=dict(gate_oxide_V=LIM_GATE, mim_V=LIM_MIM, junction_pd2nw_V=LIM_JN_P, junction_nd2ps_V=LIM_JN_N,
                            note="gate 6.5 V = project assumption (ch6); MIM 6 V = 'usable for Volt <= 6V' in sm141064.ngspice header line 91 "
                                 "(operating rating, ESD dielectric breakdown is not documented in the PDK files); junction = bv of the diode models (10.5 / 11 V)"))
    (TUT / "data" / "esd_matrix_v31.json").write_text(json.dumps(dict(meta=meta, pads=out), indent=1))
    md = ["# ESD matrix of v3.1 (generated by tools/esd_matrix.py)", "",
          "R = squares x PDK sheet resistance (Metal1-4 0.09, MetalTop 0.04 ohm/sq typ; ss 0.102/0.049). Diode drops are in esd_plan.md. "
          "Limits: gate oxide 6.5 V (assumption), MIM 6 V (PDK model header, operating rating), junction 10.5 (pd2nw) / 11 V (nd2ps) = model bv.", "",
          "| pad | kind | what sits behind it (limit) | v3.1 protection | stress mode: metal path R typ / ss (ohm) |", "|---|---|---|---|---|"]
    for r in out:
        beh = "; ".join(f"{b['element']} [{b['limit']}{'' if b['limit_V'] is None else ' ' + str(b['limit_V']) + ' V'}]" if b["limit"] != "-" else b["element"]
                        for b in r["behind"])
        pth = "<br>".join(f"{m}: **{p['R_typ']:.2f} / {p['R_ss']:.2f}**" for m, p in r["paths"].items())
        md.append(f"| {r['pad']} | {r['kind']} | {beh} | {r['protection_v31']} | {pth} |")
    md += ["", "## Legs", ""]
    for r in out:
        for m, p in r["paths"].items():
            md.append(f"**{r['pad']} / {m}**  (total {p['R_typ']:.2f} ohm typ)")
            md.append("")
            md.append("| leg | layer | width um | length um | squares | R typ ohm | source |")
            md.append("|---|---|---|---|---|---|---|")
            for g in p["legs"]:
                sq = "" if g.get("sq") is None else f"{g['sq']:.1f}"
                md.append(f"| {g['name']} | {g['layer']} | {'' if g['w'] is None else g['w']} | {'' if g['L'] is None else round(g['L'], 1)} | {sq} | {g['R_typ']:.3f} | {g['src']} |")
            md.append("")
    (TUT / "data" / "esd_matrix_v31.md").write_text("\n".join(md))
    for r in out:
        print(r["pad"], {m: round(p["R_typ"], 2) for m, p in r["paths"].items()})


if __name__ == "__main__":
    main()
