# Chapter 6 (Extended Practice, beta): RX-5G v3 - Recover Gain, Calculate Noise, Add a Clamp, Shrink the Area

> English translation of the Chinese original (GUIDE_RX5G_v3.md), made with Claude. If anything differs, the Chinese version is authoritative.

At the end of Chapter 5, the v2 chip still had a few open items (Chapter 5, Section 12): the system gain was 0.2 dB short of the spec, the system NF had not been rerun, ESD had only the RF input diodes, and the chip had a large empty area. This chapter turns them into **v3**, and focuses on **understanding how the circuit maps to the layout**: every topic comes with a block model, a schematic, and a layout comparison.

| # | Topic | Method | Result |
|---|---|---|---|
| A | System gain 0.2 dB short | Sweep R_DEG 150-200 Ω and check IIP3 at three corners at the same time | R_DEG **200 → 180 Ω**, typical CG **25.12 dB** ✔ |
| B | System NF | Simulate v2, and hand-calculate with a Friis formula that includes image folding | Simulation 6.85 dB, hand calculation 6.99 dB, the gap is explained term by term |
| C | Rail clamp | Circuit simulation of an RC-triggered NMOS clamp (HBM, power-up, leakage) | BigFET 2000 µm: clamp node 3.92 V ✔ (layout left for Chapter 7) |
| D | Minimize layout area | Quantify the v2 floorplan → rearrange the LO chain → Fable review → LVS/DRC | **2.79 → 2.19 mm² (−21%)**, LVS match ✔ |
| E | Metal slotting and density | - | Postponed to Chapter 7 (only 3 MSLOT.1 left) |

> **Division of work in this chapter** (the author did it with Claude Code, and the author only reviewed): the plan, layout, and report were written by Opus 5.5. The plan, the first floorplan, and the first layout were each **reviewed once by Fable 5.2 (medium)**. Simulation automation (sweeps, corners, noise, clamp) was written and run by Sonnet, and post-layout verification was run in batches by Haiku. The review comments and the revision record are kept in Section 7 of [PLAN_v3.md](PLAN_v3.md).

---

## 0. Before You Start

### 0.1 Two working copies

```bash
# Main working copy: copied from v2, all simulations run here
cp -a /root/rx5g_ch5 /root/rx5g_ch6
# Layout working copy (without the 5.8 GB run/), so layout iterations do not disturb running simulations
mkdir -p /root/rx5g_ch6L/projects
rsync -a --exclude run/ /root/rx5g_ch6/projects/rx5g_student /root/rx5g_ch6L/projects/
```

Why two copies: the 15-corner simulation of topic A reads `lay/routes.json` (the route parasitics from the layout). If the layout were regenerated in the same copy at the same time, the simulation would read half-edited parasitics. After the layout is final, use `tools/sync_v3.sh` to sync it back to the main copy.

### 0.2 Tools in this chapter

| File | Topic | What it does |
|---|---|---|
| `tools/lin_tb.py`, `tools/rdeg_sweep.sh` | A | Two-tone IIP3 testbench (the v3 version sets R_DEG directly), sweeps 150-200 Ω × three corners |
| `tools/run_corners.sh`, `tools/corner_sys.py`, `tools/lock_summary.py` | A, D | Locked system simulation at 15 corner/temperature points, and the summary |
| `tools/nf_friis.py`, `tools/nf_decomp.py`, `tools/patch_nf_sys.py` | B | Friis hand calculation, noise decomposition, fixing the probe in `nf_sys.py` |
| `tools/clamp_tb.py` | C | HBM, power-up ramp, leakage, and capacitance of the clamp circuit |
| `tools/floorplan_fig.py` | D | Draws the floorplan from `area.json` |
| `tools/patch_v3_floorplan.py` | D | Rewrites the right half of `layout_top.py` (LPF, Wilkinson, pads, IF routes) |
| `tools/v3_build.sh`, `tools/run_lvs.sh`, `tools/chip_drc.sh` | D | Generate GDS, LVS, full-chip DRC |
| `tools/sync_v3.sh` | D | Syncs the final layout back to the main working copy |
| `tools/schem_ch6.py`, `tools/figs_ch6.py` | - | Block models, schematics, data plots |
| `tools/layout_png.py`, `tools/layout_figs_v3.sh`, `tools/compose_lay.py` | - | Layout screenshots of v2/v3 at the same scale |

---

## 1. The Block Model of the Whole System

First look at the block model of the whole chip, marked with what v3 changes:

![Block model of v3](img/b_system.png)

How to read this figure: the top row is the **signal path** (RF → LNA → mixer → IF), and the bottom row is the **local oscillator (LO) path** (VCO → buffer → low-pass filter → Wilkinson splits it into two outputs that leave the chip). Under each block is its contribution to the system specs: gain, noise, linearity. v3 changes three things: the mixer R_DEG (topic A), the VDD18 clamp (topic C, circuit level), and the floorplan of the right half (topic D).

---

## 2. Topic A: Recover the 0.2 dB of System Gain

### 2.1 The problem

The typical system conversion gain (CG) of v2 is 24.79 dB, and the spec is ≥ 25 dB. In Chapter 5 we added a 200 Ω source degeneration resistor R_DEG to the mixer for linearity, and it is the main source of gain loss.

### 2.2 Theory: what R_DEG buys

![Mixer: R_DEG sits between the two tails](img/s_mixer_rdeg.png)

R_DEG sits between two separate tails. For a differential signal, each side sees R_DEG/2 of source degeneration:

g_m,eff ≈ g_m / (1 + g_m·R_DEG/2)

The larger R_DEG is, the lower the gain, but the large-signal nonlinearity of the transistors is "flattened," so IIP3 is better. This is a **knob**, and we must find a position between two specs.

Another option is to add an amplifier stage at IF. In the Fable review, it pointed out that adding a whole stage for 0.2 dB (area, power, and it could become a new linearity bottleneck) is not worth it. So this chapter sweeps only R_DEG, and the IF amplifier is only explained.

### 2.3 The sweep

```bash
bash tools/rdeg_sweep.sh        # 150-200 Ω, every 10 Ω, IIP3 at typical / ss 85 °C / ff −40 °C
```

![R_DEG sweep](img/f_rdeg.png)

| R_DEG | Gain (testbench) | IIP3 typical | IIP3 ss 85 °C | IIP3 ff −40 °C |
|---|---|---|---|---|
| 150 Ω | 23.82 dB | −10.01 dBm | −9.21 | **−11.72 ✘** |
| 160 Ω | 23.59 | −9.81 | −9.08 | **−11.46 ✘** |
| 170 Ω | 23.37 | −9.61 | −8.95 | **−11.21 ✘** |
| **180 Ω** | **23.16** | **−9.42** | **−8.83** | **−10.97** |
| 190 Ω | 22.96 | −9.24 | −8.72 | −10.75 |
| 200 Ω (v2) | 22.76 | −9.07 | −8.61 | −10.53 |

(The testbench uses an ideal LO, so its gain is lower than the full system. The IM3 slope is 3.01 at every point, and the 200 Ω row agrees with Chapter 5, which shows the testbench was not broken.)

**The limiting condition is at ff −40 °C**: at the cold, fast corner the transistor g_m is largest, so the degeneration effect is relatively weakest and IIP3 is worst. Below 170 Ω it drops under −11 dBm. At 190 Ω the gain cannot reach 25 dB. So the answer is **180 Ω**, and ff −40 °C has only **0.03 dB of margin**. This must be written honestly in the spec table.

### 2.4 Confirm with the full system

```bash
RX5G_WORK=/root/rx5g_ch6 TAG=v3r180 bash tools/run_corners.sh
```

| | v2 (200 Ω) | v3 (180 Ω, v2 layout) |
|---|---|---|
| typical 27 °C CG | 24.79 dB | **25.12 dB** ✔ |
| Lowest / highest CG of 15 corners | 19.42 / 27.95 dB | 19.68 / 28.37 dB |
| Lock | 15/15 | 15/15 |

> **What we learned**: when one resistor value affects two specs, look at **both** specs across corners. If you look only at typical, 150 Ω looks best.

---

## 3. Topic B: System Noise Figure

### 3.1 Why we cannot just apply Friis

The textbook Friis formula is F = F₁ + (F₂ − 1)/G₁. Applying it directly goes wrong twice:

![Cascade of SSB NF: the image band is also converted to IF](img/b_nf_friis.png)

1. **Image folding**: this is a single mixer (no I/Q), so an LO of 3.6 GHz converts both 3.5 GHz (signal) and 3.7 GHz (image) to 100 MHz. The image frequency is still inside the LNA band, so the LNA noise at the image frequency is also converted in. The single-sideband (SSB) NF needs an extra factor of (1 + r), where r is the gain ratio of the image to the signal. Here r = 0.469 (signal CG 24.59 dB, image 21.30 dB).
2. **The interface is not 50 Ω**: the LNA output connects straight to the mixer gate (high impedance), not to 50 Ω. So we must use the **voltage gain** from the LNA to the mixer gate (23.8 dB) to refer the mixer noise, not S21 (4.7 dB). If we use the wrong one, the hand calculation gives 16.9 dB.

### 3.2 Results

![Step-by-step accumulation of NF](img/f_nf_steps.png)

| Step | NF |
|---|---|
| LNA alone (S-parameter simulation) | 2.80 dB |
| + image folding | 4.47 dB (+1.67) |
| + mixer | **6.99 dB** (hand calculation, range 6.45-7.46, depending on how LO switch noise is counted) |
| Simulation (transient noise) | **6.85 dB** (spread of +1.4 / −2.1 dB) |

### 3.3 They agree, but look at why

The simulation and the hand calculation differ by only 0.14 dB, which looks great. But taken apart, it is **two errors canceling each other**:

- The transient noise simulation undercounts the LNA noise: the LNA chain simulation gives 3.16 dB, the hand calculation 4.47 dB (1.31 dB less).
- The mixer contribution is larger in simulation than in the hand calculation (2.77 versus 2.20 dB).
- If the LNA noise were fully included, the simulation should give about 7.46 dB.

> **What we learned**: when the simulation and the hand calculation "just match," check them apart even more carefully. Writing "the gap can be explained term by term" in a report is more honest than writing "error < 0.5 dB." After v3 lowers R_DEG, the mixer gain rises slightly and NF gets slightly better. We did not rerun it in this chapter (listed as a Chapter 7 item).

---

## 4. Topic C: Rail Clamp

### 4.1 Where the ESD current goes

In Chapter 5 we added two diodes on the RF pad. A positive ESD current flows through the pd2nw diode to VDD18. The problem is that **there is no path between VDD18 and GND**. The current can only flow into the circuits and decap on VDD18, and the voltage rises very high.

![ESD current path: the clamp is placed next to the diode (near) or at the end of the supply riser (far)](img/b_esd_path.png)

### 4.2 How the RC-triggered clamp works

![RC-triggered NMOS clamp](img/s_clamp.png)

- Normally (the supply rises slowly): the capacitor C charges along with it, the RC node is close to VDD, and after an odd number of inverters the gate of BigFET is low, so the clamp is off.
- During an ESD event (rising within 10 ns): the RC (0.7 µs) cannot react in time, the RC node is still low, the gate of BigFET is pulled high, the big transistor turns on, and it discharges the current to GND.

So the RC time constant must be **long enough** to keep the clamp on during the ESD event (about 150 ns), and **short enough** that normal power-up (10 µs or more) does not trigger it by mistake.

### 4.3 Simulation

Device premise: GF180MCU **has no 1.8 V devices**. This project uses 3.3 V devices throughout, and VDD18 is only a 1.8 V supply running on 3.3 V devices. The PDK does not give a transient limit for the gate oxide, so this chapter assumes **6.5 V** (only the junction breakdown voltages are given: pd2nw 10.5 V, nd2ps 11 V).

Also, the Fable review caught a problem in the v2 layout: the metal strip from the diode to VDD18 is only a **2.5 µm wide Metal4**, about 8 Ω, and 1.33 A through it drops several volts. We include it in the simulation.

![Clamp simulation results](img/f_clamp.png)

| BigFET width | Clamp node peak (2.5 µm strip / 20 µm strip, clamp next to the diode) | Peak current at 10 µs power-up | Leakage (ff 85 °C) |
|---|---|---|---|
| No clamp | 10.5 V (stopped only by diode breakdown) | - | - |
| 1000 µm | 5.32 / 5.56 V | 3.2 µA | 0.14 µA |
| **2000 µm** | **3.76 / 3.92 V** | **5.7 µA** | **0.28 µA** |
| 4000 µm | 2.48 / 2.48 V | 10.9 µA | 0.55 µA |

We choose **2000 µm**: it has 2.6 V of margin from 6.5 V, and the leakage is far below 1 µA. A 1 µs hot plug turns it on briefly, and then it recovers to nanoamp-level leakage. The estimated area is about 0.0054 mm² (0.25% of the die).

### 4.4 An honest note

- The PDK models have no snapback and no thermal effects, so this is only a **circuit-level trend check**.
- Only one discharge combination was simulated (RF pad to GND). The vdd33, vddv, IF, vtune, and ibias pads have no protection, and CDM is not covered.
- The clamp layout (multi-finger BigFET, 280 kΩ resistor, LVS) and widening the Metal4 strip would touch the diode area next to the RF pad, so they are left for Chapter 7. So the v3 spec table says "clamp: circuit verified" and **does not write ESD ✔**.

---

## 5. Topic D: Minimize the Layout Area (Focus of This Chapter)

### 5.1 First quantify: where is the empty space

![Floorplans of v2 and v3 (drawn from the area.json written by the generator)](img/fp_v2_v3.png)

The v2 die is 1860 × 1500 µm = 2.79 mm², but all blocks together add up to only about 1.08 mm², so the **utilization is 39%**. The largest empty area is at the bottom right: to the right of the mixer and below the Wilkinson, about 0.4 mm². The reason is that the LO chain (buffer → LPF → Wilkinson) runs all the way to the right along x, the two Wilkinson arms are stacked up and down, and the two sets of LO pads are pulled to the far right of the top and bottom edges.

### 5.2 First draft and review

The flow of this step is: **Opus draws the first floorplan → Fable reviews → fix → only then change the generator**.

The idea of the first draft: move the LPF below the buffer, move the Wilkinson to the upper right, put the LO pads on the right edge, and make the die 1460 µm wide. The Fable review pointed out three problems:

1. The output capacitors of the Wilkinson plus the right-edge pads do not fit in 1460 µm.
2. The LO path goes "down and then folds back up," adding about 0.8 mm of MetalTop route.
3. The Wilkinson is too close to the VCO inductors (86 µm; v2 had 452 µm).

It suggested **"the LO chain goes straight down"**: the LPF is below the buffer, the Wilkinson is **turned horizontal** at the bottom right, the LO pads are on the bottom edge, and the IF pads move to the right edge. The width is still 1460 µm, but the LO path is shorter than in v2.

### 5.3 Implementation: hard-coded coordinates

Almost all coordinates in this generator (`layout_top.py`) are hard-coded numbers. So the strategy is to **change only the right half and not change a single coordinate in the left half**, and:

- First do not shrink the die (keep 1860 µm). After the change, run LVS, and shrink only when it is correct.
- Run LVS at every step (about 70 seconds), and run DRC (about 5 minutes) last.

```bash
cp layout_top.py layout_top_v2.py
python3 <tutorial>/tools/patch_v3_floorplan.py layout_top.py 1460
RX5G_WORK=/root/rx5g_ch6L bash <tutorial>/tools/v3_build.sh
RX5G_WORK=/root/rx5g_ch6L TAG=v3 bash <tutorial>/tools/chip_drc.sh main
```

How the Wilkinson is placed: the two arms sit side by side, and the left arm is mirrored so that the **outer leads (outputs) of the two arms meet in the middle**. R_ISO sits between the two outputs, and the outputs go straight down to the pads.

![The v3 Wilkinson: the outputs of the two arms meet in the middle, R_ISO is in the center, and the G-S-G-S-G pads are below](img/l_wilk_v3.png)

The cost is that the **inputs** of the two arms are at the upper outside corners, and the shared input node fo becomes a trunk about 400 µm long. In the second Fable review (looking at the real layout), it judged this trade-off acceptable: a fully symmetric output side matters more than a symmetric input side, and the input asymmetry is estimated to cause 1-2° of phase difference and < 0.1 dB of amplitude difference.

### 5.4 Layout comparison

![Whole chip: v2 and v3 (same scale, Metal1 ground fill hidden)](img/l_chip_v2_v3.png)

![LO chain: v2 runs straight to the right, v3 folds down](img/l_lo_v2_v3.png)

![Change of area](img/f_area.png)

| Item | v2 | v3 |
|---|---|---|
| Die | 1860 × 1500 µm = 2.79 mm² | **1460 × 1500 µm = 2.19 mm²** |
| Utilization | 39% | 49% |
| Pads | 21 (two LO GSG sets on the top and bottom edges) | 19 (one LO GSGSG set on the bottom edge, IF on the right edge) |
| Minimum inductor spacing | L_T1-L_T2 24 µm | Unchanged; Wilkinson two arms 70 µm (v2 66 µm) |

### 5.5 Verification

**LVS**: matched on the first try (all 65 groups matched), and again after the die was shrunk.

**DRC**: the first run gave 5 errors: 3 MSLOT.1 (wide metal not slotted, already in v2) and **2 M1.1 (Metal1 width too small)**. The M1.1 errors are next to R_ISO: between the edge of the ground fill and the Metal1 of the resistor, a 0.05 µm thin gap was left. The fix is to add a 3 µm keep-out ring around the resistor so the fill pulls back. After the fix only 3 MSLOT.1 remain.

> This is a very typical layout error: **automatic fill** fills every place not marked as a "keep-out." If you forget the keep-out for a newly placed device, the fill grows right up to it and leaves thin gaps.

**Post-layout simulation**:

```bash
bash tools/sync_v3.sh                 # final layout → main working copy
bash tools/post_v3_corners.sh         # 15 corners (reads the v3 routes.json)
bash tools/post_v3_lna_lin.sh         # LNA at six corners, IIP3 at three corners
bash tools/post_v3_vco.sh             # VCO tuning range
```

![System gain at 15 corners: v2 layout and v3 layout (both R_DEG 180 Ω)](img/f_corners_v3.png)

| Item | v2 layout (R_DEG 180 Ω) | v3 layout (R_DEG 180 Ω) |
|---|---|---|
| 15-corner lock | 15/15 | **15/15** |
| CG lowest / highest | 19.68 / 28.37 dB | 19.65 / 28.33 dB |
| CG difference per corner | - | **−0.04 to +0.06 dB** |
| LO amplitude | - | Difference < 0.002 V |
| LNA worst S11 at six corners (3.3-3.8 GHz) | −10.7 dB | −10.7 dB |
| LNA typical NF @ 3.5 GHz | 2.80 dB | 2.80 dB |
| IIP3 typ / ss 85 °C / ff −40 °C | −9.42 / −8.83 / −10.97 dBm | Same (the testbench has no routes, so this is circuit level) |
| VCO tuning range (V_TUNE 0-1.8 V) | - | typ 3.47-3.93, ss 3.37-3.78, ff 3.57-4.08 GHz, all cover 3.600 GHz |

**The area shrank by 21%, and the signal path performance hardly changed.** The reason is that this time we moved only the **output section** of the LO chain (LPF, Wilkinson, pads). The LO of the mixer is taken directly from the VCO resonator, so it does not depend on the routes after the buffer. The VCO, LNA, and mixer themselves were not moved. What can really change is the power and matching of lo1/lo2 leaving the chip. The current testbench does not measure it, so it is listed as a Chapter 7 item.

### 5.6 Why we stopped at 2.19 mm²

The die width is now blocked by "the two Wilkinson arms + the right-edge pads." To shrink further we can only cut the height. To reach 2.0 mm², we would have to move away the row of vdd18 decaps above the LNA and move the whole row of top-edge pads down by about 130 µm. This touches the LNA supply network, and S11 and NF would need to be verified again. The must-have goal of v3 (≤ 2.2 mm²) is reached, and this step is left for Chapter 7.

---

## 6. v3 Spec Summary

| Spec | Target | Chapter 4 | v2 | v3 | |
|---|---|---|---|---|---|
| Band S11 < −10 dB (3.3-3.8 GHz, six corners) | All covered | ff corner does not cover 3.3 GHz | Worst −10.7 dB | Worst −10.7 dB | ✔ |
| LNA NF (typical) | - | 2.57 dB (no ESD) | 2.80 dB | 2.80 dB | |
| System CG (typical 27 °C) | ≥ 25 dB | 28.8 dB | 24.8 dB ✘ | **25.12 dB** | ✔ |
| System CG (worst of 15 corners) | - | −8.4 dB | 19.4 dB | 19.65 dB | ✔ |
| IIP3 (typical) | ≥ −11 dBm | −14.8 dBm | −9.1 dBm | −9.42 dBm | ✔ |
| IIP3 (worst corner ff −40 °C) | ≥ −11 dBm | - | −10.5 dBm | −10.97 dBm | ✔ (margin 0.03 dB) |
| System SSB NF (typical) | - | - | - | 6.85 dB (simulation, v2) / 6.99 dB (hand calculation) | Reference |
| LO lock (15 corners) | All | - | All | All | ✔ |
| ESD | Yes | None | RF dual diodes | RF dual diodes + VDD18 clamp (circuit verified) | Partial |
| Die area | ≤ 2.2 mm² | 2.79 mm² | 2.79 mm² | **2.19 mm²** | ✔ |
| LVS / DRC | clean | LVS-lite | match / 4 MSLOT | match / 3 MSLOT | ✔ (MSLOT left for fill) |

---

## 7. Summary: What This Chapter Taught

| Topic | What we learned |
|---|---|
| A | When one device affects two specs, look at both **across corners**. The limiting condition is often at the coldest, fastest corner |
| B | The Friis formula must match the real interfaces (voltage gain, image folding). When the simulation and the hand calculation just match, check them apart even more carefully |
| C | ESD is a **complete current path**, and even a 2.5 µm wide metal strip on the path is a device. The RC time constant must satisfy both "on during ESD" and "no false trigger at power-up" |
| D | To shrink area, first **quantify the empty space**. In a generator with hard-coded coordinates, change only one side and run LVS at every step. With automatic fill, remember to give new devices a keep-out |
| Review | Having another model review the plan and layout caught errors that are easy to miss yourself: "GF180 has no 1.8 V devices," "a power-up ramp at the same order as RC will surely trigger falsely," "the spacing rule is stricter than the current state," and "the LO path folds back" |

---

## 8. Not Done Yet (Topics for Chapter 7)

1. **Clamp layout**: multi-finger BigFET, 280 kΩ resistor, inverter chain. At the same time, widen the Metal4 strip from the diode to VDD18 to 20 µm and place the clamp next to the RF pad.
2. **2.0 mm²**: move away the vdd18 decaps, move the top-edge pads down, and verify the LNA again.
3. **MSLOT slotting and density fill**: the fill must avoid the inductors, otherwise the lumped model of the inductors no longer holds.
4. **System NF at R_DEG 180 Ω**, and including the full LNA noise in the transient noise simulation.
5. **Output power and matching of lo1/lo2**: after the Wilkinson moved, CW and CF2 may need small tuning. Inductor mutual coupling needs electromagnetic simulation.
6. **I/Q mixer** (Chapter 5, topic 6): an architecture revision.

---

## Appendix: Simulation Records of This Chapter

| Record | Content |
|---|---|
| `data/rdeg_sweep.jsonl`, `logs/rdeg_sweep.log` | Topic A: R_DEG sweep |
| `data/corner_lock.jsonl`, `logs/corners_v3r180_summary.txt` | Topic A: 15 corners at R_DEG 180 Ω (v2 layout) |
| `data/nf_v2.json`, `data/nf_decomp_v2.json` | Topic B: system NF and decomposition |
| `data/clamp_*.json`, `logs/clamp_*.log` | Topic C: clamp |
| `data/area_v2.json`, `data/area_v3.json` | Topic D: block areas |
| `lvs/report.txt`, `logs/chip_drc_v3_main.*` | Topic D: LVS, DRC |
| `data/post_v3.json`, `logs/post_v3_*.log` | Topic D: post-layout simulation |
| `gds/rx5g_top_v3.gds` | v3 layout |
