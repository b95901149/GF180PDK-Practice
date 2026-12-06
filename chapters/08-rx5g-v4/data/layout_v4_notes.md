# RX-5G v4 layout: phase 2 notes (floorplan and layout)

Generator: `tools/layout_v4/layout_v4.py` (extends the ch7 `layout_top_v31.py`; v3.1 blocks are redrawn through
`lay_lib.group_begin / group_end` and moved, mirrored or rotated into the v4 floorplan, with net rename maps for the
copies). Build: `tools/layout_v4/build_v4.sh`; full check: `tools/layout_v4/verify_v4.sh`
(build, LVS, collect, keep-out, main DRC). GDS: `gds/rx5g_top_v4.gds`.

## Status (every number from the cited file)

| check | result | file |
|---|---|---|
| LVS against the v4 schematic (GF180 deck, 5LM / 11K / MIM-A, poly 1k) | Netlists match; 214 matched, 0 not matched (dummy fingers counted into logs/lvs_v4/dummies.json) | logs/lvs_v4/rx5g_top_v4.log, report.txt |
| PDK main DRC (gf180mcu.drc, feol+beol+conn, offgrid; MSLOT included) | 660 rules checked, 0 violations (DRC CLEAN), MSLOT.1 included | logs/chip_drc_v4_main.log / .lyrdb |
| pad keep-out (20 um from every PAD opening: own net + its ESD block only) | 20 pads, 0 violations (self-test with a 60 um zone reports 26432: logs/keepout_v4_selftest60.txt) | logs/keepout_v4.txt (tools/layout_v4/keepout_check.py) |
| label check (each label name on one net, no net with two names) | 1230 labels, 101 nets, 101 names, no shorts, no opens | logs/labels_v4.log / .json |
| k matrix v4 | computed | data/k_matrix_v4.json, data/k_geom_v4.json, img/k_matrix_v4.png, logs/kextract_v4.log |

## Area

Die 1900 x 1700 um = 3.23 mm2; v3.1 1460 x 1365 um = 1.99 mm2 (data/area_v31.json in the ch7 tree):
+62 %. Seal-ring room 40 um from the die edge to the pad metal on all four sides; pad centres 80 um from the edge.
Block boxes: data/area_v4.json; annotated plan: img/l_floorplan_v4.png; full layout: img/l_chip_v4.png.

## Floorplan decisions

* One pad ring, 20 pads, 80 um metal / 72 um opening. Left: gnd_rf1, rfin, gnd_rf2 (GSG), vdd18. Bottom: gnd_b1,
  ibias, ifp, ifn, q_ifp, q_ifn, vdd33, gnd_lo_a, lo1, gnd_lo_b, lo2, gnd_lo_c. Top: gnd_t1, vddv, gnd_t2, vtune.
* LNA / bias / mixer I keep the v3.1 frame (shift (90, 300)); mixer Q is the mirror of mixer I about the I/Q axis
  y = 770 (lnaout trunk T on the axis, equal branches). I and Q buffers mirror about the same axis at x 1250,
  isobuf and RC-CR between them, vcmiq divider + 20 pF beside isobuf, biasq near the bottom band.
* VCO, LO buffer, LPF and Wilkinson move together by (460, 440) to the right-hand side; this separates LS from LT
  (LS-LT1 centre distance 615 um). LT and the LPF / Wilkinson keep their v3.1 relative placement (see deviations).
* vdd33 bus: Metal2-4 via-filled stack, 40 um, along the bottom band (no MSLOT); IF and LO leads on MetalTop.
* Ground: Metal1 plane as a mesh (20 um holes at 28 um pitch, 8 um strips), solid over every Via1 / contact and
  every ground pad; IND_MK kept (no fill inside the inductor markers).

## ESD as drawn (data/esd_plan.md section 4)

| item | plan | drawn |
|---|---|---|
| rfin | pd2nw 3 x 100 um, both ends, anode stack >= 6 um, cathode stack >= 9 um; nd2ps 100 um | pd2nw 3 x 100 um, MetalTop anode plate 40 um wide fed at both ends; cathode Metal4 rails 9 um at both ends; nd2ps 100 um |
| RF-end clamp | 2000 + 2000 um, bus >= 40 um, vdd18 strap >= 30 um | Clamp RF1 + Clamp RF2 (2 x 2000 um, mirrored about rfin); vdd18 spine 36 um of Metal4 as 8 + 28 um straps with a 4 um slot (MSLOT) |
| vdd18 local | 2000 um at the pad | not separate: Clamp RF1 (box y 1210-1495, area_v4.json) sits 45 um below the vdd18 pad and serves as its local clamp (deviation) |
| vddv local | 2000 um | 2000 um (Clamp vddv) next to the vddv pad |
| vdd33 local | 3000 um | 2 x 2000 um = 4000 um (Clamp vdd33 a/b) on the vdd33 bus (deviation, larger) |
| ifp, ifn, q_ifp, q_ifn, lo1, lo2 | pd2nw 200 + nd2ps 200 um | 2 x 100 um strips per type at each pad |
| vtune | 100 + 100 um to vddv / gnd | 100 + 100 um |
| ibias | 100 um pair + Rs 500 ohm + 20 um secondary pair | as planned (Rs is a 500 ohm poly resistor in the pad lead) |
| C_EX / L_G retune for the +182 fF at rfin | required, values not in esd_plan | not done: phase 5 |

Design values in the layout copy follow esd_plan section 3: CW 0.267 pF (lo1/lo2 shunt), CWA 1.28 pF (Wilkinson
centre, was 2 x CW), CL 0.109 pF (IF load).

## Inductor coupling, v3.1 -> v4 (data/k_matrix_v31.json, data/k_matrix_v4.json)

| pair | k v3.1 | k v4 |
|---|---|---|
| LS-LT1 | +0.0444 | +0.0095 |
| LWB-LWC | +0.0379 | +0.0379 |
| LWB-LF | +0.0247 | +0.0247 |
| LD-LG | +0.0182 | +0.0182 |
| LF-LWC | -0.0151 | -0.0151 |
| LT1-LT2 | -0.0133 | -0.0133 |
| LT2-LWC | +0.0073 | +0.0073 |
| LT1-LWB | +0.0059 | +0.0059 |

The largest v3.1 coupling (LS-LT1, main cause of the RF-pad LO leakage in phase 1b) drops 4.7x. Pairs inside a
group that moved as one piece keep their v3.1 values. LT1 is left of LT2 and LWB left of LWC (pure translation).

## Deviations from the plan / esd_plan

1. Die 3.23 mm2 instead of v3.1 2.0 mm2 (I/Q chain, second mixer, two more pads, clamps, pad keep-out ring).
2. vdd33 clamp 4000 um (2 x 2000) instead of 3000 um (reuses the 2000 um cell; esd_plan's open point asks for 4000 um
   to bring the MIM-on-pad pins towards 6 V).
3. No separate vdd18 local clamp: Clamp RF1 (2000 um) is 45 um from the vdd18 pad and doubles as its local clamp; the
   vdd18 total is 4000 um instead of 4000 + 2000 um.
4. LT to LPF / Wilkinson spacing unchanged (k <= 0.0073, LT2-LWC); the lo1 / lo2 imbalance cause from phase 1b is
   not reduced by this floorplan. Fix options: rotate / move the LPF-Wilkinson pair further from LT, or a ground
   ring; evaluate in phase 5 with the k matrix.
5. vdd18 spine (strap + clamp bus) drawn as 8 + 28 um Metal4 straps with a 4 um slot: 36 um of metal; the strap meets >= 30 um, the clamp bus is 36 um instead of >= 40 um (MSLOT.1 limits via-less metal to 30 um; a wider bus needs more slotted fingers or a Metal3-4 via-filled stack, phase 4).
6. Signal-pad diodes: 200 um per type as 2 x 100 um strips.
7. C_EX / L_G not retuned (phase 5).

## Open items for phase 4 / 5

* Density fill (Metal1-5, Poly2) with IND_MK exclusion; MetalTop density and PL.8 (see data/drc_deck_findings.md).
* Extraction of the ESD trunk resistances (pad -> clamp tap, signal diode -> tap) against the esd_plan budgets
  (0.5 / 1 ohm) and the vdd18 pad-to-pad trunk (>= 24 um asked; the pad feed is a 10 um Metal4 strap).
* C_EX / L_G retune for the +182 fF RF pad capacitance; post-layout sims with routes_v4.json.
* LT to LPF / Wilkinson coupling (deviation 4).
* A few gnd text labels sit in Metal1 mesh holes (logs/labels_v4.log "FLOATING"); they carry no connection.

## Problems found and fixed during phase 2 (for the chapter text)

* vbt / vcmrf short: the moved CCMR feed crossed the vbt Metal3 riser on Metal3; now MetalTop over the crossing
  (found with tools/layout_v4/shortpath.py, a shortest shape path between the two labels).
* Copied clamps open on their supply: v3.1 joined the clamp drain bus and the inverter strap through its vdd18 riser
  (x 125, drawn outside place_clamp); the copies now carry their own riser.
* ibias pad lead stopped 6 um short of the Rs stack; nd2ps ties of the ibias pairs inside the keep-out box were cut
  off from the ground mesh (box shrunk to the strips).
* First full DRC: 146757 markers, nearly all from (a) Metal1 mesh holes under Via1 of ground pads / ties
  (V1.3a) and (b) two via-filled stacks overlapping with different via grids (V2.1, V3.1, V4.x). Mesh holes now
  keep 3 um from every Via1 / contact and from all pads; pad leads join the pad stacks through a via-less overlap.
* MSLOT.1: via-less Metal4 links between clamp buses and supply buses drawn as 20 um fingers with 6 um gaps;
  vdd18 spine split (see deviation 5).
* M4.2a: a 3 um vdd stack 0.1 um from the drain end of a short load resistor in the I/Q buffers (1.5 um riser now),
  and same-net notches next to via stacks (close_notches fills notches < 0.26 um that touch a single polygon only).

## Phase 4a fixes (review data/layout_v4_review.md items 1-3)

New check: `tools/layout_v4/rcheck.py` (metal resistance network from the GDS: net cut out with LayoutToNetlist,
1-2 um grid, Metal1-4 0.09 / MetalTop 0.04 ohm/sq, 4.5 ohm per via cut; metal only) with the list from
`tools/layout_v4/rchecks_v4.py` (pad -> clamp block, pd2nw cathode ties -> rail clamp, vdd33 IR of the I/Q chain).
Runs in verify_v4.sh. Before = phase-2 GDS (logs/rcheck_v4_phase2.txt), after = logs/rcheck_v4.txt.

| check (budget) | phase 2 | phase 4a |
|---|---|---|
| vdd18 pad -> Clamp RF1+RF2 (0.5) | 1.943 ohm FAIL | 0.121 ohm |
| vddv pad -> Clamp vddv (0.5) | 2.546 ohm FAIL | 0.154 ohm |
| vtune pd2nw -> Clamp vddv (0.5) | 0.689 ohm FAIL | 0.211 ohm |
| vdd33 pad -> Clamp vdd33 a+b (0.5) | 0.055 | 0.055 |
| rfin pd2nw -> RF clamps (0.69) | 0.041 | 0.041 |
| ifp / ifn / q_ifp / q_ifn pd2nw (0.5) | 0.222 / 0.179 / 0.129 / 0.077 | 0.221 / 0.179 / 0.129 / 0.077 |
| lo1 / lo2 pd2nw (0.5) | 0.035 / 0.064 | 0.035 / 0.064 |
| ibias pd2nw (1.0) | 0.299 | 0.298 |
| vdd33 IR from the pad: I preamp / I output | 54.5 / 61.8 mV | 18.5 / 23.3 mV |
| Q preamp / Q output | 36.0 / 28.1 mV | 15.6 / 17.6 mV |
| isobuf / mixer I / mixer Q | 99.2 / 47.1 / 7.9 mV | 35.1 / 22.6 / 17.4 mV |

IR loads: isobuf 6.7 mA, each buffer 3.0 + 5.9 mA (data/iq_summary.md iteration 2); mixers 1.5 mA each (assumed).
(The review's hand estimate for vdd18 was about 6 ohm; the network solve gives 1.94 ohm through the parallel paths.)

1. vdd18: the 28 um Metal4 + MetalTop strap now runs from x 60 and joins the pad through a via-less Metal4 + MetalTop
   overlap (x 60-120, y 1531-1542).
2. vddv: 38 um Metal2-MetalTop via-filled bus x 1180-1740, y 1508-1546 (above the vtune Metal3 at y 1505); Metal4
   only (26 um) from x 1740 to the vtune diodes, where the vtune MetalTop lead crosses; pad lead joined via-less.
3. vdd33 of the I/Q chain: riser of two 15 um Metal4 straps (30 um, MSLOT-safe) from the bus to the I/Q axis; T on
   the axis (Metal4-MetalTop via-filled stack); one 8 um Metal4 column (x 1192) up to the I stages and isobuf and
   down to the Q stages; both mixers on mirrored 4 um Metal3/Metal4 taps 275 um above / below the T (mixer Q no longer
   on the x 700 bias riser); 2 x 3 pF MIM to gnd mirrored at the axis +-345 um (LVS netlist: cdiq1 / cdiq2).
   Remaining I/Q difference: the isobuf current flows through the upper branch (I stages 3-6 mV above Q).

Not done in this round (noted for the next layout pass):
* Coordinator's I/Q re-placement (buffers next to the mixers, isobuf next to the RC-CR): the mixer LO caps (lop x 835,
  lon x 1045) are 210 um apart, so op/on <= 200 um and equal needs each output stage centred over its mixer (above
  mixer I, below mixer Q). Below mixer Q that area holds the IF fan-out (y 386-410) and the IF MetalTop drops; the
  buffer (about 240 x 130 um per stage pair) needs the fan-out moved to y 240-280, the vbq / vbt / vcmrf risers
  moved, and the iq_buffer stages laid side by side. That is a floorplan change with several LVS / DRC rounds, not
  done within the remaining quota. Current route parasitics (data/routes_v4.json, unchanged by 4a): iso_p / iso_n
  526 / 516 um, 41.7 / 40.9 fF; i_xp / i_xn 218 / 88 um, 17.4 / 7.0 fF; q_yp / q_yn 202 / 120 um, 16.0 / 9.5 fF;
  i_op / i_on = q_op / q_on 692 / 410 um, 54.8 / 32.4 fF; ifp / ifn 1633 / 1491 um, 148.8 / 138.0 fF; q_ifp / q_ifn
  1093 / 913 um, 96.5 / 82.2 fF.
* Review item 4 (cheap symmetry): IF equalisation (Q +52 / +56 fF) and op/on pairing are superseded by the
  re-placement above; not drawn.
* Guard rings, Metal3/4 ground rails (review item 5), density fill: later.

Status after 4a (verify_v4.sh): LVS match 214 / 0; main DRC 660 rules, 0 violations; keep-out 0; labels 1236,
101 nets, 101 names, no shorts / opens; resistance checks 12, failing 0.

## Phase 4b: values, density fill, final checks

Final drawn values (tools/layout_v4/build_v4.sh patches design.py; LVS netlist logs/lvs_v4/rx5g_top_v4.cdl, matched):
* C.CD 0.10 -> 0.065 pF: `Clna_cd` MIM 5.7 x 5.7 um, c = 64.98 fF.
* R.RDEG 100 -> 80 ohm, both mixers: `Rmixer_rdeg` / `Rqmix_rdeg` ppolyf_u_1k L 2 um x W 27.86 um (deck body value
  R = 71.79 ohm; the contact heads add the rest of the 80 ohm design value).
* RDQ 750 ohm, MTQ m6, C_EX 0.27 pF unchanged.

Fill (run last, tools/layout_v4/fill_v4.sh -> gds/rx5g_top_v4_fill.gds; gds/rx5g_top_v4.gds stays unfilled):
1. PDK filler filler_generation/fill_all.rb, Metal2-5 `ignore_active` (variant B of the v3.1 study). Fill is
   floating (not connected), datatype 4, kept hierarchical: container cells COMP_FILL, POLY2_FILL, METAL1..5_FILL
   holding row arrays of the PDK fill cells (logs/fill_v4_post.json: instance counts per cell).
2. tools/layout_v4/fill_post.py removes every fill square touching: IND_MK + 20 um, PAD + 20 um (pad keep-out),
   MIM top plate (FuseTop) + 2 um, and RF / LO net metal + 10 um. RF nets come from label probes on all metals with
   the inductor areas cut out (a spiral otherwise ties the RF node to vdd); nets over 0.1 mm2 (a label landing on
   the ground / supply mesh) are ignored. RF metal found 46,248 um2, total exclusion 1,112,311 um2.
3. I/Q window x 800-1400, y 470-1070: all fill removed, then each upper-half metal square is put back with its mirror
   about y = 770 when the mirror is clear (2 um from drawn same-layer metal, outside the exclusion). Mirror pairs:
   M1 2441, M2 11098, M3 11002, M4 9734, MT 7718. No COMP / Poly2 fill in the window (symmetric by being empty).

Density (PDK rule_decks/density.drc 5LM / MetalTop 11K; data/density_v4.md, logs/density_v4_{nofill,fill}.log):

| Layer | Rule | Min % | Before % | After % | Status |
|---|---|---|---|---|---|
| COMP | DCF.1b | 25 | 1.06 | 19.04 | waiver |
| Poly2 | PL.8 | 14 | 0.35 | 3.07 | waiver |
| Metal1 | M1.4 | 30 | 37.90 | 42.68 | pass |
| Metal2 | M2.4 | 30 | 12.30 | 32.41 | pass |
| Metal3 | M3.4 | 30 | 12.10 | 32.25 | pass |
| Metal4 | M4.4 | 30 | 18.11 | 36.38 | pass |
| Metal5 / MetalTop | M5.4 / MT.3 | 30 | 12.71 | 26.25 | waiver |

Waivers: COMP and Poly2 (the PDK filler cannot place active / poly dummies over the large passive, inductor and pad
areas; same as the v3.1 study), MetalTop (eight inductors with a 20 um IND_MK keep-out and the pad keep-out).
In this 5LM deck M5.4 and MT.3 measure the same layer (81/0).

Checks:

| Check | Unfilled (logs/final_v4.out) | Filled (logs/final_fill_v4.out) |
|---|---|---|
| LVS | match 214 / 0 (logs/lvs_v4/report.txt) | match 214 / 0 (logs/lvs_v4_fill/report.txt) |
| Main DRC, 660 rules | 0 (logs/chip_drc_v4_main.*) | 0 (logs/chip_drc_v4_fill_main.*, 18,102 s run) |
| Pad keep-out (20 pads, 20 um) | 0 | 0, fill included (logs/keepout_v4_fill.txt) |
| Labels (lvs_lite) | 1236 labels, 101 nets, no shorts / opens | same (logs/labels_v4_fill.log) |
| Resistance (rcheck) | 12 checks, 0 failing (logs/rcheck_v4.txt) | not rerun: fill is floating |

Figures: img/l_chip_v4.png (unfilled), img/l_chip_v4_fill.png (with fill, rendered by
tools/layout_v4/layout_png_fill.py = ch7 renderer plus datatype 4), img/l_compare_v31_v4.png (same scale);
tools/layout_v4/render_v4.sh.

Remaining items (not done):
* Guard rings; Metal3 / Metal4 ground rails (review item 5).
* I/Q re-placement (buffers next to the mixers, isobuf next to the RC-CR): skipped by decision; the route lengths and
  capacitances above stay as a known limit, and so does the IF equalisation.
* Fill RF exclusion: labels bo, i_xn, i_xp, iso_n, lnaout, q_yn only probed onto the mesh, so their routes get the
  filler's default spacing, not the 10 um RF clearance (i_xn, i_xp, iso_n, q_yn sit in the I/Q window, where mirrored
  fill keeps 2 um from drawn metal). Fix the label layers and rerun fill_v4.sh in the next pass.
* COMP / Poly2 / MetalTop density waivers (above).
