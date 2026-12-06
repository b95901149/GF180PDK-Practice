#!/usr/bin/env python3
"""Chapter 8 topic A/B: condense data/esd_plan_raw.json + esd_plan_extra.json into data/esd_plan.json and data/esd_plan.md.
    python3 tools/esd_plan_report.py        (WSL)
The 'plan' entries are exactly what the layout step draws: diode strip lengths and fingers, clamp BigFET widths, trunk-resistance budgets."""
import json
from pathlib import Path

TUT = Path(__file__).resolve().parents[1]
raw = json.loads((TUT / "data" / "esd_plan_raw.json").read_text())
ext = json.loads((TUT / "data" / "esd_plan_extra.json").read_text())
G, M, JN = 6.5, 6.0, 10.5


def one(rows, **kw):
    r = [x for x in rows if all(x.get(k) == v for k, v in kw.items())]
    assert len(r) == 1, (kw, len(r))
    return r[0]


def rfrow(geom, ld, w):
    t = one(raw["rf"], geom=geom, ld=ld, wbig=w, corner="typical", pol=1)
    s = one(raw["rf"], geom=geom, ld=ld, wbig=w, corner="ss", pol=1)
    return t, s


def capof(ld, f=3.5e9):
    return one(raw["cap"], ld=ld, f=f)


def ok(v, lim):
    return "pass" if v <= lim else "FAIL"


plan = {}
md = ["# ESD plan for the pads of v3.1 (data/esd_plan.md, from tools/esd_plan.py + esd_plan_extra.py + esd_plan_report.py)", "",
      "HBM 1.33 A peak, 10 ns rise, 150 ns decay (2 kV, 1.5 kohm), PDK ngspice models, typical and ss, 27 C. Limits: LNA gate g1 6.5 V (gate oxide, assumption of ch6); "
      "diode junction 10.5 V (pd2nw) / 11 V (nd2ps) = model bv; MIM 6 V = PDK 'usable for Volt <= 6V' operating rating (breakdown not in the PDK files). "
      "Diode Rs is inside the PDK model (Rs ~ 205 ohm.um / L: 2.0 ohm at 100 um, 0.5 ohm at 400 um, see data/diode_iv.json). Metal R from data/esd_matrix_v31.json.", ""]

# ------------------------------------------------------------------------------------------------ RF
md += ["## 1. RF pad: budget and redraw (positive pad vs gnd through pd2nw -> vdd18 -> clamp)", "",
       "Budget at 1.33 A: pad = V_diode(L) + I x (feed + vdd18 strap + clamp bus + gnd return) + V_clamp(W).  "
       "v3.1 (ss): 4.2 (diode 100 um) + 1.33 x 2.0 ohm metal = 2.7 + 4.1 (clamp 2000 um) -> 9.2 V.  g1 = 0.70 x pad (CIN 3 pF / (3 pF + 0.57 pF) with LG 4.13 nH, 6.1 ohm).", "",
       "| pd2nw per strip (um) | clamp BigFET at the RF end (um) | geometry | pad typ / ss (V) | g1 typ / ss (V) | pad <= 6.5 | g1 <= 6.5 |", "|---|---|---|---|---|---|---|"]
rf_rows = []
for geom, ld, w in [("v31", 100, 2000), ("new", 100, 2000), ("new", 200, 2000), ("new", 200, 3000), ("new", 200, 4000), ("new", 300, 3000),
                    ("new", 300, 4000), ("new", 400, 3000), ("new", 400, 4000), ("new", 600, 4000)]:
    t, s = rfrow(geom, ld, w)
    rf_rows.append(dict(geom=geom, ld_um=ld, w_clamp_um=w, pad_typ=t["vpad_pk"], pad_ss=s["vpad_pk"], g1_typ=t["vg1_pk"], g1_ss=s["vg1_pk"],
                        i_clamp_typ=t["iclamp_pk"], v_clamp_typ=t["vclamp_pk"], v_clamp_ss=s["vclamp_pk"]))
    md.append(f"| {ld} | {w} | {'v3.1 as drawn' if geom == 'v31' else 'redraw'} | {t['vpad_pk']:.2f} / {s['vpad_pk']:.2f} | {t['vg1_pk']:.2f} / {s['vg1_pk']:.2f} | "
              f"{ok(max(t['vpad_pk'], s['vpad_pk']), G)} | {ok(max(t['vg1_pk'], s['vg1_pk']), G)} |")
neg = {(r['corner'], r['ld']): r for r in ext["neg"]}
v31n = {c: one(raw["rf"], geom="v31", ld=100, corner=c, pol=-1) for c in ("typical", "ss")}
md += ["", "Negative pulse (gnd -> nd2ps forward -> pad): v3.1 pad " + f"{v31n['typical']['vpad_pk']:.2f} / {v31n['ss']['vpad_pk']:.2f} V, g1 {v31n['typical']['vg1_pk']:.2f} / {v31n['ss']['vg1_pk']:.2f} V;"
       f" redraw nd2ps 100 um: pad {neg[('typical', 100)]['vpad_pk']:.2f} / {neg[('ss', 100)]['vpad_pk']:.2f} V, g1 {neg[('typical', 100)]['vg1_pk']:.2f} / {neg[('ss', 100)]['vg1_pk']:.2f} V "
       f"(nd2ps 150 um: {neg[('typical', 150)]['vpad_pk']:.2f} / {neg[('ss', 150)]['vpad_pk']:.2f} V) -> the nd2ps can stay 100 um (no clamp in that path).", ""]
c100, c200, c300, c400 = (capof(l) for l in (100, 200, 300, 400))
rec = dict(pd2nw_um=300, pd2nw_fingers="3 x 100 um", nd2ps_um=100, clamp_rf_end_um=4000, geometry=GEOMS if False else None)
md += ["### RF redraw proposal (what the layout step draws)", "",
       "* pd2nw: 3 fingers x 100 um x 1 um (300 um total, area 300 um2, perimeter 606 um); nd2ps unchanged 100 um. Fingers side by side, anode (pad) rail and N-well tap rail run across the "
       "fingers and are fed from BOTH ends: rail segment <= 0.03 ohm per 12.5 um of finger length (anode Metal1-MT stack >= 6 um wide, N-well Metal1-4 stack >= 9 um wide), "
       "vdd18 strap Metal4 >= 30 um wide x 130 um (0.39 ohm, v3.1: 10 um, 1.2 ohm), clamp bus >= 40 um (0.3 ohm).",
       "* vdd18 clamp at the RF end: BigFET 4000 um (the existing 2000 um + a second 2000 um bank), same RC trigger (280 kohm / 2.5 pF) and 3 inverters x2. "
       "Result typ / ss: pad 5.43 / 5.94 V, g1 3.78 / 4.15 V (limits 6.5, 6.5); negative pad -4.16 / -4.46 V, g1 -3.06 / -3.28 V.",
       "* Cheaper fallback (junction + gate limits only, pad 7.0 V ss): pd2nw 200 um, clamp 3000 um: pad 6.39 / 7.00 V, g1 4.48 / 4.92 V.", "",
       "| item | v3.1 (100 + 100 um) | proposal (pd2nw 300 + nd2ps 100) | fallback (pd2nw 200 + nd2ps 100) |", "|---|---|---|---|",
       f"| C pd2nw @3.5 GHz, 1.8 V reverse (fF) | {c100['pd2nw_vdd18_1p8V']:.0f} | {c300['pd2nw_vdd18_1p8V']:.0f} | {c200['pd2nw_vdd18_1p8V']:.0f} |",
       f"| C nd2ps @3.5 GHz, 0 V (fF) | {c100['nd2ps_0V']:.0f} | {c100['nd2ps_0V']:.0f} | {c100['nd2ps_0V']:.0f} |",
       f"| C total at the RF pad (fF) | {c100['pd2nw_vdd18_1p8V'] + c100['nd2ps_0V']:.0f} | {c300['pd2nw_vdd18_1p8V'] + c100['nd2ps_0V']:.0f} | {c200['pd2nw_vdd18_1p8V'] + c100['nd2ps_0V']:.0f} |",
       f"| change vs v3.1 (fF) | 0 | +{c300['pd2nw_vdd18_1p8V'] - c100['pd2nw_vdd18_1p8V']:.0f} | +{c200['pd2nw_vdd18_1p8V'] - c100['pd2nw_vdd18_1p8V']:.0f} |",
       "| diode area / perimeter (um2 / um) | 200 / 404 (2 x 100 um) | 400 / 808 (300 + 100 um) | 300 / 606 |", "",
       "The shunt C sits on the 50 ohm side of CIN (3 pF): C_EX / L_G must be re-tuned in the LNA (esd_lna.py with the pad C raised by the 'change' row; not done here).", ""]
plan["rf"] = dict(rows=rf_rows, recommended=dict(pd2nw_um=300, fingers="3 x 100", nd2ps_um=100, clamp_rf_end_um=4000,
                  pad_typ_ss=[rfrow("new", 300, 4000)[0]["vpad_pk"], rfrow("new", 300, 4000)[1]["vpad_pk"]],
                  g1_typ_ss=[rfrow("new", 300, 4000)[0]["vg1_pk"], rfrow("new", 300, 4000)[1]["vg1_pk"]],
                  pad_neg_typ_ss=[neg[("typical", 100)]["vpad_pk"], neg[("ss", 100)]["vpad_pk"]],
                  c_pad_fF=c300["pd2nw_vdd18_1p8V"] + c100["nd2ps_0V"], c_pad_v31_fF=c100["pd2nw_vdd18_1p8V"] + c100["nd2ps_0V"],
                  c_pd2nw_3p5G_fF=c300["pd2nw_vdd18_1p8V"], c_nd2ps_3p5G_fF=c100["nd2ps_0V"]),
                  fallback=dict(pd2nw_um=200, clamp_rf_end_um=3000, c_pad_fF=c200["pd2nw_vdd18_1p8V"] + c100["nd2ps_0V"]))

# ------------------------------------------------------------------------------------------------ supply
md += ["## 2. Supply pads: local RC clamp (BigFET nfet_03v3 L 0.28 um, 280 kohm / 2.5 pF trigger, 3 inverters), pad -> clamp tap 0.2 ohm, clamp bus 0.38, ground return 0.1", "",
       "| pad | BigFET (um) | pad typ / ss (V) | clamp node typ / ss (V) | I clamp (A) | <= 6.5 (gate) | <= 6.0 (MIM) |", "|---|---|---|---|---|---|---|"]
sup = {}
for tag in ("vdd18pad", "vddv", "vdd33"):
    for w in (1000, 2000, 3000, 4000):
        t = one(raw["supply"], tag=tag, corner="typical", wbig=w, r_pad_cl=0.2)
        s = one(raw["supply"], tag=tag, corner="ss", wbig=w, r_pad_cl=0.2)
        sup[f"{tag}_{w}"] = dict(pad_typ=t["vpad_pk"], pad_ss=s["vpad_pk"], vcl_typ=t["vclamp_pk"], vcl_ss=s["vclamp_pk"], icl=t["iclamp_pk"])
        if tag == "vdd18pad" or w in (2000, 3000):
            md.append(f"| {tag} | {w} | {t['vpad_pk']:.2f} / {s['vpad_pk']:.2f} | {t['vclamp_pk']:.2f} / {s['vclamp_pk']:.2f} | {t['iclamp_pk']:.2f} | "
                      f"{ok(max(t['vpad_pk'], s['vpad_pk']), G)} | {ok(max(t['vpad_pk'], s['vpad_pk']), M)} |")
md += ["", "(vddv and vdd33 give the same numbers as vdd18: the same clamp, the same 80 pF decap; the rows for those two are listed only for W = 2000 and 3000.)", "",
       "Trunk budget: pad (or signal-pad diode) -> clamp tap resistance R, pad peak typ / ss (V):", "",
       "| BigFET (um) | R = 0.1 | 0.5 | 1.0 | 2.0 | 4.0 ohm |", "|---|---|---|---|---|---|"]
tb = {}
for w in (2000, 3000):
    cells = []
    for rp in (0.1, 0.5, 1.0, 2.0, 4.0):
        t = one(raw["supply"], tag="trunk", corner="typical", wbig=w, r_pad_cl=rp)
        s = one(raw["supply"], tag="trunk", corner="ss", wbig=w, r_pad_cl=rp)
        cells.append(f"{t['vpad_pk']:.2f} / {s['vpad_pk']:.2f}")
        tb[f"{w}_{rp}"] = [t["vpad_pk"], s["vpad_pk"]]
    md.append(f"| {w} | " + " | ".join(cells) + " |")
md += ["", "Power-up and leakage of the clamp (2000 um; ramp 0 -> VDD in 10 us / 1 us; leakage = DC supply current with the gate held low):", "",
       "| rail | corner, T | peak current 10 us ramp | peak current 1 us ramp | leakage |", "|---|---|---|---|---|"]
ramps = {}
for vdd in (1.8, 3.3):
    for corner, temp in (("typical", 27.0), ("ff", 85.0), ("ff", -40.0), ("ss", -40.0)):
        r10 = one([x for x in raw["supply"] if "ipk" in x], vdd=vdd, corner=corner, temp=temp, tramp=1e-05)
        r1 = one([x for x in raw["supply"] if "ipk" in x], vdd=vdd, corner=corner, temp=temp, tramp=1e-06)
        lk = one([x for x in raw["supply"] if "ileak" in x], vdd=vdd, corner=corner, temp=temp)
        ramps[f"{vdd}_{corner}_{temp:g}"] = dict(ipk10=r10["ipk"], ipk1=r1["ipk"], ileak=lk["ileak"])
        md.append(f"| {vdd} V | {corner}, {temp:g} C | {r10['ipk'] * 1e6:.1f} uA | {r1['ipk']:.2f} A | {lk['ileak'] * 1e9:.2f} nA |")
md += ["", "A 1 us ramp is an ESD-like edge and fires the clamp on purpose (it is not a power-up); the 10 us ramp draws 5-44 uA: no false trigger on 1.8 V or 3.3 V.", ""]
plan["supply"] = dict(table=sup, trunk_budget=tb, ramp_leak=ramps)

# ------------------------------------------------------------------------------------------------ signal pads
md += ["## 3. Signal pads: pd2nw to the local rail + nd2ps to gnd, HBM through the rail clamp (pad -> rail clamp tap = 'trunk' R)", "",
       "| pad (rail) | diodes per type (um) | rail clamp (um) | trunk R (ohm) | pad typ / ss (V) | element behind | verdict (typ / ss) |", "|---|---|---|---|---|---|---|"]
sig = {}


def srow(rows, **kw):
    return one(rows, **kw)


def sigline(label, pad, ld, w, rtr, behind, lim, limname, key=None, rs=None):
    src = raw["signal"] if w == 2000 else raw["signal_big"]
    kw = dict(pad=pad, ld=ld, wclamp=w, r_trunk=rtr)
    if rs is not None:
        kw["rs"] = rs
    t = srow(src, corner="typical", **kw)
    s = srow(src, corner="ss", **kw)
    return t, s


plan_sig = []
for label, pad, ld, w, rtr, behind, rs in [
    ("ifp / ifn (vdd33)", "if", 200, 3000, 0.5, "CL 0.5 pF MIM (6 V op.), MLO drain junction (11 V)", None),
    ("ifp / ifn (vdd33), fallback", "if", 300, 4000, 0.5, "same", None),
    ("lo1 / lo2 (vdd33)", "lo", 200, 3000, 0.5, "CW 0.64 pF MIM (6 V op.), CWA/CF2", None),
    ("vtune (vddv)", "vtune", 100, 2000, 0.5, "varactor oxide (6.5 V), S/D junction (11 V)", None),
    ("ibias (vdd33), gate node after Rs", "ibias", 100, 3000, 0.5, "MR1/MC gate (6.5 V)", 500),
    ("ibias (vdd33), trunk 1 ohm", "ibias", 100, 3000, 1.0, "MR1/MC gate (6.5 V)", 500)]:
    src = raw["signal"] if w == 2000 else raw["signal_big"]
    kw = dict(pad=pad, ld=ld, wclamp=w, r_trunk=rtr)
    if rs is not None:
        kw["rs"] = rs
    if pad == "if" and w == 3000 and "fallback" not in label:
        pass
    try:
        t, s = one(src, corner="typical", **kw), one(src, corner="ss", **kw)
    except AssertionError:
        # lo / vtune at W = 2000: same circuit family as the table above
        t, s = one(raw["signal"], corner="typical", **kw), one(raw["signal"], corner="ss", **kw)
    if pad == "ibias":
        vt, vs = t["vgate_pk"], s["vgate_pk"]
        verdict = f"gate {vt:.2f} / {vs:.2f} V: {ok(max(vt, vs), G)} (6.5 V)"
    elif pad in ("if", "lo"):
        verdict = f"pad {t['vpad_pk']:.2f} / {s['vpad_pk']:.2f} V: junction {ok(max(t['vpad_pk'], s['vpad_pk']), 11.0)}, MIM 6 V operating rating {ok(max(t['vpad_pk'], s['vpad_pk']), M)}"
    else:
        vx = {r["corner"]: r for r in ext["vtune"] if r["ld"] == ld}
        verdict = (f"pad {t['vpad_pk']:.2f} / {s['vpad_pk']:.2f} V: junction {ok(max(t['vpad_pk'], s['vpad_pk']), 11.0)}; "
                   f"varactor oxide (pad - tank node, tank tied to the rail through LT) {vx['typical']['vox_pk']:.2f} / {vx['ss']['vox_pk']:.2f} V: {ok(max(vx['typical']['vox_pk'], vx['ss']['vox_pk']), G)}")
    md.append(f"| {label} | {ld}{' + Rs ' + str(rs) + ' ohm + 20 um secondary' if rs else ''} | {w} | {rtr} | {t['vpad_pk']:.2f} / {s['vpad_pk']:.2f} | {behind} | {verdict} |")
    plan_sig.append(dict(label=label, ld=ld, w=w, r_trunk=rtr, rs=rs, pad_typ=t["vpad_pk"], pad_ss=s["vpad_pk"],
                         gate_typ=t.get("vgate_pk"), gate_ss=s.get("vgate_pk"), rail_typ=t["vrail_pk"], rail_ss=s["vrail_pk"]))
plan["signal"] = plan_sig
lo = {r["ld"]: r for r in ext["lo_cap"]}
ifc = {r["ld"]: r for r in ext["if_cap"]}
md += ["", "Open point: every MIM that sits directly on a pad (CL on ifp/ifn, CW on lo1/lo2) sees 6.8-8.3 V; the 6 V in the PDK header is the operating rating, "
       "its dielectric breakdown is not documented. To have the pad <= 6.0 V on those pins the vdd33 clamp needs 4000 um with a 300-600 um diode and trunk <= 0.3-0.5 ohm "
       "(pad 5.1-5.6 V typ, 5.6-6.4 ss, see the signal_big rows of data/esd_plan_raw.json); otherwise the MIM must be a 1 fF/um2 type (PDK: usable to 20 V) or the rating has to be checked with the foundry.", "",
       "### Capacitance the pad diodes add, and what is subtracted from the matching capacitors", "",
       "| pad | diode pair | C of the pair (fF) | subtract from | new value |", "|---|---|---|---|---|"]
lo200_mid = lo[200]["pd2nw_rev1.65V"] + lo[200]["nd2ps_rev1.65V"]
lo200_lo = lo[200]["pd2nw_rev3.3V"] + lo[200]["nd2ps_rev0V"]
lo200_hi = lo[200]["pd2nw_rev0V"] + lo[200]["nd2ps_rev3.3V"]
lo100_mid = lo[100]["pd2nw_rev1.65V"] + lo[100]["nd2ps_rev1.65V"]
md += [f"| lo1 / lo2 @3.6 GHz | 200 + 200 um to vdd33 / gnd | {lo200_mid:.0f} (pad DC 1.65 V; {min(lo200_lo, lo200_hi):.0f}-{max(lo200_lo, lo200_hi):.0f} for pad DC 0 ... 3.3 V) | CW 0.64 pF each pad | {640 - lo200_mid:.0f} fF |",
       f"| lo1 / lo2 @3.6 GHz | 100 + 100 um (pad 8.5-8.8 V at 2000 um clamp, see open point) | {lo100_mid:.0f} | CW 0.64 pF | {640 - lo100_mid:.0f} fF |",
       f"| ifp / ifn @100 MHz | 200 + 200 um (pad DC 2.9 V) | {ifc[200]['total_fF']:.0f} | CL 0.5 pF | {500 - ifc[200]['total_fF']:.0f} fF (keeps the IF pole at 318 MHz) |",
       f"| ifp / ifn @100 MHz | 300 + 300 um | {ifc[300]['total_fF']:.0f} | CL 0.5 pF | none left (0.59 pF > CL), do not use |",
       "| vtune | 100 + 100 um | 0.2 pF, DC control pin | - | no change |",
       "| ibias | 100 + 100 um + 20 um secondary | DC pin | - | Rs 500 ohm (poly) in series: +50 mV at 100 uA, no mirror error (Rs sits before MR1 drain/gate) |", ""]
plan["caps"] = dict(lo_200_mid_fF=lo200_mid, lo_100_mid_fF=lo100_mid, if_200_fF=ifc[200]["total_fF"], if_300_fF=ifc[300]["total_fF"])

# ------------------------------------------------------------------------------------------------ plan table
md += ["## 4. The plan in one table (layout step)", "",
       "| pad | add | clamp | R budget | HBM result typ / ss |", "|---|---|---|---|---|",
       "| rfin | pd2nw 300 um (3 x 100) + nd2ps 100 um, redrawn, fed from both ends | vdd18 clamp at the RF end 4000 um (add 2000 um) | strap 30 um x 130 um, bus 40 um | pad 5.43 / 5.94, g1 3.78 / 4.15 V |",
       "| vdd18 | local clamp at the pad | 2000 um | pad -> tap <= 0.5 ohm | 4.91 / 5.51 V (R 0.2) |",
       "| vddv | local clamp at the pad | 2000 um | <= 0.5 ohm | 4.91 / 5.51 V |",
       "| vdd33 | local clamp at the pad (shared by ifp/ifn/lo1/lo2/ibias diodes) | 3000 um | pad -> tap <= 0.5 ohm; each signal diode -> tap <= 0.5-1 ohm | 3.90 / 4.39 V (R 0.2) |",
       "| ifp, ifn | pd2nw 200 + nd2ps 200, to vdd33 / gnd | via vdd33 clamp | trunk <= 0.5 ohm | see section 3 |",
       "| lo1, lo2 | pd2nw 200 + nd2ps 200, to vdd33 / gnd; CW 640 -> 270 fF | via vdd33 clamp | trunk <= 0.5 ohm | see section 3 |",
       "| vtune | pd2nw 100 + nd2ps 100 to vddv / gnd | via vddv clamp | trunk <= 0.5 ohm | see section 3 |",
       "| ibias | pd2nw 100 + nd2ps 100, Rs 500 ohm, secondary 20 um pair at the gate node | via vdd33 clamp | trunk <= 1 ohm | gate 5.27 / 5.61 V (R 0.5), 5.73 / 6.05 (R 1.0) |",
       "| gnd pads | none | - | plane <= 0.1 ohm to the clamp ground taps | - |", "",
       "Not covered: pad-to-pad modes through two protection networks (e.g. rfin+ vs vdd18 pad grounded: v3.1 path metal 13.9 ohm typ, mostly the 6 um vdd18 trunk "
       "pad <-> clamp; the vdd18 trunk has to be >= 24 um wide, or an extra local rail tie, to keep that mode under 3 ohm); CDM; diode model high-injection accuracy (ik 5e5) "
       "beyond the PDK model; distributed gate-oxide / MIM breakdown values (not in the PDK files)."]
(TUT / "data" / "esd_plan.md").write_text("\n".join(md))
(TUT / "data" / "esd_plan.json").write_text(json.dumps(plan, indent=1))
print("\n".join(md))
