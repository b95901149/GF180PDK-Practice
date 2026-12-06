# ESD plan for the pads of v3.1 (data/esd_plan.md, from tools/esd_plan.py + esd_plan_extra.py + esd_plan_report.py)

HBM 1.33 A peak, 10 ns rise, 150 ns decay (2 kV, 1.5 kohm), PDK ngspice models, typical and ss, 27 C. Limits: LNA gate g1 6.5 V (gate oxide, assumption of ch6); diode junction 10.5 V (pd2nw) / 11 V (nd2ps) = model bv; MIM 6 V = PDK 'usable for Volt <= 6V' operating rating (breakdown not in the PDK files). Diode Rs is inside the PDK model (Rs ~ 205 ohm.um / L: 2.0 ohm at 100 um, 0.5 ohm at 400 um, see data/diode_iv.json). Metal R from data/esd_matrix_v31.json.

## 1. RF pad: budget and redraw (positive pad vs gnd through pd2nw -> vdd18 -> clamp)

Budget at 1.33 A: pad = V_diode(L) + I x (feed + vdd18 strap + clamp bus + gnd return) + V_clamp(W).  v3.1 (ss): 4.2 (diode 100 um) + 1.33 x 2.0 ohm metal = 2.7 + 4.1 (clamp 2000 um) -> 9.2 V.  g1 = 0.70 x pad (CIN 3 pF / (3 pF + 0.57 pF) with LG 4.13 nH, 6.1 ohm).

| pd2nw per strip (um) | clamp BigFET at the RF end (um) | geometry | pad typ / ss (V) | g1 typ / ss (V) | pad <= 6.5 | g1 <= 6.5 |
|---|---|---|---|---|---|---|
| 100 | 2000 | v3.1 as drawn | 8.88 / 9.20 | 6.19 / 6.37 | FAIL | pass |
| 100 | 2000 | redraw | 8.28 / 8.65 | 5.83 / 6.05 | FAIL | pass |
| 200 | 2000 | redraw | 7.35 / 7.86 | 5.17 / 5.53 | FAIL | pass |
| 200 | 3000 | redraw | 6.39 / 7.00 | 4.48 / 4.92 | FAIL | pass |
| 200 | 4000 | redraw | 5.89 / 6.45 | 4.12 / 4.52 | pass | pass |
| 300 | 3000 | redraw | 5.92 / 6.50 | 4.14 / 4.55 | pass | pass |
| 300 | 4000 | redraw | 5.43 / 5.94 | 3.78 / 4.15 | pass | pass |
| 400 | 3000 | redraw | 5.69 / 6.24 | 3.97 / 4.37 | pass | pass |
| 400 | 4000 | redraw | 5.19 / 5.68 | 3.61 / 3.96 | pass | pass |
| 600 | 4000 | redraw | 4.95 / 5.42 | 3.44 / 3.77 | pass | pass |

Negative pulse (gnd -> nd2ps forward -> pad): v3.1 pad -5.26 / -5.71 V, g1 -3.87 / -4.20 V; redraw nd2ps 100 um: pad -4.16 / -4.46 V, g1 -3.06 / -3.28 V (nd2ps 150 um: -3.25 / -3.47 V) -> the nd2ps can stay 100 um (no clamp in that path).

### RF redraw proposal (what the layout step draws)

* pd2nw: 3 fingers x 100 um x 1 um (300 um total, area 300 um2, perimeter 606 um); nd2ps unchanged 100 um. Fingers side by side, anode (pad) rail and N-well tap rail run across the fingers and are fed from BOTH ends: rail segment <= 0.03 ohm per 12.5 um of finger length (anode Metal1-MT stack >= 6 um wide, N-well Metal1-4 stack >= 9 um wide), vdd18 strap Metal4 >= 30 um wide x 130 um (0.39 ohm, v3.1: 10 um, 1.2 ohm), clamp bus >= 40 um (0.3 ohm).
* vdd18 clamp at the RF end: BigFET 4000 um (the existing 2000 um + a second 2000 um bank), same RC trigger (280 kohm / 2.5 pF) and 3 inverters x2. Result typ / ss: pad 5.43 / 5.94 V, g1 3.78 / 4.15 V (limits 6.5, 6.5); negative pad -4.16 / -4.46 V, g1 -3.06 / -3.28 V.
* Cheaper fallback (junction + gate limits only, pad 7.0 V ss): pd2nw 200 um, clamp 3000 um: pad 6.39 / 7.00 V, g1 4.48 / 4.92 V.

| item | v3.1 (100 + 100 um) | proposal (pd2nw 300 + nd2ps 100) | fallback (pd2nw 200 + nd2ps 100) |
|---|---|---|---|
| C pd2nw @3.5 GHz, 1.8 V reverse (fF) | 91 | 274 | 183 |
| C nd2ps @3.5 GHz, 0 V (fF) | 128 | 128 | 128 |
| C total at the RF pad (fF) | 220 | 402 | 311 |
| change vs v3.1 (fF) | 0 | +182 | +91 |
| diode area / perimeter (um2 / um) | 200 / 404 (2 x 100 um) | 400 / 808 (300 + 100 um) | 300 / 606 |

The shunt C sits on the 50 ohm side of CIN (3 pF): C_EX / L_G must be re-tuned in the LNA (esd_lna.py with the pad C raised by the 'change' row; not done here).

## 2. Supply pads: local RC clamp (BigFET nfet_03v3 L 0.28 um, 280 kohm / 2.5 pF trigger, 3 inverters), pad -> clamp tap 0.2 ohm, clamp bus 0.38, ground return 0.1

| pad | BigFET (um) | pad typ / ss (V) | clamp node typ / ss (V) | I clamp (A) | <= 6.5 (gate) | <= 6.0 (MIM) |
|---|---|---|---|---|---|---|
| vdd18pad | 1000 | 7.35 / 7.77 | 6.58 / 6.89 | 1.32 | FAIL | FAIL |
| vdd18pad | 2000 | 4.91 / 5.51 | 4.14 / 4.64 | 1.32 | pass | pass |
| vdd18pad | 3000 | 3.90 / 4.39 | 3.13 / 3.52 | 1.33 | pass | pass |
| vdd18pad | 4000 | 3.39 / 3.82 | 2.62 / 2.95 | 1.33 | pass | pass |
| vddv | 2000 | 4.91 / 5.51 | 4.14 / 4.64 | 1.32 | pass | pass |
| vddv | 3000 | 3.90 / 4.39 | 3.13 / 3.52 | 1.33 | pass | pass |
| vdd33 | 2000 | 4.91 / 5.51 | 4.14 / 4.64 | 1.32 | pass | pass |
| vdd33 | 3000 | 3.90 / 4.39 | 3.13 / 3.52 | 1.33 | pass | pass |

(vddv and vdd33 give the same numbers as vdd18: the same clamp, the same 80 pF decap; the rows for those two are listed only for W = 2000 and 3000.)

Trunk budget: pad (or signal-pad diode) -> clamp tap resistance R, pad peak typ / ss (V):

| BigFET (um) | R = 0.1 | 0.5 | 1.0 | 2.0 | 4.0 ohm |
|---|---|---|---|---|---|
| 2000 | 4.78 / 5.36 | 5.31 / 5.96 | 5.97 / 6.71 | 7.29 / 8.21 | 9.94 / 11.22 |
| 3000 | 3.76 / 4.24 | 4.29 / 4.84 | 4.96 / 5.59 | 6.28 / 7.09 | 8.94 / 10.10 |

Power-up and leakage of the clamp (2000 um; ramp 0 -> VDD in 10 us / 1 us; leakage = DC supply current with the gate held low):

| rail | corner, T | peak current 10 us ramp | peak current 1 us ramp | leakage |
|---|---|---|---|---|
| 1.8 V | typical, 27 C | 5.7 uA | 0.37 A | 0.90 nA |
| 1.8 V | ff, 85 C | 2.1 uA | 0.18 A | 275.79 nA |
| 1.8 V | ff, -40 C | 5.9 uA | 0.35 A | 0.40 nA |
| 1.8 V | ss, -40 C | 18.1 uA | 0.32 A | 0.38 nA |
| 3.3 V | typical, 27 C | 16.9 uA | 1.02 A | 2.53 nA |
| 3.3 V | ff, 85 C | 5.2 uA | 0.61 A | 906.54 nA |
| 3.3 V | ff, -40 C | 21.2 uA | 1.01 A | 0.86 nA |
| 3.3 V | ss, -40 C | 44.3 uA | 0.96 A | 0.71 nA |

A 1 us ramp is an ESD-like edge and fires the clamp on purpose (it is not a power-up); the 10 us ramp draws 5-44 uA: no false trigger on 1.8 V or 3.3 V.

## 3. Signal pads: pd2nw to the local rail + nd2ps to gnd, HBM through the rail clamp (pad -> rail clamp tap = 'trunk' R)

| pad (rail) | diodes per type (um) | rail clamp (um) | trunk R (ohm) | pad typ / ss (V) | element behind | verdict (typ / ss) |
|---|---|---|---|---|---|---|
| ifp / ifn (vdd33) | 200 | 3000 | 0.5 | 6.81 / 7.43 | CL 0.5 pF MIM (6 V op.), MLO drain junction (11 V) | pad 6.81 / 7.43 V: junction pass, MIM 6 V operating rating FAIL |
| ifp / ifn (vdd33), fallback | 300 | 4000 | 0.5 | 5.85 / 6.42 | same | pad 5.85 / 6.42 V: junction pass, MIM 6 V operating rating FAIL |
| lo1 / lo2 (vdd33) | 200 | 3000 | 0.5 | 6.81 / 7.44 | CW 0.64 pF MIM (6 V op.), CWA/CF2 | pad 6.81 / 7.44 V: junction pass, MIM 6 V operating rating FAIL |
| vtune (vddv) | 100 | 2000 | 0.5 | 8.46 / 8.81 | varactor oxide (6.5 V), S/D junction (11 V) | pad 8.46 / 8.81 V: junction pass; varactor oxide (pad - tank node, tank tied to the rail through LT) 3.61 / 3.66 V: pass |
| ibias (vdd33), gate node after Rs | 100 + Rs 500 ohm + 20 um secondary | 3000 | 0.5 | 7.98 / 8.40 | MR1/MC gate (6.5 V) | gate 5.27 / 5.61 V: pass (6.5 V) |
| ibias (vdd33), trunk 1 ohm | 100 + Rs 500 ohm + 20 um secondary | 3000 | 1.0 | 8.32 / 8.68 | MR1/MC gate (6.5 V) | gate 5.73 / 6.05 V: pass (6.5 V) |

Open point: every MIM that sits directly on a pad (CL on ifp/ifn, CW on lo1/lo2) sees 6.8-8.3 V; the 6 V in the PDK header is the operating rating, its dielectric breakdown is not documented. To have the pad <= 6.0 V on those pins the vdd33 clamp needs 4000 um with a 300-600 um diode and trunk <= 0.3-0.5 ohm (pad 5.1-5.6 V typ, 5.6-6.4 ss, see the signal_big rows of data/esd_plan_raw.json); otherwise the MIM must be a 1 fF/um2 type (PDK: usable to 20 V) or the rating has to be checked with the foundry.

### Capacitance the pad diodes add, and what is subtracted from the matching capacitors

| pad | diode pair | C of the pair (fF) | subtract from | new value |
|---|---|---|---|---|
| lo1 / lo2 @3.6 GHz | 200 + 200 um to vdd33 / gnd | 373 (pad DC 1.65 V; 414-420 for pad DC 0 ... 3.3 V) | CW 0.64 pF each pad | 267 fF |
| lo1 / lo2 @3.6 GHz | 100 + 100 um (pad 8.5-8.8 V at 2000 um clamp, see open point) | 187 | CW 0.64 pF | 453 fF |
| ifp / ifn @100 MHz | 200 + 200 um (pad DC 2.9 V) | 391 | CL 0.5 pF | 109 fF (keeps the IF pole at 318 MHz) |
| ifp / ifn @100 MHz | 300 + 300 um | 587 | CL 0.5 pF | none left (0.59 pF > CL), do not use |
| vtune | 100 + 100 um | 0.2 pF, DC control pin | - | no change |
| ibias | 100 + 100 um + 20 um secondary | DC pin | - | Rs 500 ohm (poly) in series: +50 mV at 100 uA, no mirror error (Rs sits before MR1 drain/gate) |

## 4. The plan in one table (layout step)

| pad | add | clamp | R budget | HBM result typ / ss |
|---|---|---|---|---|
| rfin | pd2nw 300 um (3 x 100) + nd2ps 100 um, redrawn, fed from both ends | vdd18 clamp at the RF end 4000 um (add 2000 um) | strap 30 um x 130 um, bus 40 um | pad 5.43 / 5.94, g1 3.78 / 4.15 V |
| vdd18 | local clamp at the pad | 2000 um | pad -> tap <= 0.5 ohm | 4.91 / 5.51 V (R 0.2) |
| vddv | local clamp at the pad | 2000 um | <= 0.5 ohm | 4.91 / 5.51 V |
| vdd33 | local clamp at the pad (shared by ifp/ifn/lo1/lo2/ibias diodes) | 3000 um | pad -> tap <= 0.5 ohm; each signal diode -> tap <= 0.5-1 ohm | 3.90 / 4.39 V (R 0.2) |
| ifp, ifn | pd2nw 200 + nd2ps 200, to vdd33 / gnd | via vdd33 clamp | trunk <= 0.5 ohm | see section 3 |
| lo1, lo2 | pd2nw 200 + nd2ps 200, to vdd33 / gnd; CW 640 -> 270 fF | via vdd33 clamp | trunk <= 0.5 ohm | see section 3 |
| vtune | pd2nw 100 + nd2ps 100 to vddv / gnd | via vddv clamp | trunk <= 0.5 ohm | see section 3 |
| ibias | pd2nw 100 + nd2ps 100, Rs 500 ohm, secondary 20 um pair at the gate node | via vdd33 clamp | trunk <= 1 ohm | gate 5.27 / 5.61 V (R 0.5), 5.73 / 6.05 (R 1.0) |
| gnd pads | none | - | plane <= 0.1 ohm to the clamp ground taps | - |

Not covered: pad-to-pad modes through two protection networks (e.g. rfin+ vs vdd18 pad grounded: v3.1 path metal 13.9 ohm typ, mostly the 6 um vdd18 trunk pad <-> clamp; the vdd18 trunk has to be >= 24 um wide, or an extra local rail tie, to keep that mode under 3 ohm); CDM; diode model high-injection accuracy (ik 5e5) beyond the PDK model; distributed gate-oxide / MIM breakdown values (not in the PDK files).