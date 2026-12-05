# Chapter 7 (extended practice, beta): RX-5G v3.1 — 2.0 mm², clamp drawn into the layout, LO output measured

> English translation of the Chinese original (GUIDE_RX5G_v31.md), made with Claude. If anything differs, the Chinese version is authoritative.

Chapter 6 ended with a list of open topics (Chapter 6, Section 8). This chapter picks three of them and builds **v3.1**:

- Shrink the die to under 2.0 mm².
- Draw the VDD18 supply clamp, which Chapter 6 only simulated at circuit level, into the layout.
- Measure the lo1/lo2 outputs after the Wilkinson divider was moved.

As in Chapter 6, each topic comes with a block diagram, a schematic, and a layout comparison.

| # | Topic | Approach | Result |
|---|---|---|---|
| B | Die ≤ 2.0 mm² | Leave the decap alone, move the top row of pads down 135 µm, move two pads to the right | **2.19 → 1.993 mm²**, LVS match ✔ |
| A | Clamp layout | gLayout generates the BigFET and inverters, placed with hard-coded coordinates above the RF pad; after Fable's review, three current bottlenecks are fixed | LVS match (75 devices) ✔; RF pad HBM peak **9.0 V**, above the assumed 6.5 V ✘ |
| D | LO output | Post-layout full-chip testbench (real VCO drive), three corners | typical −19.3 dBm, S22 −15.1 dB, H2 −28.8 dBc; the two paths are balanced at 0 dB/0° (lower bound) |
| C, E | Slotting, system NF | — | Deferred to Chapter 8 |

> **Division of work in this chapter** (the author did it with Claude Code and only reviewed):
> - Opus 5.5: plan, layout, report, and web page.
> - Fable 5.2 (medium): one review of the plan and one review of the first layout.
> - Sonnet: wrote the LO output testbench and the figures.
> - Haiku: ran the batch of corners and the post-layout verification.
>
> The revision log of the two reviews is in Section 4 of [PLAN_v7.md](PLAN_v7.md).

The most important result of this chapter is actually **a number that did not pass**: after the clamp was drawn into the layout, the RF pad still reaches 9 V under HBM. Section 3 explains why: the Chapter 6 simulation assumed a 20 µm metal strap that does not fit in the layout.

---

## 0. Before you start

### 0.1 Two working copies

```bash
cp -a /root/rx5g_ch6 /root/rx5g_ch7                         # for simulation (v3 state, R_DEG 180)
mkdir -p /root/rx5g_ch7L
rsync -a --exclude run/ /root/rx5g_ch6L/ /root/rx5g_ch7L/   # for layout (without run/)
```

The method is the same as in Chapter 6: iterate the layout in `rx5g_ch7L`, and only after it is final sync it back to the simulation copy with `tools/sync_v3.sh`. This way a running simulation never reads a half-edited `routes.json`.

### 0.2 Tools in this chapter

| File | Purpose |
|---|---|
| `tools/patch_b.py`, `b_build.sh` | Topic B: pad move-down and related routes |
| `tools/clamp_fets.py` | Topic A: generate the BigFET and inverter transistors with gLayout |
| `tools/patch_a.py`, `a_build.sh` (use `a_rebuild.sh` to redo) | Topic A: clamp layout, `blocks.clamp`, Metal4 strap widening |
| `tools/lvs_netlist.py` | LVS schematic netlist, with the clamp and its dummies added |
| `tools/hbm_v31.py` | Topic A: rerun HBM using the route resistance from the layout |
| `tools/lo_out.py` | Topic D: post-layout LO output testbench (written by Sonnet) |
| `tools/post_v31_all.sh` | Post-layout verification: LNA, linearity, VCO, 15 corners (run by Haiku) |
| `tools/figs_ch7.py`, `figs_lay_ch7.sh`, `compose_ch7.py` | Figures and layout comparisons |

---

## 1. Plan and review

The draft plan originally ran in the order A → B → C → D → E. Fable's review concluded "executable after changes" and raised 8 required changes, several of which changed the whole approach of the chapter:

| Review comment | Original plan | After the change |
|---|---|---|
| Area miscalculated | 1460 × 1370 µm | 1460 × 1370 = 2.0002 mm², which does not meet ≤ 2.0, so changed to **1365 µm** |
| Decap moved too far | Move the vdd18 decap above the LNA to the upper right corner | 800 µm from the LNA, about 20 Ω + 1 nH, which is no decoupling at 3.5 GHz. Changed to **leave the decap, move the pads** |
| Clamp capacitor cannot count as decap | Count the clamp's 2.5 pF as decoupling | It is in series with 280 kΩ and does nothing at RF, so this claim was removed |
| Acceptance looked at the wrong node | Check clamp node < 6.5 V | In the selected Chapter 6 case the clamp node is 3.92 V, but **the pad is 7.86 V**, already over the limit. Check the pad and the LNA gate instead |
| Metal strap cannot be widened | Widen the Metal4 strap from the diode to VDD18 to ≥ 10 µm | The diode area is sandwiched between two Metal1→MetalTop stacks, so at most about 6 µm. Changed to widen only above the diode |
| Budget | Do all five topics | This chapter may use at most 8% of the weekly quota: order changed to **B → A → D**, C and E postponed |

Items 4 and 5 together are the reason the HBM did not pass in this chapter (Section 3).

---

## 2. Topic B: shrink the die to 2.0 mm²

### 2.1 What limits the height

Chapter 6 already shrank the width to 1460 µm. The width is held by the two Wilkinson arms and the pads on the right edge, so only the height can be reduced. In v3, the top edge from bottom to top is:

- LD inductor, top at y = 1210.
- vdd18 decap, y 1236–1341.
- Pad row, y 1400–1480.

There is about 60 µm of empty space between the top of the decap and the pads, and the pad row itself has only 5 pads.

### 2.2 Approach: leave the decap, move the pads

The whole pad row moves down 135 µm (center from y 1440 to 1305), and the die height goes from 1500 to 1365 µm.

After the move, the vdd18 (x 300) and gnd_t1 (x 450) pads would overlap the vdd18 decap (x 129–561). So they are moved right to x 620/740: outside the right edge of the decap and above the top of the vddv decap (y 1251).

Routes that change as a result:

| Route | v3 | v3.1 |
|---|---|---|
| vdd18 pad → decap bus | Vertical down at x 300 | From the left edge of the pad at y 1290, go left to the decap bus (70 µm) |
| vddv pad lead | y 1400 → 1200 | y 1265 → 1200 |
| vtune Metal3 riser | Up to y 1380, then across | Run across in the gap at y 1258 (between the vddv decap top at 1251 and the pad bottom at 1265) |

![Top edge comparison: v3 (left) and v3.1 (right)](img/l_top_v3_v31.png)

![Full-chip comparison (Metal1 ground plane hidden)](img/l_chip_v3_v31.png)

### 2.3 Result

| Item | v3 | v3.1 |
|---|---|---|
| Die | 1460 × 1500 µm = 2.19 mm² | **1460 × 1365 µm = 1.993 mm²** |
| LVS | match (65 devices) | match (65 devices; 75 after adding the clamp) |
| DRC | 3 MSLOT.1 | 7 MSLOT.1 (4 new, all Metal1 ground fill between the top-row pads) |

![Die area evolution](img/f_area.png)

In the layout review, Fable also assessed whether it could shrink further:

- **Top edge**: already limited by two things: "vdd18 decap top 1341 vs. LD top 1210" and "pad bottom 1265 vs. vddv decap top 1251". To go lower, both decaps would have to move together, saving about 40 µm at most (3%).
- **Right edge**: limited by the pads and the LPF/Wilkinson inductors.
- **Bottom edge**: limited by the pads and the vdd33 decap.

So 1.993 mm² is the smallest value reachable by "only moving pads". Also, the top-row pad pitch is now 120/260/150/150 µm. This is fine for wire bonding but not suitable for a fixed-pitch probe card.

---

## 3. Topic A: draw the clamp into the layout

### 3.1 Circuit (continuing from Chapter 6)

![RC-triggered NMOS clamp (Chapter 6)](img/s_clamp.png)

| Device | Size | Layout approach |
|---|---|---|
| BigFET (nfet_03v3) | W 2000 µm, L 0.28 µm | 5 gLayout blocks, each 20 fingers × 20 µm |
| Third-stage inverter | N 200/P 400 µm | One gLayout transistor each (20 fingers) |
| Second stage | N 33.6/P 67.2 µm | 4 fingers/8 fingers |
| First stage | N 5.6/P 11.2 µm | 1 finger/2 fingers |
| R | 280 kΩ | ppolyf_u_1k, 1 µm wide, folded into 5 strips of 56 µm |
| C | 2.5 pF | MIM, 35.4 µm square |

The LVS schematic netlist gains a `clamp` subcircuit (`blocks.clamp`). gLayout adds dummy fingers at both ends of each transistor, so the schematic must list them too: the NMOS dummies add 248 µm (tied to gnd), the PMOS dummies 68 µm (tied to vdd18).

### 3.2 Where it goes

Above the RF pad, between the gnd_rf2 pad (y 810–890) and the LD inductor (x ≥ 137), there is a free area of about 100 × 300 µm:

- The 5 BigFET blocks stand vertically at x = 45. The source connects through a tie ring to the Metal1 ground plane and returns to gnd_rf2 by the shortest path.
- The drain connects with Metal4 to the vdd18 riser at x = 125. The diode's ESD current comes up through this riser.
- The inverters are arranged in two rows (NMOS at y 1078, PMOS at y 1105), and the RC goes at the top.
- In each stage, one straight Metal3 line ties the N and P gates for the input, and another Metal3 ties the two drains for the output; between stages the routing uses Metal4 to avoid shorting with the source jumpers.

![Clamp layout (x 0–140 µm, y 880–1225 µm)](img/l_clamp.png)

### 3.3 LVS debugging: a problem with two names

The first LVS had 18 mismatched devices, but every extracted transistor size was correct. The problem was in the **labels**:

1. The labels at the two ends of the resistor were swapped, putting `vdd18` on the RC node.
2. The internal clamp node was named `n1`, but the LNA already has an `n1` (between CIN and LG). KLayout merges nets with the same label, so the LNA's CIN, CEX, and M1 all failed to match.

After renaming the internal clamp nodes to `cl_a`, `cl_n1`, `cl_n2`, `cl_n3`, **all 75 devices matched**. Lesson: in a generator that uses hard-coded coordinates plus text labels, net names are a namespace shared by the whole chip.

### 3.4 Fable's review of the first layout: three current bottlenecks

| Bottleneck | First version | After the change |
|---|---|---|
| Source return to ground | Each block has only two 0.6 µm jumpers at the right end of the rail; current has to run about 25 µm along the 0.5 µm Metal2 source rail | Four 1.5 µm jumpers spread along the rail; four 8 µm Metal1 bridges per block to the ground plane |
| Drain tap | Each block taps at only one point, at 20%, with one 5 µm Metal4 strap | Four tap points interleaved with the source jumpers; one 22 µm Metal4 sheet above each block, then one 28 µm wide vdd18 bus (both below the 30 µm slotting threshold) |
| Neck at the top of the diode | The 10 µm strap only starts at y 803, and the 3.5 µm in between is only 2.5 µm wide | Starts at y 800.1, and a 6 µm wide Metal4 patch is added at the neck |

The same DRC round also caught one `V2.3b` (the Via2 of the PMOS n-well tie landed outside Metal2); it went away after moving the tap point 0.7 µm inward.

Final result:

- LVS match.
- DRC has only 8 MSLOT.1 left, all Metal1 ground fill or inherited from v3, left for the slotting in Chapter 8.

### 3.5 HBM: rerun with the route resistance from the layout

`tools/hbm_v31.py` uses the Chapter 6 HBM waveform (1.33 A, 150 ns) and substitutes the Metal4 resistance of every segment on the path with the actual layout values. It also adds the LNA gate: CIN 3 pF to g1, and about 0.57 pF from g1 to ground.

![The two ESD discharge paths and the resistances extracted from the layout (red marks the main resistances)](img/b_esd_v31.png)

![HBM peak voltage: Chapter 6 assumption vs. the actual v3.1 layout](img/f_hbm.png)

| Case (typical) | Pad peak | LNA gate g1 | Riser | Clamp current |
|---|---|---|---|---|
| v3 assumption: clamp directly on the riser, 2.5 µm strap next to the diode + 132 µm of 2.5 µm strap | 9.66 V | 6.62 V | 2.73 V | 0.77 A |
| **v3.1 actual layout** (10 µm strap, 22 µm drain strap, ground return) | **8.99 V** | **6.25 V** | 3.81 V | 1.02 A |
| v3.1, diode lengthened to 200 µm | 8.33 V | 5.82 V | 4.05 V | 1.11 A |
| (ss corner) v3.1 | 9.30 V | 6.43 V | 4.02 V | 0.94 A |

**Conclusion: the pad peak still exceeds the 6.5 V assumed limit, so the HBM acceptance of Topic A did not pass.**

Why does this differ from the 7.86 V of Chapter 6? The selected Chapter 6 case assumed the metal strap next to the diode is **20 µm wide** and that the clamp connects right at the end of the diode. In the actual layout:

- The strap next to the diode is sandwiched between two Metal1→MetalTop stacks and can only be 2.5 µm. The four segments total about 3.6 Ω, and 1.3 A through it gives about 4–5 V of drop. This is now the largest single resistance.
- After widening above the diode to 10 µm, that segment dropped from 4.75 Ω to 1.19 Ω, and the pad only dropped 0.7 V.

So what really needs to change is **the diode layout itself**:

- Make the diode several strips side by side with the metal taken out from both sides, so the current does not have to run along a 100 µm long thin strap.
- Or use a layout where the diode sits directly under the VDD18 bus.

This requires redrawing the diode area next to the RF pad and re-verifying S11, and is left for Chapter 8.

RF part: the widened Metal4 strap is at y ≥ 800, x 109–119, and the MetalTop of rfin is at y 745–755. They do not overlap, so the capacitance added to rfin is negligible. The post-layout LNA six-corner S11 is still −10.7 dB at worst (Section 5).

### 3.6 New finding: vdd18 pad discharge to ground

Fable's review pointed out another problem: Topic B moved the vdd18 pad to x = 620, farther from the clamp (x 45–128). The discharge path is:

pad → decap bus → (300, 1218) → (125, 1218) → down the riser to the clamp

In total about 500 µm of 6 µm Metal4, about 7 Ω.

| Case (vdd18 pad HBM) | Pad peak | Decap bus | Clamp current |
|---|---|---|---|
| typical, cascode strap 6 µm (current) | **15.1 V** | 13.7 V | 1.31 A |
| typical, cascode strap widened to 12 µm | 13.4 V | 12.0 V | 1.31 A |
| ss, 6 µm | 17.0 V | 15.5 V | 1.31 A |

The clamp itself turns on fully (1.31 A, node at 4.1 V), but the **7 Ω between the clamp and the pad** pushes the decap bus above 13 V, and the LNA's LD and cascode are connected right there. Widening one strap does not help.

The correct approach is to **put a clamp next to every supply pad** (or tie them together with a low-resistance ESD bus). This is the most important known issue of v3.1 and the first topic of Chapter 8.

### 3.7 What this section did not verify

- The PDK model has no snapback or thermal effects; the BigFET has no silicide block (SAB) ballasting and relies on MOS conduction mode; the clamp voltage must stay below snapback.
- The number of internal gLayout finger Metal1 and vias was not checked one by one; the route resistance is a hand calculation, not a parasitic extraction.
- Only the RF pad and the vdd18 pad to ground were verified; the vdd33, vddv, IF, vtune, and ibias pads have no protection, and there is no CDM.
- The new metal is about 25 µm from LD, and no electromagnetic simulation was done.

---

## 4. Topic D: LO output (lo1/lo2)

### 4.1 Testbench

`tools/lo_out.py` (written by Sonnet) uses the post-layout netlist of the whole chip directly:

- Chain: real VCO → LO buffer → LPF → Wilkinson → lo1 and lo2 each terminated in 50 Ω, with every route in `routes.json` modeled as R-L plus C/2 at both ends.
- Transient: 2 ps step, the last 60 ns with a Hann window for the FFT, measuring the fundamental and the 2nd harmonic.
- S22: a separate AC run injecting 1 A of current at the pad and subtracting the 50 Ω load. This is at the DC operating point, with the VCO not oscillating.

### 4.2 Results

![LO output: power, second harmonic, S22 (three corners)](img/f_lo.png)

| Corner | Oscillation frequency | lo1/lo2 power | Second harmonic | S22 | Amplitude/phase difference |
|---|---|---|---|---|---|
| typical 27 °C (V_TUNE 0.68 V) | 3.588 GHz | −19.25 dBm | −28.8 dBc | −15.1 dB | 0.0 dB/0.0° |
| ss 85 °C | 3.479 GHz | −21.26 dBm | −32.2 dBc | −16.0 dB | 0.0 dB/0.0° |
| ff −40 °C | 3.694 GHz | −17.87 dBm | −27.3 dBc | −14.2 dB | 0.0 dB/0.0° |
| typical, V_TUNE 0.62 V | 3.560 GHz | −19.31 dBm | −28.7 dBc | −15.1 dB | 0.0 dB/0.0° |

- S22 is < −10 dB in all three corners ✔, and the second harmonic is below −27 dBc.
- **The two paths being exactly equal is not a measurement result.** The routes of lo1 and lo2 in `routes.json` are identical and the Wilkinson netlist is symmetric, so the simulation can only give 0. The mutual coupling between inductors (LF, LWB, and LWC are very close together) is not modeled, and the real imbalance can only be larger. The 0 dB/0° here is only a **lower bound**; answering it takes an electromagnetic simulation.
- "Compare with v2 and fine-tune CW/CF2" in the plan was removed following the review.

---

## 5. Post-layout verification (v3.1)

After the layout was final it was synced back to the simulation copy, and Haiku ran `tools/post_v31_all.sh`:

| Item | v3 | v3.1 | Difference |
|---|---|---|---|
| LNA worst S11 (six corners, 3.3–3.8 GHz) | −10.7 dB | −10.7 dB | 0 |
| LNA NF (typical, 3.5 GHz) | 2.80 dB | 2.80 dB | 0 |
| Linearity: CG/IIP3 (typical 27 °C) | 23.16 dB/−9.42 dBm | 23.16 dB/−9.42 dBm | 0 |
| IIP3 (ss 85 °C/ff −40 °C) | −8.83/−10.97 dBm | −8.83/−10.97 dBm | 0 |
| VCO tuning range typical (V_TUNE 0 → 1.8 V) | 3.47–3.93 GHz | 3.472–3.930 GHz | 0 |
| VCO tuning range ss/ff | 3.37–3.78/3.57–4.08 GHz | 3.372–3.782/3.569–4.083 GHz | 0 |
| 15-corner system CG (typical 27 °C) | 25.12 dB | 25.09 dB | −0.03 dB |
| 15-corner system CG (min/max) | 19.65/28.33 dB | 19.79/28.34 dB | +0.14/+0.01 dB |
| LO locked | 15/15 | 15/15 | ✔ |

The plan's acceptance threshold was that S11, NF, and CG each change by < 0.3 dB, and all passed. Topic B only touched the DC network: the pads, the vdd18/vddv leads, and the vtune route. The parasitics of these routes have almost no effect at RF frequencies, so the results match expectations.

Note that the LNA and linearity testbenches never included the pad positions or the clamp. The only simulations really affected by the new routes are the 15-corner system simulation (which reads `routes.json`) and the VCO (vtune was rerouted), and both changed by less than 0.15 dB.

CG at each corner:

| Corner | −40 °C | 27 °C | 85 °C |
|---|---|---|---|
| typical | 27.33 | 25.09 | 22.65 |
| ff | 28.34 | 26.24 | 23.61 |
| ss | 24.78 | 22.50 | 19.79 |
| fs | 27.63 | 25.83 | 23.72 |
| sf | 26.77 | 24.02 | 21.28 |

---

## 6. v3.1 specification summary

| Spec | Target | v3 | v3.1 | |
|---|---|---|---|---|
| Band S11 < −10 dB (3.3–3.8 GHz, six corners) | All covered | Worst −10.7 dB | Worst −10.7 dB | ✔ |
| System CG (typical 27 °C) | ≥ 25 dB | 25.12 dB | 25.09 dB | ✔ |
| System CG (worst of 15 corners) | — | 19.65 dB | 19.79 dB | ✔ |
| IIP3 (worst corner ff −40 °C) | ≥ −11 dBm | −10.97 dBm | −10.97 dBm | ✔ (margin 0.03 dB) |
| LO locked (15 corners) | All | All | All | ✔ |
| LO output (typical) | — | Not measured | −19.3 dBm, S22 −15.1 dB, H2 −28.8 dBc | Reference |
| ESD: RF pad HBM peak | < 6.5 V (assumed) | Circuit simulation 7.86 V (assumes 20 µm strap) | **8.99 V** (actual layout) | ✘ |
| ESD: vdd18 pad HBM peak | < 6.5 V (assumed) | Not verified | **15.1 V** | ✘ |
| Clamp | Drawn into layout | Circuit verified | Layout + LVS ✔ | ✔ |
| Die area | ≤ 2.0 mm² | 2.19 mm² | **1.993 mm²** | ✔ |
| LVS/DRC | clean | match/3 MSLOT | match (75 devices)/8 MSLOT (all ground fill or inherited from v3) | ✔ (MSLOT left for Chapter 8) |

Two ESD rows did not pass, so v3.1 **cannot claim "ESD ✔"**: the clamp is in the layout, but the discharge path is still not low-resistance enough.

---

## 7. Summary: what this chapter taught

| Topic | Lesson |
|---|---|
| B | Before shrinking the area, see clearly "which two things are blocking it"; if you can move the pads, do not move the decap. Leaving the supply network alone gives the lowest acceptance risk |
| A | For a metal width assumed in simulation, first ask whether the layout has room for it; **ESD acceptance must look at the pad, not the clamp node** |
| A | Moving a supply pad changes the ESD path; the clamp belongs next to every supply pad, not "wherever there is room" |
| A | In a generator with hard-coded coordinates, net names are shared by the whole chip; labels with the same name get merged by LVS |
| D | A symmetric netlist can only give 0 imbalance; when the number is 0, first ask whether the model contains anything that could make it nonzero |
| Review | The plan review caught the 200 µm² area error, the decap moved too far, and the wrong acceptance node; the layout review caught three current bottlenecks and the new vdd18 pad path |

---

## 8. Not done yet (topics for Chapter 8)

1. **A clamp next to every supply pad**: add a second clamp next to the vdd18 pad, or build an ESD bus.
2. **Redraw the RF diode**: several strips side by side with taps on both sides, to bring the pad peak below 6.5 V, and re-verify S11.
3. **MSLOT slotting and density fill** (all 8 MSLOT.1 are Metal1 ground fill or inherited from v3).
4. **System NF at R_DEG 180 Ω**: put the full LNA noise into the transient noise simulation (only the typical point was run).
5. **Electromagnetic simulation of inductor mutual coupling**: the real imbalance of lo1/lo2, and the effect of the new metal on LD.
6. **I/Q mixer**: an architecture revision.

---

## Appendix: simulation records of this chapter

| Record | Content |
|---|---|
| `data/area_v31.json`, `gds/rx5g_top_v31.gds` | Topics B, A: block areas and final layout |
| `lvs/report.txt`, `logs/chip_drc_v31_main.*`, `logs/chip_drc_v31a_main.*` | LVS; DRC (Topic B only / after adding the clamp) |
| `data/hbm_v31.json`, `logs/clamp_hbm31_*` | Topic A: HBM |
| `data/lo_out_*.json`, `logs/lo_out_*.log` | Topic D: LO output |
| `data/esd_lna_cex0.27_v31.json`, `data/lin_tb.jsonl`, `data/vco_v31.json`, `data/corner_*.jsonl`, `logs/post_v31_*.log` | Post-layout verification |
