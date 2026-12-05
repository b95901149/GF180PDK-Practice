# Chapter 3 (Advanced): RX-5G LNA Design in Practice: From Theory and the PDK to Optimization

> English translation of the Chinese original (GUIDE_LNA_Design.md), made with Claude. If anything differs, the Chinese version is authoritative.

The earlier chapters took a ready-made LNA, simulated it, drew its layout, and ran DRC/LVS. This chapter asks a more basic question: **how was each component value of this LNA decided?** Why is M1 200 µm? Why is L_S only 0.56 nH? Why is there an extra 0.13 pF capacitor between gate and source? What did the designer do to push the gain and noise to where they are now?

> **First, where this LNA comes from.** It was not designed in this tutorial. It is the LNA of the `projects/rx5g_student` project in this repo (an n78-band receiver front end). The design values are in that project's `design.py`. The tuning process is kept in `tune_lna.py`, `opt_lna.py`, and the optimization logs in `reference/data/`. The post-layout fixes are in `report/rx5g_system_report_v1.1`.
>
> What this chapter does is this: **it rebuilds the design process from those scripts and logs, and "re-runs the experiment" for every design decision.** We wrote a small lab, `tools/lna_lab.py`. It takes the final LNA netlist and changes one thing at a time (for example, L_S up 25 %, L_G replaced by an ideal inductor, the cascode transistor removed), then re-runs the S-parameters and noise. All figures and numbers in this chapter were re-simulated with ngspice in WSL (`tools/experiments.py`, about 1 minute). They are not copied. Where we cite the original project's records, we say so.

This chapter is for students who have finished the first two chapters and taken an introductory microwave systems course (S-parameters, Smith chart, noise figure, impedance matching).

---

## 1. Specifications and Architecture

### 1.1 Specifications

| Item | Target | Note |
|---|---|---|
| Band | 3.3–3.8 GHz (5G NR n78), center 3.5 GHz | |
| Input matching S11 | < −10 dB over the whole band | The antenna side is 50 Ω |
| Noise figure NF | < 3 dB | Receiver sensitivity is mostly set by the first stage (Friis formula) |
| Gain | As high as possible, but judged together with NF and stability | In the original project the load is the mixer gate, not 50 Ω |
| Stability | Unconditionally stable over the whole band (Rollett K > 1) | |
| Supply and power | 1.8 V, a few mA | |
| Process | GF180MCU, nfet_03v3 | fT is only a dozen GHz or so, the biggest limit of this design |

### 1.2 Why "inductive source degeneration plus cascode"

![LNA circuit (values taken from design.py of the original project)](img/p_sch_lna.png)

The LNA input must do two things at once: **the input impedance is 50 Ω** (good S11), and **the noise is low** (good NF). A comparison of common approaches:

| Architecture | How it gets 50 Ω | Noise | Verdict |
|---|---|---|---|
| A 50 Ω resistor directly at the gate | The resistor itself | The resistor's thermal noise adds directly, NF ≥ 3 dB | Too noisy |
| Common gate | 1/gm = 50 Ω | The theoretical NF limit is about 2–3 dB, and gm is locked | Used for wideband |
| Resistive feedback | The feedback resistor | Medium | Used for wideband |
| **Inductive source degeneration** | **gm·L_S/C_gs, a "noiseless" real part** | **Lowest** | **The standard solution for narrowband LNAs** |

The key of inductive source degeneration: looking into the gate of the transistor, you see a capacitor (a purely imaginary impedance). When an inductor L_S is added at the source, the input impedance **grows a real part** of size ω_T·L_S. An ideal inductor produces no noise, so it can "create" 50 Ω without adding noise. A gate inductor L_G then cancels the remaining capacitance (series resonance), and the matching is done.

M2 (the cascode) sits on top of M1. Its role is explained by experiment in Section 7.

---

## 2. Hand Calculation as a Starting Point: Design Formulas vs. Simulation

### 2.1 The formulas

Treat M1 as "gate-source capacitance plus transconductance gm". The input impedance is:

```text
Zin = jω(L_G + L_S) + 1/(jω(C_gs + C_EX)) + ω_T·L_S        ω_T = gm / (C_gs + C_EX)
```

- **The real part** ω_T·L_S must equal 50 Ω (for good S11).
- **The imaginary part** is zero at ω0 = 1 / √((L_G + L_S)(C_gs + C_EX)). This sets the center frequency of the match.
- C_EX is a capacitor added externally between gate and source. Section 5.2 explains why.

### 2.2 Reading the device parameters from simulation

Before it runs the S-parameters, `lna_lab.py` first does a DC operating point and reads the M1 parameters directly (3.5 GHz design point):

| Parameter | Value | Source |
|---|---|---|
| I_D | 3.563 mA | Operating point |
| gm | 21.51 mS | Operating point |
| C_gs (including overlap capacitance) | 262 fF | Operating point cgg + cgso + cgdo |
| C_EX | 130 fF | Design value |
| f_T (with C_EX) | 8.73 GHz | gm / 2π(C_gs + C_EX) |
| f_T (transistor alone) | 13.1 GHz | gm / 2π C_gs |
| Power | 6.4 mW | 1.8 V × I_D |

### 2.3 Formula vs. simulation

| Quantity | From formula | Full simulation | Where the difference comes from |
|---|---|---|---|
| Matching center frequency (imaginary part = 0) | 3.71 GHz | 3.69 GHz | Almost the same |
| Real part of input impedance | ω_T·L_S = 30.7 Ω | 38.9 Ω | The extra 8 Ω comes from **losses in series in the input path**: 9.5 Ω of L_G, 4.3 Ω of gate resistance, 2.6 Ω of L_S (further corrected by frequency and parasitics) |
| S11 minimum | — | −18.3 dB @ 3.73 GHz | −14.5 dB at 3.5 GHz, and the −10 dB bandwidth is 3.26–4.26 GHz |

![Baseline design: S-parameters, NF, input impedance](img/e0_baseline.png)

![S11 on the Smith chart (the dashed circle is −10 dB)](img/e0_smith.png)

**The first lesson from practice**: the textbook formula considers only the intrinsic transistor. In reality, the resistance of the on-chip inductors also "contributes" part of the 50 Ω, **but it is noisy**. This lets the designer reach the match with a smaller L_S, and the price is noise (the noise budget in Section 6 shows this account). So the formula is only a **starting point**. The final design must converge through simulation and optimization.

---

## 3. The Transistor: Size, Fingers, and Bias

### 3.1 Why W = 200 µm and L = 0.28 µm

| Choice | Reason |
|---|---|
| L = 0.28 µm (minimum) | Highest f_T. A longer L lowers both gm and f_T (Chapter 1, mos_quick exercise 1) |
| W = 200 µm | W sets C_gs. If it is too small, C_gs is small and a very large L_G is needed (on-chip inductors have poor Q and large area). If it is too large, C_gs is large and ω_T drops. At the same current gm/I_D is high, but the input Q becomes too low. The classic "power-constrained noise optimization" (Shaeffer & Lee) gives the lowest NF when the input network Q is about 4 |
| 10 fingers × 2 devices (10 µm each) | Lowers the **gate resistance**. The gate resistance formula is R_g = R_□·W_f /(3·L·n_f·m)= 7.3 × 10 /(3 × 0.28 × 10 × 2)= **4.3 Ω**, which is `Rm1g` in the netlist |

Checking the input network Q with this design's numbers: Q_in = 1 /(ω·R_s·(C_gs + C_EX))= 1 /(2π × 3.5 GHz × 50 Ω × 392 fF)≈ **2.3** (≈ 3.5 if only C_gs is counted). This is a bit lower than the textbook value of 4. Adding C_EX widens the matching bandwidth, a trade-off made to cover the whole n78 band.

### 3.2 Bias: the current mirror

The gate bias V_B of M1 is made by a current mirror. A reference current I_B = 100 µA flows into a diode-connected transistor (MR1) with W = 5 µm. M1 is 200 µm, a ratio of 40, ideally 4.0 mA. The actual value is 3.56 mA (the two have different V_DS, and the M1 source has the resistance of L_S). V_B is sent to the gate through the 10 kΩ R_BG.

**Changing I_B changes the LNA current.** Below are the results of experiment E4:

![Effect of current on NF, gain, and matching](img/e4_bias.png)

| I_B | I_D | Power | NF | S21 | S11 |
|---|---|---|---|---|---|
| 50 µA | 1.91 mA | 3.4 mW | 2.76 dB | 4.4 dB | −12.8 dB |
| 75 µA | 2.75 mA | 4.9 mW | 2.48 dB | 5.7 dB | −13.8 dB |
| **100 µA** | **3.56 mA** | **6.4 mW** | **2.35 dB** | **6.5 dB** | **−14.5 dB** |
| 125 µA | 4.36 mA | 7.8 mW | 2.26 dB | 7.0 dB | −14.9 dB |
| 150 µA | 5.14 mA | 9.3 mW | 2.21 dB | 7.3 dB | −15.2 dB |

Doubling the current (3.4 → 6.4 mW) improves NF by 0.41 dB. Adding another 45 % (to 9.3 mW) improves it by only 0.14 dB more. This is **diminishing returns**. 3.5 mA is the point chosen between power and noise. Note that S11 also changes: the current changes gm, which changes ω_T·L_S, so **bias is not an independent knob**.

---

## 4. Passive Components: What the PDK Gives and What It Does Not

### 4.1 Components the PDK provides

| Component | PDK device | Value in this design | Reason |
|---|---|---|---|
| C_IN (DC block) | MIM 2 fF/µm² | 3.0 pF (38.7 µm square) | Its impedance at 3.5 GHz is only 15 Ω, small enough to be absorbed by the matching network. A larger one adds area and capacitance to ground |
| C_EX | MIM | 0.13 pF (8.1 µm square) | See Section 5.2 |
| C_D, C_C | MIM | 0.21 pF, 0.70 pF | Fine tuning of the drain resonance, coupling to the mixer |
| C_DL | MIM | 7 pF (59 µm square) | Local decoupling of the cascode gate (Section 9) |
| R_BG | ppolyf_u_1k (about 1 kΩ/□) | 10 kΩ | High-resistance poly takes little area. 10 kΩ is far larger than the input impedance, so its thermal noise is almost entirely bypassed (only 0.03 % in the noise budget) |

Besides the nominal value, a MIM capacitor also has a **parasitic capacitance from the bottom plate to the substrate**. The original project adds a small capacitor next to every MIM to model it (names like `Ccinbp` in the netlist). The PDK's SPICE model itself does not include this.

> This project uses MIM option A (`cap_mim_2f0_m2m3_noshield`, Metal2/Metal3). Chapter 2 explained that for real tape-out you must match the wafer variant (the local PDK is variant D, MIM option B). After switching to the Metal4/Metal5 MIM, the parasitic capacitance to the substrate becomes smaller and the design needs to be re-tuned.

### 4.2 What the PDK does not have: spiral inductors

The GF180MCU PDK **has no inductor device**. The three inductors (L_G, L_S, L_D) are square spirals the designer draws in the top metal. Two classic models then build the SPICE subcircuit (`projects/rx5g_student/spiral.py`):

- **Inductance**: the modified Wheeler formula (Mohan et al., JSSC 1999), computed from the number of turns n, line width w, spacing s, and outer diameter d_out.
- **Loss and parasitics**: the Yue–Wong single-π model (JSSC 1998): series resistance (including the skin effect at 3.5 GHz), capacitance between turns, oxide capacitance to the substrate, and silicon substrate loss.
- **Conductors**: Metal5 (11 kÅ thick, 0.040 Ω/□) in parallel with Metal4, and Metal3 as the underpass. The resistance values are taken directly from the sheet resistance in the PDK model file.

So `ind_lg` in the netlist is not an ideal inductor. It is:

```text
Ls p1 m 4.13262e-09      ← low-frequency inductance
Rs m p2 9.5307           ← series resistance at 3.5 GHz (including skin effect)
Cs p1 p2 7.7472e-15      ← capacitance between turns
Cox / Rsi / Csi          ← parasitics and loss through the oxide to the silicon substrate
```

![Design space of spiral inductors (w = 10 µm, s = 2 µm); the stars are the three chosen ones](img/e7_spiral.png)

| Inductor | Turns | Outer diameter | L (low frequency) | L_eff @3.5 GHz | Q @3.5 GHz | Self-resonant frequency |
|---|---|---|---|---|---|---|
| L_G | 3.5 | 223.5 µm | 4.13 nH | 5.02 nH | 7.8 | 8.6 GHz |
| L_S | 1.5 | 132.5 µm | 0.56 nH | 0.59 nH | 4.7 | 43.7 GHz |
| L_D | 3.5 | 207.0 µm | 3.63 nH | 4.24 nH | 7.8 | 9.6 GHz |

Three things to notice when reading the figure:

1. **L_eff is larger than the low-frequency L** (L_G: 4.13 → 5.02 nH). Near the self-resonant frequency, the parasitic capacitance makes the effective inductance larger. **Matching uses L_eff**, so a hand calculation with the low-frequency value is off.
2. **Q is only 5–8.** The top metal is only 1.1 µm thick. This is typical for GF180, and it is the main limit on this design's NF (Section 6).
3. **The line-width trade-off** (L_G fixed at 4.13 nH):

| Line width | Outer diameter | Q | Self-resonant frequency |
|---|---|---|---|
| 6 µm | 190.5 µm | 5.8 | 11.9 GHz |
| 8 µm | 207.5 µm | 6.9 | 9.9 GHz |
| **10 µm** | **223.5 µm** | **7.8** | **8.6 GHz** |
| 12 µm | 239.0 µm | 8.3 | 7.6 GHz |
| 15 µm | 261.0 µm | 8.7 | 6.6 GHz |

A wider line has less resistance and higher Q, but the area and the capacitance to the substrate grow, and the self-resonant frequency drops (the closer it is to 3.5 GHz, the less stable L_eff becomes). 10 µm is the point where Q starts to saturate and the self-resonant frequency still has a 2.5× margin.

> This inductor model is a formula estimate and **has not been verified by electromagnetic simulation or measurement**. Before real tape-out, extract it with an EM tool (for example openEMS, Sonnet, or ADS Momentum), or put separate inductor test structures on the same chip, measure them, and correct the model.

---

## 5. Input Matching: One Knob at a Time

### 5.1 L_S sets the real part

Experiment E1: change only the inductance of L_S (everything else fixed).

![L_S sweep: S11 curves and Re{Zin} at 3.5 GHz](img/e1_ls.png)

| L_S | Re{Zin} @3.5 GHz | S11 @3.5 GHz | NF | S21 | S11 < −10 dB bandwidth |
|---|---|---|---|---|---|
| 0.34 nH (×0.6) | 29.9 Ω | −11.1 dB | 2.34 dB | 7.1 dB | 3.41–4.09 GHz |
| 0.45 nH (×0.8) | 33.4 Ω | −12.8 dB | 2.34 dB | 6.8 dB | 3.33–4.18 GHz |
| **0.56 nH (design)** | **37.1 Ω** | **−14.5 dB** | **2.35 dB** | **6.5 dB** | **3.26–4.26 GHz** |
| 0.70 nH (×1.25) | 41.7 Ω | −16.5 dB | 2.36 dB | 6.1 dB | 3.21–4.34 GHz |
| 0.84 nH (×1.5) | 46.4 Ω | −17.4 dB | 2.37 dB | 5.8 dB | 3.18–4.42 GHz |

How to read this table:

- Re{Zin} increases **almost linearly** with L_S. The slope agrees with the formula ω_T·L_S (dashed line in the right plot), only with about 8 Ω of extra loss resistance overall.
- A larger L_S gives better S11 but **lower S21**. L_S is also negative feedback, and it eats gain.
- **The resonant frequency barely moves** (all near 3.73 GHz), because L_S is only a small part of L_G + L_S.
- The design value 0.56 nH does not push S11 to its best. It is a trade-off between "bandwidth that just covers 3.3 GHz" and "gain". The optimization (Section 8) found it with the mixer as the load.

### 5.2 C_EX: why add an extra capacitor?

The formula says Re{Zin} = gm·L_S /(C_gs + C_EX). Without C_EX, ω_T is 13.1 GHz, and L_S ≈ 0.6 nH is enough for 50 Ω, which looks fine. But then, to make the imaginary part zero at 3.5 GHz, **L_G must be very large** (small C needs large L). The larger an on-chip inductor is, the higher its resistance, the worse its Q, and the lower its self-resonant frequency. Adding C_EX **lowers ω_T on purpose**, so L_G can be smaller and L_S can be larger (easier to build). The price: with lower ω_T, **the effect of transistor noise gets larger**.

Experiment E2:

![C_EX sweep: S11 and NF](img/e2_cex.png)

| C_EX | f_T (with C_EX) | S11 minimum | S11 @3.5 GHz | NF @3.5 GHz | S21 |
|---|---|---|---|---|---|
| 0.03 pF | 11.7 GHz | 4.14 GHz | −8.9 dB | 2.34 dB | 7.1 dB |
| **0.13 pF** | **8.7 GHz** | **3.73 GHz** | **−14.5 dB** | **2.35 dB** | **6.5 dB** |
| 0.26 pF | 6.6 GHz | 3.37 GHz | −13.5 dB | 2.63 dB | 5.3 dB |
| 0.40 pF | 5.2 GHz | 3.11 GHz | −9.0 dB | 3.20 dB | 3.9 dB |

C_EX mainly **moves the matching frequency**. If it is too small, the match goes to 4.1 GHz. If it is too large, the match drops to 3.1 GHz and NF gets worse by almost 0.9 dB. 0.13 pF puts the match in the upper middle of the band (3.73 GHz) at almost no noise cost.

> **Practical note**: for a given inductor Q, C_EX is a "cheap" knob. One 8 µm-square MIM can move the matching frequency by a few hundred MHz, while redesigning a spiral inductor means changing the layout and recomputing the model.

---

## 6. Noise: Where Does It Come From?

### 6.1 Noise budget

NF only tells you "how noisy in total". To improve it, you must know **who is making the noise**. The `.noise` analysis in ngspice can list each component's contribution to the output noise. Experiment E9 turns it into a noise budget (3.5 GHz):

![Noise budget](img/e9_noise_budget.png)

| Noise source | Share of output noise power | Contribution to F − 1 |
|---|---|---|
| The 50 Ω signal source itself (reference) | 59.1 % | — (the denominator in the definition of F) |
| **L_G series loss** | **12.6 %** | **0.220** |
| M1 (channel plus induced gate noise) | 10.9 % | 0.191 |
| M2 (cascode) | 7.4 % | 0.129 |
| L_D loss | 4.5 % | 0.079 |
| M1 gate resistance | 2.6 % | 0.046 |
| L_S loss | 2.5 % | 0.044 |
| L_G substrate loss | 0.4 % | 0.007 |
| R_BG, bias circuit, MIM | < 0.1 % | ≈ 0 |
| **Total** | **100 %** | **F = 1.716 → NF = 2.35 dB** |

(The summed NF of 2.345 dB agrees exactly with what `.noise` computes directly.)

**The most important finding: the resistance of the input inductor L_G is noisier than the transistor M1 itself.** It sits in series between the 50 Ω source and the transistor. Its thermal noise is amplified together with the signal, and nothing can separate the two.

### 6.2 Experiment: what if the inductors were better?

Experiment E3: multiply the series resistance of one inductor by 0 (ideal), 0.5 (Q doubled), 1 (design), and 2 (Q halved):

![Effect of inductor loss on NF and gain](img/e3_q.png)

| Inductor | Ideal (R = 0) | Q doubled | Design | Q halved |
|---|---|---|---|---|
| L_G | **NF 1.45 dB** | 1.92 dB | 2.35 dB | 3.12 dB |
| L_S | 2.14 dB | 2.24 dB | 2.35 dB | 2.55 dB |
| L_D | 2.14 dB | 2.25 dB | 2.35 dB | 2.53 dB |

**The Q of L_G decides most of the NF**: a perfect L_G would lower NF from 2.35 to 1.45 dB (−0.9 dB), while the other two together give only 0.4 dB. This is why, in low-NF LNAs, the industry often puts L_G off chip (for example a bond wire or a high-Q inductor on the package), or uses a process with thicker metal.

> Note that S11 gets worse (−10.0 dB) when L_G is made ideal. This is because the 9.5 Ω of the original L_G "helped" make up part of the 50 Ω (Section 2.3). With a high-Q inductor, L_S or C_EX must be re-tuned. **Every component in the design affects the others**, which is why an overall optimization is needed at the end.

---

## 7. The Cascode and Stability

Experiment E5: replace M2 with a short wire (M1 connected directly to L_D) and compare over 0.5–10 GHz:

![Reverse isolation and stability](img/e5_cascode.png)

| | With cascode (design) | Without cascode |
|---|---|---|
| S21 @3.5 GHz | 6.5 dB | 6.9 dB |
| S12 @3.5 GHz (reverse isolation) | **−44.9 dB** | −18.9 dB |
| Minimum Rollett K (0.5–10 GHz) | **14.2** | 1.03 |
| NF @3.5 GHz | 2.35 dB | 1.81 dB |
| S11 @3.5 GHz | −14.5 dB | −18.3 dB |

The result of this experiment is **not quite what intuition suggests**, so think about it carefully:

- **The cascode did not improve noise.** M2 itself contributes 7.4 % of the noise (removing it lowers NF by 0.54 dB).
- **What the cascode buys is isolation and stability.** S12 improves from −19 dB to −45 dB. In a receiver, this means the mixer's local oscillator (LO) signal does not easily leak back from the LNA to the antenna. Also, the C_gd of M1 no longer couples the output to the input, and K goes from barely above 1 (1.03, almost oscillating) to 14.
- In this experiment the output is connected to 50 Ω, so the gain is not high. In the original project the load is the mixer gate (high impedance) and the drain voltage swing is large. Without the cascode, the Miller effect would be more serious.

So the cascode is a decision to **trade 0.5 dB of noise for stability and isolation**. For a real receiver that connects to a mixer and to an antenna, this trade is worth it.

---

## 8. Numerical Optimization: When Formulas Are Not Enough

Each experiment above moved only one knob, but the six components (the outer diameters of L_G, L_S, L_D, and C_EX, C_D, C_C) affect each other. The original project used a two-stage numerical optimization (`tune_lna.py`, `opt_lna.py`). **The load is the real mixer gate**, and the optimization target is a combined score:

```text
J = A_V − 3·NF − 1.5·max(S11max + 10, 0) − max(S11 + 15, 0) − 20·|f_peak − 3.5 GHz| − 30·max(1.05 − K_min, 0)
```

Term by term (all in dB):

| Term | Meaning |
|---|---|
| A_V | Voltage gain (source to mixer gate), higher is better |
| −3·NF | Each extra 1 dB of NF costs 3 points: noise matters 3 times more than gain |
| −1.5·max(S11max + 10, 0) | A penalty if S11 at any of 3.3, 3.5, or 3.7 GHz is above −10 dB (bandwidth requirement) |
| −max(S11 + 15, 0) | S11 < −15 dB is wanted at 3.5 GHz |
| −20 × (peak frequency error) | A gain peak away from 3.5 GHz costs 20 points per 1 GHz |
| −30·max(1.05 − K, 0) | A heavy penalty for insufficient stability |

Writing the specifications as one score like this **quantifies** the designer's trade-offs. The weights themselves are design decisions.

![Optimization record of the original project](img/e8_optimisation.png)

The optimization process (data from the logs in the original project's `reference/data/`):

1. **Coarse grid, 324 points** (all combinations of 2–3 values per parameter): the best point has an A_V of only **11.7 dB**. The reason is that the grid is too coarse. Of the 324 points, **319 have their gain peak at the sweep limit of 4.2 GHz**, which means the drain resonance was never aligned. **Lesson: a grid sweep is good for understanding trends, not for finding the optimum.**
2. **Nelder–Mead simplex, 110 evaluations**: starting from the hand-calculated estimate, it moves one group of parameters at a time. It converged to **A_V = 25.8 dB, NF = 2.29 dB, S11 = −16.8 dB, K_min = 17.4** (with the mixer load).

Rounding the optimized result to drawable sizes (outer diameter in 0.5 µm units) gives the values in `design.py`: L_G 223.5 µm, L_S 132.5 µm, L_D 207 µm, C_EX 0.13 pF, C_C 0.70 pF.

> Why is S21 only 6.5 dB in the earlier chapters but 25.8 dB here? Because the loads differ. The test circuit in the earlier chapters has a 50 Ω load at the output (easy to compare with ADS and easy to measure), while the LNA is actually designed to **drive the high-impedance gate of the mixer**, and A_V is a voltage gain. This is also why S22 is only −2.2 dB: the output was never meant to be matched to 50 Ω.

---

## 9. After Layout: The Real Work Starts When Simulation Passes

The data in this section comes from the original project's system report (`report/rx5g_system_report_v1.1`). These are problems found **after layout**. The previous chapter taught DRC/LVS, but they only guarantee "it can be made and it is wired correctly". **The metal wires of the layout have resistance, inductance, and capacitance of their own**, and they pull the circuit performance down.

![Original project: gain before and after layout, and the result of adding parasitics one by one and fixing them one by one](img/p_fig_lna_gain.png)

The first time the layout parasitics were added back to the simulation, the gain (pad to mixer gate) **dropped from 25.8 dB to 12.3 dB**. The designer's debugging method is worth learning: **split the parasitics into groups and add them back group by group** to see which group causes the problem.

| Problem | Symptom | Fix | Effect |
|---|---|---|---|
| The wire from the M1 source to L_S is 0.5 µm wide Metal4, about 50 squares ≈ 5.6 Ω, in series with L_S | NF 2.27 → 3.11 dB, I_D 3.56 → 3.15 mA | Route it in 8 µm wide Metal5 instead, 0.53 Ω | NF back to 2.57 dB |
| The cascode gate reaches the decoupling capacitor through about 720 µm of Metal4 (about 11 Ω, 0.8 nH), so it is not an AC ground at RF | Gain drops a lot | Add a 7 pF C_DL right next to it | Gain back to 20.8 dB |
| The drain resonance is pulled to 3.28 GHz by the wire capacitance | The gain peak shifts | Re-sweep C_D from 0.29 to 0.21 pF | 23.8 dB, peak at 3.54 GHz |
| The wire from the LNA to the mixer is 754 µm long | About 2 dB of gap remains | Needs re-placement (floorplan) | Not fixed yet |

![Original project: re-sweeping C_D after layout](img/p_fig_retune_cd.png)

**Lessons from this section**:

1. Every ohm in the source (L_S path) turns directly into noise and degradation, so **source wires must be wide and short**.
2. An "AC ground" holds only when the decoupling capacitor is **right next to it**. The inductance of a long wire makes it fail at GHz frequencies.
3. A resonant circuit must always be **re-tuned after layout** (C_D is the knob kept for this).
4. When debugging, **adding parasitics in groups** works far better than adding them all at once and guessing the cause.

---

## 10. Process Corners and Temperature

The transistors a foundry makes are never exactly typical. Experiment E6 runs the same (pre-layout) netlist at five corners and at 85 °C:

| Condition | S11 @3.5 GHz | S21 | NF | I_D | S11 < −10 dB bandwidth |
|---|---|---|---|---|---|
| typical, 27 °C | −14.5 dB | 6.5 dB | 2.35 dB | 3.56 mA | 3.26–4.26 GHz |
| ff (fast) | −12.0 dB | 8.0 dB | 2.15 dB | 3.73 mA | **3.39**–4.46 GHz |
| ss (slow) | −15.5 dB | 4.9 dB | 2.64 dB | 3.43 mA | 3.17–4.08 GHz |
| fs | −13.9 dB | 7.1 dB | 2.20 dB | 3.68 mA | 3.30–4.33 GHz |
| sf | −14.9 dB | 5.8 dB | 2.52 dB | 3.47 mA | 3.24–4.20 GHz |
| typical, 85 °C | −14.0 dB | 5.5 dB | 2.91 dB | 3.62 mA | 3.28–4.24 GHz |

(ff and ss switch the transistors, resistors, and MIM together. fs and sf switch only the transistors.)

- **NF is < 3 dB in all conditions.** The worst is 2.91 dB at 85 °C (at higher temperature, thermal noise rises and mobility drops).
- **At the ff corner the matching bandwidth starts only at 3.39 GHz**, so the lower edge of n78 at 3.3 GHz is not covered. The reason: at the fast corner gm is larger and the capacitances are smaller, so the match moves to higher frequency. The original project's post-layout corner analysis reached the same conclusion (starting from 3.45 GHz). This is a **known gap in the current design**.
- The current-mirror bias keeps I_D within about ±5 % across the corners. This is the benefit of biasing with a current mirror (rather than a fixed voltage).

---

## 11. How It Could Be Improved

The design of this LNA is not perfect. Below are improvement directions based on this chapter's experiments, **ordered by impact**. They can serve as project topics:

1. **Raise the Q of L_G** (biggest impact, E3: up to −0.9 dB): add a patterned ground shield, use thicker top metal (30 kÅ in variant A), or move L_G off chip (bond wire plus package).
2. **Fix the bandwidth at the ff corner**: increase C_EX or L_G a little, so the typical matching center moves slightly lower in frequency (it is now at 3.73 GHz, on the high side). The cost is typical gain.
3. **Shorten the wire from the LNA to the mixer** (the remaining 2 dB in Section 9).
4. **Add ESD protection**: an input that really connects to an antenna must have ESD protection diodes. They add tens to hundreds of fF of capacitance and some noise at the input, and **must be considered together in the matching design**. This design does not include them yet.
5. **Pad capacitance**: a 60–80 µm pad has tens of fF to ground, and it also has to go into the matching network.
6. **Inductor model verification**: confirm the L and Q of the spiral inductors with EM simulation or measurement (Section 4.2).

---

## 12. Exercises

All exercises can be done in a few seconds with `tools/lna_lab.py`. Example:

```bash
cd /mnt/d/cursor/openPDK/docs/lna_design_tutorial
python3 -c "
import sys; sys.path.insert(0, 'tools'); import lna_lab as L
r = L.sim([(r'^Ls p1 m 5\.59481e-10', 'Ls p1 m 7.0e-10')])   # change L_S to 0.70 nH
print(L.summary(r))"
```

The arguments of `L.sim()`: `mods` (a list of text substitutions), `ib` (bias current), `corner`, `temp`, `cascode=False`, `noise=False`, `f1`/`f2`/`n` (frequency range).

1. **Tune L_S and C_EX together**: find a pair (L_S, C_EX) so that S11 < −10 dB covers 3.3–3.8 GHz, and the ff corner also covers 3.3 GHz. How much do NF and S21 pay for it?
2. **Design for noise only**: replace L_G with an ideal inductor (the substitution from E3), then tune L_S or C_EX to bring S11 back below −14 dB. What is the final NF? This is the benefit an "off-chip high-Q inductor" can bring.
3. **Low-power version**: lower I_B to 50 µA (power about 3.4 mW), then tune C_EX and L_S to rescue the match. How low can NF go?
4. **Thought question**: M2 takes 7.4 % of the noise budget. If you change the width of M2 from 100 µm to 50 µm (`Xm2 ... w=100u` → `w=50u`), how do NF and stability change? Why?
5. **Thought question**: why is the noise of R_BG (10 kΩ) almost zero? What happens if it becomes 1 kΩ? (Hint: it is in parallel with the input impedance.)

---

## Appendix A: Reproducing All Results in This Chapter

```bash
cd /mnt/d/cursor/openPDK/docs/lna_design_tutorial
python3 tools/lna_lab.py          # baseline design @3.5 GHz
python3 tools/experiments.py      # all experiments (E0–E9), about 1 minute → img/e*.png, data/results.json
python3 tools/md2pdf.py GUIDE_LNA_Design.md
python3 tools/make_video.py
```

Required models: `pdk/Chipathon2025/models_updated_2025.07.19/ngspice/` in the repo (the same as the ngspice tutorial).

## Appendix B: References and Source Data

| Item | Source |
|---|---|
| Inductive source degeneration LNA, power-constrained noise optimization | D. K. Shaeffer and T. H. Lee, "A 1.5-V, 1.5-GHz CMOS Low Noise Amplifier," IEEE JSSC, 1997;T. H. Lee, *The Design of CMOS Radio-Frequency Integrated Circuits* |
| Spiral inductor inductance | S. S. Mohan et al., "Simple Accurate Expressions for Planar Spiral Inductances," IEEE JSSC, 1999 |
| Spiral inductor loss model | C. P. Yue and S. S. Wong, "On-Chip Spiral Inductors with Patterned Ground Shields for Si-Based RF ICs," IEEE JSSC, 1998 |
| Stability | J. M. Rollett, "Stability and Power-Gain Invariants of Linear Twoports," IRE Trans. CT, 1962 |
| Design values | `projects/rx5g_student/design.py` |
| Tuning scripts | `projects/rx5g_student/tune_lna.py`, `opt_lna.py` |
| Optimization logs | `projects/rx5g_student/reference/data/lna_grid.csv`, `lna_opt_log.csv` |
| Post-layout fixes, process corners | `projects/rx5g_student/report/rx5g_system_report_v1.1.pdf` |
