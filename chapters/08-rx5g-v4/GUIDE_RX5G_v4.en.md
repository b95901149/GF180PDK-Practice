# Chapter 8 (extended practice): RX-5G v4 — I/Q mixer, ESD wrap-up, inductor mutual coupling, clean DRC, and density fill

Chapter 7 ended with six open topics (Chapter 7, Section 8). This chapter does **all of them in one pass** and builds **v4**:

- Turn the single mixer into two I/Q paths so the receiver can do image rejection.
- Give every pad a discharge path, and redraw the RF pad diodes.
- Compute the mutual inductance among the eight inductors and re-plan the floorplan from the result.
- Clear all DRC errors, including the slot rule, and add density fill to produce a final GDS that "looks ready for tape-out".
- Re-verify the system noise figure (NF) and correct one wrong conclusion in Chapter 6.

This chapter is longer than the earlier ones because its goal is **no open topics at the end**. What really could not be done is listed one by one in Section 9, with the reason and the fix. Final verification and the tape-out flow are left to Chapter 9.

| # | Topic | Result |
|---|---|---|
| C | I/Q mixer | 15/15 corners locked; typical conversion gain 25.84/26.12 dB ✔; typical image rejection ratio (IRR) 36.3 dB ✔; worst corner 19.7 dB ✘ (limit of a single-stage RC-CR plus routing parasitics) |
| A/B | ESD | All 20 pads have a discharge path; RF pad HBM peak **8.88 → 4.82 V** ✔; LNA gate 3.34 V ✔; MIM on the IF/LO pads reaches 6.2–6.5 V at the ss corner (listed as a foundry confirmation item) |
| D | Inductor mutual coupling | Own partial-inductance extraction tool; largest pair LS–LT1 **0.044 → 0.0095**; LO leakage at the RF pad **−24.9 → −36.6 dBm** ✔ |
| E | Clean DRC | Main DRC, 660 rules, **0 errors** (including MSLOT); Metal1–4 density passes; MetalTop, COMP, and Poly need a waiver |
| F | System NF | The new transient noise method differs from `.noise` by only 0.02 dB; the Chapter 6 conclusion "the LNA is under-counted by 1.31 dB" **is wrong** (see the erratum in Section 6) |
| — | Pad keep-out (reader question) | Custom rule: no devices within 20 µm outside the pad opening; 0 violations on 20 pads |

The die grew from 1.99 mm² to **3.23 mm²** (1900 × 1700 µm). Most of the extra area comes from the I/Q chain, the second mixer, the ESD devices, and the pad ring.

> **Division of work in this chapter** (the author did it with Claude Code and only reviewed and made decisions):
> - Opus 5.5: plan, layout, report, and web page.
> - Fable 5.2 (medium): one review of the plan (16 items) and one review of the first layout (21 items).
> - Sonnet: I/Q circuit design, mutual inductance extraction, ESD budget, noise method, compensation, and post-layout verification.
>
> The plan and review log are in [PLAN_v8.md](PLAN_v8.md) (Chinese), and the stage-by-stage numbers are in [PROGRESS_v8.md](PROGRESS_v8.md) (Chinese).

![v4 final layout (with density fill)](img/l_chip_v4_fill.png)

---

## 0. Before you start

### 0.1 Working copies and the frozen baseline

- `/root/rx5g_ch8`: for simulation (the only source of circuit values).
- `/root/rx5g_ch8L`: for layout.
- The v3.1 GDS and data are **frozen** as the reference (`docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds`); every number in this chapter is shown side by side with it.

### 0.2 Tools in this chapter (`tools/`)

| Tool | Purpose |
|---|---|
| `kx_geom.py`, `kextract.py` | Extract the segments of the spiral inductors from the GDS, compute partial self and mutual inductance with the Neumann formula, and output ngspice `K` elements |
| `nf_full.py` | Transient noise (TRNOISE injection + Welch averaging) for the system NF |
| `iq_chain.py`, `iq_corner.py`, `iq_corners.sh` | I/Q chain circuit generator and 15-corner batch (with a routing-parasitic hook) |
| `layout_v4/layout_v4.py` | v4 layout generator (based on Chapter 7 `layout_top_v31.py`; blocks can be shifted and mirrored) |
| `layout_v4/verify_v4.sh` | One command: build GDS → LVS → main DRC → pad keep-out → labels → pad-to-clamp resistance |
| `layout_v4/rcheck.py` | Builds a resistor network from the GDS metal and computes the "pad → clamp" resistance (new in this chapter, Section 4.5) |
| `layout_v4/keepout_check.py` | Pad keep-out check (Section 7) |
| `layout_v4/fill_v4.sh`, `fill_post.py` | PDK filler + this chapter's no-fill post-processing |

---

## 1. Plan and review

The plan was sent to Fable for review first. The four most important of the 16 comments:

1. **6.5 V is a gate-oxide assumption, not a pad limit.** The ESD matrix now states, on every row, what device sits behind the pad and its limit: gate 6.5 V, junction 10.5/11 V, MIM listed separately.
2. **ibias and lo1/lo2 were missing.** ibias connects straight to a current-mirror gate; lo1/lo2 are DC-floating, so HBM hits the MIM directly.
3. **Three things were overlooked: the LD↔LG feedback, the LO leakage from LT to LS, and the two LT inductors coupling and shifting the VCO frequency.** The acceptance list now includes LNA stability (μ, 1–8 GHz) and LO leakage at the RF pad.
4. **A, B, and C share one floorplan.** So the order is: fix the circuit first (C), then do the floorplan once; k, HBM, and fill are each run only once on the final layout.

The execution order therefore became: Stage 1, four parallel analysis lines (1a I/Q, 1b mutual inductance, 1c noise, 1d ESD) → Stage 2 layout → Stage 3 review → Stage 4 fixes and fill → Stage 5 post-layout verification.

---

## 2. Topic D: inductor mutual coupling (done first, because it decides the floorplan)

### 2.1 Method

GF180 has no free EM solver, so this chapter uses the **partial inductance method**:

- Break each spiral inductor in the GDS into straight segments (`kx_geom.py`).
- Compute the mutual inductance of every pair of parallel segments with the Neumann/Grover formula and sum it into an 8×8 inductance matrix (`kextract.py matrix`).
- The self inductance is 7–10.6% lower than the Wheeler formula (LS is off the most), which is reasonable.
- Convert to ngspice `K` elements. Inductors inside subcircuits can be coupled at the top level using **flattened names**, for example `K1 l.xlna.xlg.ls l.xvco.xlt1.ls 0.044`, without changing the subcircuits.

Limitation: ground-plane eddy currents are not modeled (they would make k smaller), so the results are an **upper bound**.

![v3.1 mutual inductance matrix](img/f_kmatrix_v31.png)

### 2.2 v3.1 results

| Inductor pair | k | Effect (typical) |
|---|---|---|
| LS–LT1 | 0.044 | LO leakage at the RF pad −85 → **−24.9 dBm** |
| LWB–LWC | 0.038 | lo1/lo2 imbalance 0.79 dB/−10.9° |
| LWB–LF | 0.025 | same as above |
| LD–LG | 0.018 | LNA μ 1.023 → 1.018, still stable |

In addition, the VCO frequency is pulled down by 21.9 MHz (the tuning capacitor CT needs +1.2%).

**Conclusion**: the LNA source inductor LS and the VCO resonant inductor LT1 are too close, which is the main cause of the LO leakage → the floorplan must move the whole VCO group away.

### 2.3 v4 results

In v4 the VCO, LO buffer, LPF, and Wilkinson divider are shifted to the right as a group:

| Inductor pair | v3.1 | v4 |
|---|---|---|
| LS–LT1 | 0.0444 | **0.0095** |
| LWB–LWC | 0.0379 | 0.0379 |
| LWB–LF | 0.0247 | 0.0247 |
| LD–LG | 0.0182 | 0.0182 |

![v4 mutual inductance matrix](img/k_matrix_v4.png)

LO leakage improved by 11.7 dB (−36.6 dBm). The lo1/lo2 imbalance barely changed (0.79 dB/−10.2°), because LT and the LPF/Wilkinson divider were moved together as a group. The review pointed out that a ground ring would not fix it either; the real fix is to put the resonant inductor on the mirror axis of the Wilkinson divider (Section 9).

---

## 3. Topic C: I/Q mixer

### 3.1 Architecture

```
VCO → isobuf (isolation) → RC-CR phase shifter → iqbuf ─→ mixer I → IF I (ifp/ifn)
                                  └→ q_iqbuf → mixer Q → IF Q (q_ifp/q_ifn)
LNA ──────────────────────────────────────┘ (both mixers share the LNA output)
```

- **RC-CR**: the I path has series R and shunt C (low-pass, −45°); the Q path has series C and shunt R (high-pass, +45°). The two paths differ by 90°.
- **Buffers**: a pre-stage (differential pair) plus an output stage, one set per path, to amplify the small RC-CR signal into an LO swing that can drive the mixer.
- The I and Q IF outputs each go to their own pads; the last step of image rejection (polyphase filter or digital Hilbert transform) is done off chip.

### 3.2 First round: five items fail

The first version (R 379/357 Ω, C 100 fF) was very good at typical (IRR 32.7 dB), but five acceptance items failed:

| Item | Result | Cause |
|---|---|---|
| Phase error at ff/−40 °C | 5.41° | Large-signal effect (later traced to the load pole of the pre-stage) |
| LO swing at ss/85 °C | 0.71 V (target 1.145) | Shares the bias mirror with the old circuit; tail current −22% |
| Typical Q swing | 3% lower | Asymmetric load between the two paths |
| Conversion gain at hot/slow corners | Down 2–4 dB | Same swing problem |
| IIP3 at the worst corner | −12.97 dBm | **Different measurement method** (Section 3.4) |

### 3.3 Second round: find the cause, then fix

- **Swing**: at first it looked like too little tail current. Experiment: raising all tail currents by 33% added only 15% to the swing. The real cause is that the tail transistors were in the triode region (Vov ≈ 0.55 V, Vds only 0.3 V). → Added a **separate bias `biasq`** and changed the tail device L to 0.5 µm to bring it back into saturation.
- **Phase**: the RC-CR itself stays within 1.5° across band × R/MIM process variation. The drift comes from the **load pole of the pre-stage** moving with amplitude and temperature. → Doubled the pre-stage current (3 mA), reduced the load resistor from 1300 to 1000 Ω, and shrank the differential pair. Worst-case phase 5.41° → **2.33°**.
- Tried but not adopted: a β-multiplier (constant gm) bias. At ff/85 °C the tail current rose 40%, the load resistor had no headroom, and the swing collapsed instead.

### 3.4 IIP3: two measurement methods differ by 3 dB

The −10.97 dBm in the Chapter 7 document was measured with `lin_tb`: ideal LO, one mixer, no pads. This chapter also made a **full-chain** measurement: two mixers on the same LNA, driven by the real VCO, with pads and routing.

| Design | lin_tb ff −40 °C | Full chain ff −40 °C |
|---|---|---|
| v3.1 | −10.97 | −13.63 |
| v4 (R_DEG 100 Ω, second round) | −10.75 | −12.49 |

For the same circuit, the two methods differ by a fixed ~3 dB. **v3.1 also fails −11 dBm with the full-chain method**, so this is not a regression caused by the I/Q change; it is a question of "which measurement method defines the spec". This chapter reports both.

### 3.5 The R_DEG trade-off

The mixer source degeneration resistor R_DEG trades gain against linearity:

| R_DEG | Typical gain | lin_tb IIP3 (ff −40) | NF |
|---|---|---|---|
| 180 Ω (v3.1) | Insufficient | −8.55 | 7.08 dB |
| 125 Ω | 24.68 dB (just short) | −9.98 | 6.51 dB |
| 100 Ω | 25.07 dB | −10.75 | 6.52 dB |

The second round chose 100 Ω. After layout it was lowered again to 80 Ω because of routing parasitics (Section 5.3).

---

## 4. Topics A and B: ESD wrap-up

### 4.1 ESD matrix

First, list the discharge path of every v3.1 pad and every polarity as a matrix (the number of squares is computed automatically from the actual routes in `routes.json`, not typed by hand). Each row states what is behind the pad (gate, junction, or MIM) and its limit.

### 4.2 Final sizes

| Pad | Protection | Basis |
|---|---|---|
| rfin | pd2nw 3×100 µm (metal taken out on both sides) + nd2ps 100 µm; RF-side clamp 2000 + 2000 µm | The main cause of the 9 V peak in Chapter 7 was the 2.5 µm thin strap; changed to take-out on both sides, stack ≥ 6/9 µm |
| vdd18, vddv, vdd33 | One nearby RC clamp each (2000/2000/4000 µm) | In v3.1, vdd18 reached its clamp through 7 Ω |
| ibias | Diode 100 µm + 500 Ω + 20 µm secondary pair at the gate | The gate connects directly to the pad |
| ifp/ifn/q_ifp/q_ifn, lo1/lo2 | Diode 200 µm | DC-floating; HBM hits the MIM |
| vtune | 100 + 100 µm | Connects to the varactor |

The RF side gains about 182 fF (diodes) + 55 fF (pad metal). Simulation confirms that keeping C_EX at 0.27 pF is enough, with S11 ≤ −10 dB and NF 0.18 dB higher.

To compensate for the IF/LO diode capacitance, the load capacitors were reduced: CW 640 → 267 fF, CL 500 → 109 fF.

### 4.3 The MIM 6 V problem

The MIM on the IF and LO pads sees 6.2–6.5 V (ss) during HBM, above the MIM **6 V operating rating**. Note that this is an operating rating, not a breakdown voltage; the open-source PDK gives no short-pulse ESD withstand voltage for the MIM. **Listed as a foundry confirmation item for Chapter 9.**

### 4.4 Three wiring errors caught by the Fable review

The first layout passed LVS and DRC, but the review computed resistances by hand from coordinates and found three problems:

| # | Problem | Before fix | After fix |
|---|---|---|---|
| 1 | The vdd18 pad and its 28 µm metal strap are **7 µm apart and not connected**; current detours through a thin wire to the clamp | 1.94 Ω | **0.12 Ω** |
| 2 | vddv reaches the clamp through only 8 µm of Metal4; the vtune diode returns current through the same line | 2.55 Ω | **0.15 Ω** |
| 3 | The vdd33 of the I/Q chain is a single 6 µm vertical line, so the I and Q paths see different voltage drops | 99 mV | **35 mV** |

Item 1 is **the same mistake made in Chapter 7**. Lesson: LVS only checks "is it connected", not "how wide is the connection".

### 4.5 New automatic check: pad-to-clamp resistance

`rcheck.py` builds a resistor network directly from the GDS metal (1–2 µm grid; Metal1–4 0.09 Ω/□, MetalTop 0.04 Ω/□), solves the resistance from each pad to its clamp, and compares it with the ESD budget. This check was added to `verify_v4.sh`, and all 12 paths are within budget.

### 4.6 Post-layout HBM (20 pads)

![HBM peak per pad](img/f_post_hbm.png)

| Pad | v3.1 | v4 typical/ss | Limit | Result |
|---|---|---|---|---|
| rfin pad | 8.88/9.20 V | 4.82/5.25 V | — | ✔ |
| rfin → LNA gate g1 | 6.19/6.37 V | 3.34/3.64 V | 6.5 V | ✔ |
| vdd18/vddv/vdd33 | — | 2.81/4.37/2.72 V | 6.5 V | ✔ |
| Four IF pads | 6.81 V (planned value) | 5.75–5.94/≤ 6.50 V | Junction 11 V; MIM 6 V | Junction ✔, MIM see 4.3 |
| lo1/lo2 | 6.81 V (planned value) | 5.70/6.27 V | Same as above | Same as above |
| vtune | 8.46 V (planned value) | 8.31/8.67 V | 10.5 V | ✔ |
| ibias (gate after Rs) | 5.27 V (planned value) | 4.60/4.99 V | 6.5 V | ✔ |

---

## 5. Layout: floorplan, routing parasitics, and compensation

### 5.1 Floorplan

![v4 floorplan](img/l_floorplan_v4.png)

- The 20 pads form one pad ring, with 40 µm reserved from the die edge for the seal ring.
- The LNA/bias/mixer I keep the v3.1 frame; **mixer Q is the mirror image of mixer I about the I/Q axis (y = 770 µm)**, and the LNA output splits in a T on the axis into two equal-length branches.
- The VCO, LO buffer, LPF, and Wilkinson divider move right as a group (to pull LS–LT1 apart).
- The Metal1 ground plane became a **mesh** (20 µm holes, 28 µm pitch), which solves the MSLOT slot rule and the poly density problem at once.

### 5.2 Routing parasitics cost 2 dB of gain

After layout was complete, the actual routing R, L, and C were added back into the I/Q chain:

| Corner | LO swing before → after | Conversion gain before → after |
|---|---|---|
| typical | 1.41 → 1.12 V | 25.07 → **23.72 dB** ✘ |
| ss 85 °C | 0.93 → 0.69 V | 18.68 → 14.58 dB |

Removing the routes one at a time to find the biggest culprit: the **buffer-to-mixer gate** routes i_op/i_on, 692/410 µm long (55/32 fF, and not equal in length), then the 520 µm from isobuf to RC-CR. The correct placement is to put each buffer right next to its own mixer and isobuf right next to the RC-CR. This requires rearranging the Q-side IF fan-out and three vertical bias lines, which is a floorplan-level change. **The author decided not to rearrange in this chapter**, used circuit compensation instead, and listed it as a known limitation.

### 5.3 Compensation: the problem is not in the LO

The intuition is "the swing dropped, so increase the swing". But sweeping the output load RDQ from 500 to 950 Ω changed the swing from 1.35 to 1.13 V while the **gain stayed at 23.9 dB**. Once the swing exceeds about 1.1 V, the mixer is already switching fully, and the gain no longer depends on the swing.

The real cause is in the RF path: the routing capacitance pulled the **LNA drain resonance** off, and the LNA gain fell from 21.84 to 20.45 dB. So the compensation changes two values:

- LNA drain trim capacitor CD: 0.10 → **0.065 pF** (pulls the resonance back to 3.6 GHz)
- Mixer R_DEG: 100 → **80 Ω**

Typical gain returns to 25.08/25.33 dB at a cost of only 0.2 mA. The price is linearity (IIP3 in Section 8).

### 5.4 Density fill

Fill shapes are generated with the PDK `fill_all.rb`, then this chapter's `fill_post.py` deletes the shapes that touch no-fill zones:

- Inductor marker (IND_MK) plus 20 µm
- Pads plus 20 µm
- MIM top electrode plus 2 µm
- RF/LO routes plus 10 µm
- I/Q region (x 800–1400, y 470–1070): only fill that is **mirror-paired about the I/Q axis** is placed, to keep the two paths symmetric

The fill is floating (not grounded) and kept hierarchical (arrays); otherwise the DRC does not finish.

| Layer | Minimum | Before fill | After fill | Result |
|---|---|---|---|---|
| Metal1 | 30% | 37.9% | 42.7% | ✔ |
| Metal2 | 30% | 12.3% | 32.4% | ✔ |
| Metal3 | 30% | 12.1% | 32.3% | ✔ |
| Metal4 | 30% | 18.1% | 36.4% | ✔ |
| Metal5/MetalTop | 30% | 12.7% | 26.3% | waiver |
| COMP | 25% | 1.1% | 19.0% | waiver |
| Poly2 | 14% | 0.35% | 3.1% | waiver |

All three waivers have the same cause: the eight inductors (each with 20 µm added) and the large passive devices take up so much area that the filler has no room to place shapes. This is common in RF chips; for a real tape-out, a waiver must be requested from the foundry (Chapter 9).

**Practical reminder**: the same main DRC takes 2.5–8 minutes on the unfilled version, but **5 hours on the filled version** (18,102 s), mostly spent on the via rules. Always do fill as the last step; if anything other than fill changes afterwards, verify on the unfilled version first.

### 5.5 Final layout

![v4 unfilled](img/l_chip_v4.png)

![v3.1 and v4 at the same scale](img/l_compare_v31_v4.png)

| Check | Unfilled | Filled |
|---|---|---|
| LVS | Match 214/0 | Match 214/0 |
| Main DRC (660 rules, including MSLOT) | 0 | 0 |
| Pad keep-out (20 µm) | 0 | 0 |
| Labels (101 nets) | No shorts/opens | Same |
| Pad → clamp resistance (12 paths) | All pass | (fill is floating, no effect) |

Final GDS: `gds/rx5g_top_v4_fill.gds`; unfilled version `gds/rx5g_top_v4.gds`.

---

## 6. Topic F: system NF and the Chapter 6 erratum

### 6.1 Method

The `.tran` of ngspice 45 has **no device noise**, so the noise of each device has to be injected with TRNOISE sources. What `nf_full.py` does:

- Each transistor and resistor is injected with a Norton noise source (PSD computed from the `.noise` operating point).
- 10 ps step, 8 random seeds, Welch averaging, divided by the exact source noise PSD.
- Validation: running the LNA alone, transient NF 2.883 dB vs `.noise` 2.864 dB, a 0.02 dB difference ✔.

### 6.2 Chapter 6 erratum

Chapter 6 said "the LNA noise is under-counted by 1.31 dB". **This conclusion is wrong**:

1. That 1.31 dB is actually the **random scatter of a single periodogram**: rerunning the same estimator several times gives 3.04 ± 1.91 dB.
2. What the Chapter 6 simulation measured is the ratio F_SSB/(1+r), which cannot be compared directly with the hand-calculated SSB 4.47 dB.
3. The image ratio r was measured at 3.72 GHz (IF 120 MHz), which is too low; at the correct IF, r = 0.625, not 0.469.

After the correction, the v3.1 system SSB NF (typical, R_DEG 180 Ω) = **7.08 dB**, against 6.99 dB by hand calculation; the two agree.

### 6.3 v4

For v4, the single-mixer proxy circuit (R_DEG 80 Ω, v4 ESD) gives **6.05 dB** (typical). The transient noise of the full two-path I/Q system has not been run yet (Section 9).

---

## 7. Reader question: the pad is so close to the devices; can it pass DRC?

A reader circled the third pad in the bottom row of the Chapter 7 layout: it almost touches the capacitor above it. Measurements:

- That pad is **vdd33**, and above it is the vdd33 decoupling MIM; the pad's Metal4 and the capacitor top electrode's Metal4 are the same shape (same net, connected on purpose).
- The MIM top electrode is only **0.25 µm** from the pad's Metal5, and the capacitor marker (CAP_MK) covers about 4 µm of the pad corner.
- The main DRC has **0 errors** here. The PDK has a separate `cup.drc` (circuits under pads), but it has only two width/spacing rules, CUP.2 and CUP.3.

So **it passes by the rules, but not in practice**: bonding and probing stress can damage a MIM or active device placed right next to a pad. A foundry's official pad cell usually carries its own keep-out, and the open-source deck has no such rule.

v4 therefore adds a **custom rule**: within 20 µm outside the pad opening, only the pad's own lead and the ESD diodes are allowed. `keepout_check.py` checks it, with 0 violations on 20 pads (enlarging the zone to 60 µm as a self-test catches 26,432 spots, confirming the script really does catch violations).

---

## 8. v4 specification summary

![15-corner gain and IRR](img/f_post_corners.png)

![LNA S11 and NF](img/f_post_lna.png)

| Item | Spec | v3.1 | v4 typical | v4 worst corner | Result |
|---|---|---|---|---|---|
| Die area | — | 1.99 mm² | 3.23 mm² | — | — |
| 15-corner lock | 15/15 | 15/15 | Locked | 15/15 (V_TUNE 0.59–1.11 V) | ✔ |
| Conversion gain I/Q | typical ≥ 25 dB | 25.10 | **25.84/26.12** | 17.35 (ss 85) | ✔ (typical) |
| LO swing (differential peak) | 1.145 V | 1.345 | 1.137/1.141 | 0.712 (ss 85) | ✘ |
| I/Q phase error | ≤ 3° | — | 0.24° | 2.16° | ✔ |
| IRR raw/corrected | ≥ 25 dB | — | 36.3/34.4 | 22.2 (ff 85)/19.7 (ss 85) | ✘ (2/15 corners) |
| LNA S11 (with k) | ≤ −10 dB | −10.66 | −12.76 | −9.66 (ff) | ✘ (short by 0.34 dB) |
| LNA NF (3.6 GHz) | At most 0.2 dB above v3.1 | 2.861 | 3.095 (+0.234) | 3.554 (ss) | ✘ (short by 0.03 dB) |
| LNA μ (1–8 GHz) | > 1 | 1.037 | 1.032 | 1.031 | ✔ |
| IIP3, lin_tb (ideal LO) | ≥ −11 dBm | −10.97 | −7.17 | −9.94 (ff −40) | ✔ |
| IIP3, full chain | ≥ −11 dBm | −13.63 | −14.41 | −18.50 (fs −40) | ✘ |
| LO leakage at RF pad | — | −24.9 dBm | **−36.6 dBm** | — | Improved by 11.7 dB |
| lo1/lo2 imbalance | — | 0.79 dB/−10.9° | 0.79 dB/−10.2° | — | Not improved |
| HBM rfin pad/g1 | g1 ≤ 6.5 V | 8.88/6.19 V | **4.82/3.34 V** | 5.25/3.64 V (ss) | ✔ |
| HBM MIM on IF/LO pads | 6 V (operating rating) | — | 5.70–5.94 V | 6.50 V (ss) | Foundry confirmation |
| System SSB NF | — | 7.08 dB | 6.05 dB (single-mixer proxy) | — | Reference |
| Current VDD18/VDDV/VDD33 | — | 3.55/9.27/3.04 mA | 3.5/9.3/31.5 mA | 51.4 mA total (ff −40) | — |
| DRC/LVS | 0 | 8 MSLOT | 0/match | — | ✔ |
| Density | Minimum per layer | 7 items short | Metal1–4 pass | MetalTop, COMP, Poly | waiver |

---

## 9. Items that did not meet spec: causes and fixes

The author's principle is to leave no open topics in this chapter, so every failed item states **why, how to fix it, and why it is not fixed in this chapter**:

| Item | Cause | Fix | Why not fixed here |
|---|---|---|---|
| Corner IRR (19.7 dB) | The RC product of a single-stage RC-CR varies ±20% with process, so the I/Q amplitude ratio swings between −2.4 and +2.2 dB; at ss 85 the low swing adds to it | Two-stage polyphase network, or off-chip digital correction | Architecture change |
| LO swing at ss 85 °C | Capacitance of the long routes + slow-corner current | Move the buffers next to the mixers (Section 5.2), or add 12 mA | The author decided not to rearrange the floorplan |
| Full-chain IIP3 | R_DEG lowered to 80 Ω to recover gain; two mixers share the LNA | Define the spec with lin_tb, or add a buffer at the LNA output to separate the two paths | A spec-definition issue; v3.1 fails too |
| LNA S11 ff (−9.66 dB) | Mutual coupling shifts the band by 0.5 dB at the ff corner | Fine-tune C_EX, or remove half a turn from L_G | Short by 0.34 dB; tune together in the Chapter 9 final verification |
| LNA NF +0.234 dB | 182 fF of the new ESD | Same as above | Same as above |
| lo1/lo2 imbalance | LT and Wilkinson divider coupling | Put the resonant inductor on the Wilkinson mirror axis | Floorplan rearrangement |
| Two RF routes (lnaout, bo) have insufficient fill spacing | The labels were taken as a power grid | Fix the label layer and rerun the fill | A rerun means a 5-hour DRC |
| Guard ring, Metal3/4 ground rails | Review suggestion (should do, not mandatory) | Chapter 9 | — |
| Full I/Q system NF | The device table of the noise tool is the single-mixer version | Extend `SYS_FETS` | Chapter 9 |

---

## 10. Summary: what this chapter taught

1. **LVS checks "is it connected", not "how wide is the connection".** The same vdd18 pad error was made twice, and only the second time was it automated with `rcheck.py`.
2. **Passing the rules is not the same as being practical.** The pad keep-out, the MIM ESD withstand voltage, and the density waiver are all things the open-source deck does not state.
3. **Passing before layout and losing 2 dB after layout is normal.** Estimate routing parasitics at floorplan time, not after drawing.
4. **Find the cause before compensating.** When the gain dropped, the intuition was to increase the LO swing; in fact the LNA resonance had been pulled off.
5. **The same spec can differ by 3 dB with a different measurement method.** The spec table must state the method.
6. **Re-verify old conclusions.** The 1.31 dB in Chapter 6 was statistical scatter, not a physical effect.
7. **Do fill last.** After fill, DRC went from a few minutes to 5 hours.

---

## 11. Chapter 9: final verification and the tape-out flow

Chapter 9 simulates a full tape-out flow with the final v4 design:

- Rerun all verification (including Monte Carlo and the full I/Q system NF).
- The items in the Section 9 table that can be fixed with small changes (S11, NF, guard ring, ground rails, fill spacing) are closed here.
- Tape-out checklist: seal ring, die edge, waiver requests (density), foundry confirmation items (MIM ESD withstand voltage), GDS delivery format, package and bonding diagram.

---

## Appendix: data and logs

- Plan and review: [PLAN_v8.md](PLAN_v8.md) (Chinese); stage-by-stage log: [PROGRESS_v8.md](PROGRESS_v8.md) (Chinese)
- Layout decisions and deviations: `data/layout_v4_notes.md`; layout review: `data/layout_v4_review.md`
- I/Q design log of the three rounds: `data/iq_summary.md`
- ESD: `data/esd_plan.md`, `data/esd_matrix_v31.*`, `data/post_v4_hbm.json`
- Mutual inductance: `data/k_matrix_v31.json`, `data/k_matrix_v4.json`
- Post-layout verification: `data/post_v4_summary.md`, `data/post_v4.json`
- Density: `data/density_v4.md`
- Check logs: `logs/` (LVS, DRC, keep-out, labels, resistance)
