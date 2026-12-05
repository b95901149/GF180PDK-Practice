# Chapter 5 (Extended Practice): RX-5G Improvement Plan - From Seven Problems to the v2 Chip

> English translation of the Chinese original (GUIDE_RX5G_Improve.md), made with Claude. If anything differs, the Chinese version is authoritative.

At the end of Chapter 4 (Section 14) we listed seven things the RX-5G receiver front end had not done yet, or had not done well. We add one more from the Chapter 4 handoff document (HANDOFF): **the spiral inductor Q is only 4.7-7.8**. This chapter treats them as one **complete improvement plan**:

1. **Find the problem and measure its size**: for each topic, first measure how big the problem is.
2. **Find the cause**: explain why, using schematics and theory.
3. **Propose a fix and verify it**: first prove in circuit simulation that the fix works, and measure its cost.
4. **Integrate into v2**: write all fixes back into the project and regenerate the GDS.
5. **Final verification**: full-chip DRC, LVS, and post-layout simulation, compared side by side with Chapter 4.

| # | Topic | Cause | Improvement | Used in v2? |
|---|---|---|---|---|
| 1 | Full-system process corners | The load resistor used silicided poly, which varies 15x across corners | Switch to non-silicided high-resistance poly ppolyf_u_1k | ✔ |
| 2 | LNA bandwidth at the ff corner | The matching band moves with the corner | C_EX 0.13 → 0.21 pF | ✔ (then changed to 0.27 because of topic 5) |
| 3 | Full LVS | The layout lacks the MIM marker layer, and the official rule deck has gaps | Add the marker layer, fix the rule deck | ✔ |
| 4 | Shorten the lnaout route | - | After quantifying: benefit < 0.5 dB | ✘ Not done |
| 5 | RF input ESD | No ESD | Dual diodes 100×1 µm + C_EX 0.27 pF | ✔ |
| 6 | Image rejection | A single mixer cannot tell the image from the signal | I/Q mixer | Verified in circuit; the architecture changes, so left for v3 |
| 7 | Linearity | The mixer saturates first | Split the tail + source degeneration 200 Ω | ✔ |
| 8 | Inductor Q | All six spirals use w = 10 µm | Re-pick turns and width for the same inductance | ✔ |

**Final deliverables** (Section 10):

- `gds/rx5g_top_v2.gds`: the new layout with all fixes.
- Full-chip LVS: **Netlists match**, all 65 device groups matched.
- Full-chip DRC report.
- Post-layout simulation: locked system gain at 15 corner/temperature points, LNA S11 and NF, IIP3.
- A comparison table against the Chapter 4 specs.

> **How to read this chapter**: Sections 1-7 cover the seven topics. Each section has a **schematic or concept diagram** showing where the problem is, then verifies with data. Section 8 is inductor optimization. Section 9 integrates all fixes into v2 and records the six layout errors we hit during integration. Section 10 gives the final results.

---

## 0. Before You Start

### 0.1 Make a separate working copy

The Chapter 4 working copy is `/root/rx5g_work`. It holds the Chapter 4 reference results. This chapter **modifies the design**, so make another copy and keep Chapter 4 clean:

```bash
cd /mnt/d/cursor/openPDK/docs/rx5g_improve_tutorial
RX5G_WORK=/root/rx5g_ch5 bash tools/setup_workcopy.sh
cd /root/rx5g_ch5/projects/rx5g_student      # run all tools of this chapter in this folder
```

### 0.2 Tools in this chapter

| File | Topic | What it does |
|---|---|---|
| `tools/corner_sys.py`, `tools/run_corners.sh` | 1, 4 | Full-system post-layout simulation. The LO is locked at 3.600 GHz with the secant method (simulates a PLL). 15 corner/temperature points run in parallel |
| `tools/mixer_op.py` | 1 | DC operating point of the mixer and bias, to see how much voltage each transistor gets |
| `tools/res_char.py` | 1 | Actual resistance of the two poly resistor types at each corner |
| `tools/patch_project.py` | 1 | Applies the resistor material fix to the working copy |
| `tools/lna_ff_fix.py` | 2 | Sweeps C_EX; for each value runs LNA S-parameters and NF at six corners |
| `tools/run_lvs.sh`, `lvs_netlist.py`, `patch_lvs_deck.py`, `add_mim_mark.py` | 3 | Full-chip LVS |
| `tools/esd_lna.py` | 5 | LNA matching and NF after adding the ESD diodes |
| `tools/iq_tb.py` | 6 | Image rejection of the I/Q mixer |
| `tools/lin_tb.py` | 7 | Fast two-tone IIP3 testbench with LNA + mixer + ideal LO |
| `tools/spiral_opt.py` | 8 | Six spiral inductors: find the turns/width/spacing with the highest Q at the same inductance |
| `tools/patch_v2.py` | 9 | Writes the fixes of topics 2, 5, 7, 8 into the working copy (design / blocks / sim / lay_lib / layout_top) |
| `tools/make_esd_cells.py` | 9 | Draws the ESD diode cells with the PDK diode generator |
| `tools/v2_build.sh` | 9 | Regenerates the GDS (gLayout environment on Windows) and runs LVS |
| `tools/spiral_bisect.sh` | 9 | Swaps one spiral at a time to find which one shorts the layout |
| `tools/chip_drc.sh` | 10 | Full-chip DRC |
| `tools/v2_checks.sh` | 10 | v2 LNA (S11/NF at six corners) and IIP3 |
| `tools/figs_ch5.py` | - | Data plots for this chapter |
| `tools/schem_ch5.py` | - | Schematics and concept diagrams for this chapter (matplotlib only) |
| `tools/layout_png.py`, `tools/layout_figs.sh` | - | Layout screenshots (Chapter 4 vs v2) |

> **Remember the Chapter 4 setup**: `~/.spiceinit` must contain `set num_threads=1`. In this chapter a dozen or more ngspice runs often go at the same time. Without this setting they fight over the CPU and run more than ten times slower.

---

## 1. Topic 1: Full-System Process Corners

### 1.1 Why we need full-system corners

Chapter 4 ran process corners on the **LNA alone**. But a real chip changes as a whole chain: transistors get faster or slower, resistors and capacitors get larger or smaller, and temperature goes from −40 to 85 °C. A small shift in one block can be amplified by the next stage.

Here is a problem specific to the system: **the VCO frequency changes with the corner**. If every corner uses the same V_TUNE, the LO at the ss corner may run at 3.55 GHz. Then the IF is not 100 MHz, and the measured gains cannot be compared. A real chip has a PLL that locks the LO, so the simulation must also be "locked": at each corner, first find the V_TUNE that gives LO = 3.600 GHz.

### 1.2 Locking: the secant method

```bash
python3 <tutorial>/tools/corner_sys.py ss 85 lock 1.20 1.30   # start from two V_TUNE values and iterate
bash <tutorial>/tools/run_corners.sh                           # run all 15 conditions together (about 30 minutes)
```

`corner_sys.py` starts from two V_TUNE values and iterates with the secant method, V₃ = V₂ + (f_target − f₂)·(V₂ − V₁)/(f₂ − f₁), until |f_LO − 3.6 GHz| < 3 MHz.

> **Pitfall: V_TUNE is very nonlinear in frequency**. The first time we used linear interpolation between only two points, and the LO was off by 40-80 MHz. The tuning curve flattens at both ends, so you must iterate. If the starting points happen to fall in the flat region, the secant method can also converge slowly (in this chapter ss 27 °C stopped at 3.6097 GHz, 9.7 MHz off).

Each simulation splits the gain into two parts: the **LNA part** (LNA output node voltage / input) and the **mixer part** (everything else, including routes). This split is the key to debugging.

### 1.3 Result: gain collapses at the ss and ff corners

![Topic 1: full-system process corners, before and after the fix](img/f1_corner_cg.png)

Look at the gray bars (original design). typical, fs, and sf are normal, but **the ff corner is about 10 dB low, the ss corner has only 9 dB at 27 °C, and at 85 °C it even becomes −8 dB**.

Split the gain apart:

| Corner (27 °C) | LNA part | Mixer part |
|---|---|---|
| typical | 22.9 dB | 5.9 dB |
| ff | 23.6 dB | **−4.3 dB** |
| ss | 21.4 dB | **−12.3 dB** |

The LNA changes only ±2.5 dB across corners. **All of the problem is in the mixer**.

### 1.4 Find the cause: look at the DC operating point first

When the AC gain drops, the first thing to check is the **DC operating point**. First look at the circuit (the left is the original Chapter 4 design, the right is the final v2 of this chapter, and red marks what changed):

![Gilbert mixer: Chapter 4 original design and v2](img/s_mixer.png)

The mixer stacks four layers on 3.3 V: the load resistor R_L, the LO switches (four), the RF pair, and the tail current source. The four layers share 3.3 V. If any one layer does not get enough voltage, its transistor falls into triode and the gain is gone. The conversion gain is about CG ≈ (2/π)·g_m·R_L, so R_L sets not only the gain but also the DC voltage at the IF output, V_IF = 3.3 V − I·R_L.

```bash
python3 <tutorial>/tools/mixer_op.py
```

| Corner | IF-node DC | Drop across RL | LO switch V_DS | RF pair V_DS |
|---|---|---|---|---|
| typical 27 °C | 2.09 V | 1.21 V | 0.95 V | 0.53 V |
| ff 27 °C | 3.09 V | **0.21 V** | 1.80 V | 0.57 V |
| ss 27 °C | 1.08 V | **2.22 V** | **0.18 V** | 0.38 V |
| ss 85 °C | 0.83 V | **2.47 V** | **0.12 V** | **0.19 V** |

The total current is almost the same at every corner (2.3-2.9 mA; the current mirror works well), but **the drop across RL goes from 0.2 V to 2.5 V**. The current stays the same while the drop changes ten times, so **the resistor itself changed ten times**.

### 1.5 The real cause: the resistor material

RL is a `ppolyf_s`, which is **silicided poly**. Look at the PDK corner models:

| Resistor | ff | typical | ss |
|---|---|---|---|
| ppolyf_s sheet resistance | **1 Ω/sq** | 7.3 Ω/sq | **15 Ω/sq** |
| ppolyf_u_1k sheet resistance | 800 Ω/sq | 1000 Ω/sq | 1200 Ω/sq |

![Actual values of the two resistors at three corners](img/f1_res_corner.png)

The two resistors differ in structure (cross-section sketch):

![Cross-section of silicided poly and non-silicided high-resistance poly](img/s_poly.png)

Silicide is a thin alloy layer formed when the poly surface reacts with a metal (cobalt, titanium). Its resistivity is a thousand times lower than poly, so almost all the current flows in this layer. The layer is very thin, so a small change in thickness or grain size changes the resistance several times over. A non-silicided resistor has a **silicide blocking layer (SAB)** over the body, and silicide remains only under the contacts at the two ends. The current flows in the doped poly body, and the resistance is set by the doping level, which is controlled much more accurately.

Silicided poly is meant **to be a wire**: the resistance is low, but the process controls "low enough," not "accurate." Used as a 1 kΩ precision load, it drops to about 150 Ω at the ff corner (16 dB less gain) and rises to about 2 kΩ at the ss corner (the IF-node DC is pulled down to 0.8 V and the switch transistors enter triode).

> **This is a textbook lesson**: when you choose a resistor, do not look only at whether the sheet resistance is convenient. Also look at **how it varies across corners**. Precision resistors need non-silicided (unsalicided) high-resistance poly. The same problem also appears in the 50 Ω load of the LO buffer and the 100 Ω isolation resistor of the Wilkinson divider. They are ppolyf_s too.

### 1.6 Fix and verification

`tools/patch_project.py` changes RL, RD, RDUM, and RISO all to `ppolyf_u_1k`. For short resistors (length under the 2 µm minimum), we fix the length at 2 µm and widen the resistor. The width is computed from the formula R ≈ (1028·l + 173)/w, fitted from the PDK model by `tools/res_char.py`:

```bash
python3 <tutorial>/tools/patch_project.py      # edits blocks.py and layout_top.py (keeps Windows line endings)
python3 <tutorial>/tools/mixer_op.py           # IF-node DC at 11 corners: 1.87-2.38 V
CEX=0.21 TAG=fix bash <tutorial>/tools/run_corners.sh
```

The blue bars in the figure are the results after the fix. The ff corner is back to 26-33 dB, **ss 85 °C goes from −8.4 back to 19.7 dB**, and the lock voltage drops from 1.30 V to 1.00 V, farther from the upper end of the tuning range.

The remaining temperature variation (85 °C is 7-10 dB lower than −40 °C) comes from the mixer part and from the LO amplitude falling with temperature (0.63 → 0.37 V). This is a margin issue in the LO chain, no longer a design error.

---

## 2. Topic 2: LNA Bandwidth at the ff Corner

The input match of the Chapter 4 LNA shifts up at the ff corner: the S11 < −10 dB band starts only at 3.45 GHz, so the low end of n78, 3.3 GHz, is not covered.

The LNA is a source-degenerated cascode. See the circuit in the figure in Section 5 (that figure already includes the ESD of topic 5). Looking into the input, we see a series RLC:

- the inductors L_G + L_S;
- the capacitors C_gs + C_EX (gate to source);
- the real part R_in = g_m·L_S / (C_gs + C_EX), designed to be 50 Ω.

The resonant frequency is f₀ = 1 / (2π·√((L_G + L_S)(C_gs + C_EX))). At the ff corner C_gs is smaller, so f₀ moves up. The cheapest knob is **C_EX**, the external MIM capacitor from the gate to the source of M1. It is only the size of one capacitor, and we do not need to touch any inductor. The larger the share of C_EX in the total capacitance, the less the corner variation of C_gs matters. The cost is that g_m/(C_gs + C_EX) gets smaller, so NF becomes slightly worse.

```bash
python3 <tutorial>/tools/lna_ff_fix.py            # sweep C_EX 0.13-0.31 pF, six corners for each value
```

| C_EX | Worst S11 at six corners (3.3-3.8 GHz) | typical NF | typical S21 |
|---|---|---|---|
| 0.13 pF (original) | > −10 dB (ff not covered) | 2.57 dB | 5.59 dB |
| **0.21 pF** | **−11.3 dB** | 2.69 dB | 4.98 dB |

A larger C_EX moves the whole matching band down. The cost is 0.12 dB more NF and 0.6 dB less S21. All later topics use C_EX = 0.21 pF as the baseline.

---

## 3. Topic 3: Full LVS

### 3.1 From LVS-lite to real LVS

Chapter 4 did only LVS-lite: it checked whether a few key nodes were connected correctly. Real LVS compares the layout and the schematic **device by device and net by net**. In this chapter we use the PDK's official KLayout LVS rule deck.

```bash
bash <tutorial>/tools/run_lvs.sh /root/rx5g_ch5/rx5g_top_mk.gds
```

It does three things:

1. `patch_lvs_deck.py`: copies the rule deck and patches the gaps (the PDK itself is not changed).
2. `lvs_netlist.py`: generates the CDL schematic from the same `blocks.py` used in simulation. LVS compares **the circuit that was actually simulated**.
3. Runs KLayout LVS, then uses `lvs_report.py` from Chapter 2 to turn the result into a Chinese report.

### 3.2 Converging step by step

![Full-chip LVS converging step by step](img/f3_lvs_steps.png)

On the first run, not a single capacitor matched. Each step fixes one problem:

| Problem | Belongs to | How it was handled |
|---|---|---|
| The layout did not draw the MIM length marker layer MIM_L_MK (117/10), so the rule deck could not recognize any MIM | **Layout defect** | `add_mim_mark.py` adds it to the copy used for LVS; fix it in the generator later |
| The `poly_res` parameter must be lowercase `1k`; passing `1K` makes ppolyf_u_1k not extracted at all, with no error | Script bug | Changed to lowercase |
| With MIM option A, the rule deck did not connect the top and bottom capacitor plates to the routing layers (via2_cap, metal2_con, via3/4_cap) | **Rule deck gap** | Added the connections in the local copy |
| The ground net carried both the `gnd` and `s1` labels (L_S grounds the M1 source at DC), so it could not merge with the substrate | LVS setup | Removed the `s1` debug label |
| gLayout puts dummy fingers at both ends of each transistor array | Normal practice | Added the dummy devices to the schematic |
| The two halves of the differential circuit are exactly symmetric (even more so when the inductors are treated as shorts), so the comparator cannot tell which is which | Normal practice | Named the internal nets with the layout label names |
| The extracted values differ from the drawn values by 0.05 % (resistors are measured between contact heads, MIM is aligned to the 0.005 µm grid) | Normal practice | Added a 1 % tolerance to the parameters |
| All devices matched, but 5 nets still "did not match" | LVS setup | See below |

### 3.3 The last pitfall: the MIM perimeter

All 60 devices matched, but five nets, dp, gnd, lo1, vdd18, and vddv, still did not match. These five nets have one thing in common: **each one connects to a MIM marked "match (warning)"**.

A warning means "the topology is right, but the parameters differ." The C and A of these three MIMs are within the 1 % tolerance, so what differs? Look at the MIM device class in the rule deck:

```ruby
class MIMCap < RBA::DeviceClassCapacitor
  def initialize
    super
    enable_parameter('C', false)
    enable_parameter('A', true)
    enable_parameter('P', true)     # the perimeter is compared too!
```

**The perimeter P is also compared**, but the tolerance was set only for C and A. The P of the three MIMs differed by 0.02-0.05 %, so they were judged as parameter mismatches, and the neighboring nets mismatched with them. After adding a tolerance for P:

```
Congratulations! Netlists match.
matched: 61   not matched: 0
```

> **How to debug LVS**: do not only look at "what does not match." Look for **what the mismatched items have in common**. Here all five nets touch the same type of "match (warning)" device, so the problem is pinned down to the device parameters.

### 3.4 What LVS cannot check

A spiral inductor is one continuous piece of metal, so after extraction its two ends are the same net. LVS can therefore only treat the inductor as a short, and **it cannot check the inductance itself**. You must confirm inductors with EM simulation or the parasitic extraction of Chapter 4. This is a limit to know when you run LVS on RF circuits.

---

## 4. Topic 4: Shorten the LNA-to-Mixer Route

Chapter 4 found that lnaout (LNA output to the mixer RF gate) is 754 µm long and carries 0.85 nH and 73 fF of parasitics. The first idea was to re-place the blocks and shorten it.

**Before doing anything, quantify the benefit.** The Manhattan distance between the two endpoints is already 695 µm, so changing only the routing cannot shorten it much. To shorten it we would have to move whole blocks, which is expensive. So first, in simulation, we scale the R, L, and C of this route down in proportion, and see how much the system gain changes:

```bash
LNAOUT_SCALE=0.3 CEX=0.21 TAG=lnaout python3 <tutorial>/tools/corner_sys.py typical 27 0.716
```

![Benefit of shortening the lnaout route](img/f4_lnaout.png)

| Route length | System CG |
|---|---|
| 754 µm (original) | 28.17 dB |
| 377 µm | 28.20 dB |
| 226 µm | 28.00 dB |
| 75 µm | 27.70 dB |

The difference is under 0.5 dB, and **a shorter route does not give more gain**. The reason is that after the Chapter 4 layout we retuned C_D from 0.29 to 0.21 pF, which already absorbed the capacitance of this route into the LNA load resonator. If the route gets shorter, the resonator detunes instead.

**Conclusion: re-placing blocks for gain is not worth it.**

> **Engineering judgment**: not every spot that looks ugly needs to be changed. Spend one simulation to measure the benefit before you decide to spend a week redrawing the layout.

---

## 5. Topic 5: ESD Protection for the RF Input

### 5.1 Why the RF input is especially hard

Every pad needs ESD protection. Otherwise a human touch can break the gate oxide. But the ESD devices on the RF input add **parasitic capacitance**, and it sits right at the front of the 50 Ω matching network. So the ESD must be designed **together with** the LNA input match.

### 5.2 Dual diodes

The most common RF ESD is a dual diode, connected between the pad and C_IN:

![LNA input: dual-diode ESD, C_EX, and three spiral inductors](img/s_lna_esd.png)

- `diode_pd2nw_03v3` (P+ in N-well): connected from the pad to VDD18. A positive ESD pulse is discharged to the supply.
- `diode_nd2ps_03v3` (N+ on P substrate): connected from GND to the pad. A negative pulse is discharged to ground.

In normal operation both diodes are reverse biased, and only the junction capacitance (about 0.1 pF per diode) sits on the pad. Seen from 50 Ω, this parallel capacitance and L_G form an L-type network, which pushes the matching frequency up (see the results below).

A larger diode withstands more. The HBM tolerance is roughly proportional to the perimeter, but the capacitance grows too. `tools/esd_lna.py` adds two diodes (each 1 µm wide and length L) on the RF pad, sweeps L, and runs six corners for each value:

```bash
python3 <tutorial>/tools/esd_lna.py 0 50 100 150          # C_EX = 0.21 pF
python3 <tutorial>/tools/esd_lna.py 100 cex=0.27          # retune
```

Note: the diode models are in the PDK libraries `diode_typical` / `diode_ss` / `diode_ff`. The original project simulation does not load them, so the script adds them automatically.

### 5.3 Results

![The cost of the ESD diodes](img/f5_esd.png)

| L (µm) | C_EX (pF) | Worst S11 | typical NF | ff band start |
|---|---|---|---|---|
| 0 (no ESD) | 0.21 | −11.3 dB | 2.69 dB | 3.23 GHz |
| 100 | 0.21 | **−9.1 dB** | 2.86 dB | 3.37 GHz |
| **100** | **0.27** | **−11.4 dB** | **2.96 dB** | **3.23 GHz** |

The ESD capacitance **moves the matching band up**, and the ff corner no longer covers 3.3 GHz. The fix is the same as in topic 2: raise C_EX again to 0.27 pF, and the band moves back.

L = 100 µm is on the order of 2 kV HBM for a 3.3 V process (the real number depends on the foundry ESD design manual). Total cost: **NF +0.27 dB (2.69 → 2.96), S21 −0.5 dB**.

> **Pitfall: parallel simulations overwrote each other**. The first time we ran C_EX 0.27 and 0.31 at the same time, the NF and S21 of the two runs were exactly identical, because the two processes used the same ngspice file name. **When results are exactly identical, be suspicious**. The script now puts C_EX in the file name.
>
> **Not done yet**: the clamp circuit between the supply rails (rail clamp). The ESD layout is drawn into v2 in Section 9.

---

## 6. Topic 6: Image Rejection (I/Q Mixer)

### 6.1 The problem

RX-5G is a low-IF architecture: LO 3.6 GHz, IF 100 MHz. The signal is at 3.5 GHz, but **a signal at 3.7 GHz also mixes down to 100 MHz**. This is the image, and it is inside the n78 band, so the filter in front cannot block it. A single mixer cannot tell 3.5 and 3.7 GHz apart, and the image is only about 1-3 dB below the signal.

### 6.2 How the I/Q mixer works

Use two mixers. One has a cos LO and the other a sin LO (90° apart). The outputs combine into a **complex signal** z = I + jQ:

- the signal (f_LO − 100 MHz) lands at a **positive** IF frequency;
- the image (f_LO + 100 MHz) lands at a **negative** IF frequency.

The two are separated in the complex spectrum, and keeping only one side blocks the image. A real circuit builds I + jQ with an IF polyphase filter or a digital Hilbert transform.

![I/Q receiver architecture and the complex IF spectrum](img/s_iq.png)

In math: multiply the RF signal cos((ω_LO − ω_IF)t) by cos(ω_LO t) and sin(ω_LO t). After filtering out the high frequency, I = ½cos(ω_IF t) and Q = ½sin(ω_IF t), so z = ½e^{+jω_IF t}. For the image cos((ω_LO + ω_IF)t), I = ½cos(ω_IF t) and Q = −½sin(ω_IF t), so z = ½e^{−jω_IF t}. Only the sign of Q differs, so the 90° of the LO must be accurate. This is why phase error dominates IRR below.

### 6.3 Circuit simulation

`tools/iq_tb.py` builds two copies of the project's **original mixer** that share the LNA output. The LO is an ideal source, and we can add phase error and amplitude error to it. At the IF, post-processing forms z = I + jQ:

```bash
python3 <tutorial>/tools/iq_tb.py
```

![Image rejection of the I/Q mixer](img/f6_iq.png)

| Q-path LO error | IRR (I + jQ) | Theory 4/(ε² + θ²) |
|---|---|---|
| None | 109 dB | ∞ |
| Phase 1° | 42.8 dB | 41.2 dB |
| Phase 3° | 33.2 dB | 31.6 dB |
| Amplitude 5 % | 42.5 dB | 32.0 dB |
| Phase 3°, amplitude 5 % | 31.1 dB | 28.8 dB |
| Single mixer | 1.3 dB | - |

Two key points:

1. The **phase error** agrees with theory to within about 1.5 dB. Products usually need 30-40 dB of IRR, so the LO quadrature phase must stay within 1-3°.
2. The **effect of amplitude error is much smaller than theory**. The theory assumes that an LO amplitude error turns into a gain error one to one. But the LO switches of a Gilbert mixer **switch hard**, so the gain hardly changes with LO amplitude, and a 5 % amplitude error causes only a small gain difference.

> **Not done yet**: the real circuit that generates the I/Q LO (for example a 2x VCO plus a divide-by-two, or an RC polyphase network), the IF polyphase filter, and the layout matching of the two mixers. The phase error from layout asymmetry is often the real limit of IRR.

---

## 7. Topic 7: Improve Linearity

### 7.1 The problem

Chapter 4 measured a system IIP3 of about −15 dBm, worse than the budget of −11 dBm. The budget table in Section 2 of Chapter 4 already pointed to the cause: the LNA gain is high, it amplifies the signal before the mixer, and the mixer saturates first.

### 7.2 A fast testbench

A full-system two-tone simulation includes the VCO and takes more than ten minutes, so it is not suited to comparing options. `tools/lin_tb.py` contains only LNA + mixer + bias, with an ideal LO source. One option takes less than a minute:

```bash
python3 <tutorial>/tools/lin_tb.py base
python3 <tutorial>/tools/lin_tb.py rdeg200 rdeg=200                # mixer source degeneration
python3 <tutorial>/tools/lin_tb.py rsh300 rsh=300                  # shunt on lnaout, lowers LNA gain
python3 <tutorial>/tools/lin_tb.py rdeg200ss85 rdeg=200 corner=ss temp=85
```

The script prints the IM3 slope. Following the lesson of Section 11.1 in Chapter 4, **the slope must be close to 3** for the IIP3 to be trustworthy. Every point in this chapter has a slope of 3.00 ± 0.02.

### 7.3 Two options

- **Source degeneration** (the right half of the mixer figure in Section 1): split the mixer tail current source into two halves (one per side), and connect a resistor R_deg between the sources of the two RF transistors. For a differential signal, the midpoint of R_deg is a virtual ground, so each side's source has R_deg/2 in series. The transistor nonlinearity (the square law of I_D versus V_GS) is suppressed by negative feedback. The differential gm becomes gm/(1 + gm·R_deg/2), and the linearity improves. The benefit of splitting the tail is that the DC current does not flow through R_deg, so it **does not use voltage headroom**. A 3.3 V stack of four layers is exactly where headroom is scarcest (topic 1).
- **Lower the LNA gain**: connect a shunt resistor from lnaout to AC ground.

![Trade-off between gain and linearity](img/f7_lin.png)

| Option | CG | IIP3 |
|---|---|---|
| Original design | 28.6 dB | −14.8 dBm |
| R_deg 100 Ω | 25.2 dB | −11.2 dBm |
| **R_deg 200 Ω (used)** | **22.9 dB** | **−9.0 dBm** |
| R_deg 300 Ω | 21.1 dB | −7.6 dBm |
| lnaout shunt 300 Ω | 23.4 dB | −9.4 dBm |

The two options give similar results, and we **use source degeneration**: it does not touch the LNA, so the input match and NF that we worked hard to tune in topics 2 and 5 are not affected. It also holds at the extreme corners: −8.8 dBm at ss 85 °C and −10.0 dBm at ff −40 °C.

The gain dropped by 5.7 dB. Is it still above the 25 dB spec? **No**, 22.9 dB is below the spec. This is exactly the trade-off the budget table described: to meet gain and IIP3 together, we must go back to Step 2 of Chapter 4 and redistribute, for example with an IF amplifier after the mixer to make up the gain, since it is easy to make linear at IF. v2 uses R_deg 200 Ω for now. Section 10 shows the real post-layout numbers.

---

## 8. Inductor Optimization: Higher Q for the Same Inductance

### 8.1 The problem

The six spiral inductors of Chapter 4 (L_G, L_S, L_D, L_T, L_F, L_W) all use the same geometry: width w = 10 µm and spacing s = 2 µm, with only the turns and outer diameter changed. The Q at 3.5 GHz is only 4.7-7.8. The series resistance of an inductor turns directly into noise (L_G is at the LNA input, so its noise adds directly to NF) and loss (the Q of L_D and L_T sets the gain and the VCO amplitude).

### 8.2 Theory: what sets Q

A square spiral has four geometry parameters:

- turns n;
- width w;
- spacing s;
- outer diameter d_out (the inner diameter d_in is set by the first three and d_out).

![Spiral geometry and the Q trade-off (L_S as the example)](img/s_spiral.png)

The project's `spiral.py` uses two models: the modified Wheeler formula for the inductance, and the Yue-Wong lumped model for loss and parasitics. These models show a few trends:

- **Inductance** L ≈ K₁·μ₀·n²·d_avg / (1 + K₂·ρ), where ρ = (d_out − d_in)/(d_out + d_in) is the fill ratio. With more turns, each unit of wire length gives more inductance (mutual coupling), so the same L needs a shorter wire.
- **Series resistance** R_s ≈ ρ_metal·ℓ / (w·t_eff): the shorter the length ℓ and the wider the width w, the smaller the resistance. At high frequency the current crowds to the surface (skin effect), so t_eff is smaller than the real metal thickness.
- **Parasitic capacitance** C_p ∝ ℓ·w: a wider line has more capacitance to the substrate. This causes two problems: the self-resonant frequency SRF goes down, and current through the substrate causes loss.
- So Q = ωL/R_s does not rise with w without limit. Also, **C_p eats the tuning capacitance of the LC resonator**: after the width grows, the fixed capacitance in the L_D and L_T resonators must be reduced by the same amount, or the frequency shifts.

### 8.3 The search

`tools/spiral_opt.py` sweeps n, w, and s for each inductor. For each (n, w, s) it uses `solve_dout` to find the outer diameter that **keeps L unchanged**, then computes Q and SRF. The constraints:

| Constraint | Reason |
|---|---|
| d_out ≤ 1.15 × original | The floorplan has almost no room |
| d_in ≥ 0.3·d_out | The center must pass magnetic flux; filling the inner turns only adds resistance |
| SRF ≥ 2·f₀ | Keep margin |
| s ≥ 2 µm | Margin for DRC |
| The fractional part of the turns is unchanged (x.5 stays x.5) | The lead direction at both ends stays the same, so the existing routing still connects |
| The extra C_p does not exceed what the resonator can absorb | L_D: C_D goes from 0.21 to 0.17 pF; L_T: C_T 0.38 → 0.37 pF |

```bash
mkdir -p /root/rx5g_ch5/orig && cp design.py spiral.py /root/rx5g_ch5/orig/    # back up the original design before patch_v2
cd /root/rx5g_ch5/orig && python3 <tutorial>/tools/spiral_opt.py      # use the original inductances as the target
```

> **Two wrong turns**: The first version allowed the turns to become integers. The leads then went to the other side and the floorplan could not connect, so we added "fractional part unchanged." The second version required the SRF to stay at least 0.95 times the original, and **not a single inductor could improve**: raising Q needs wider lines, and widening always lowers the SRF. The real constraint is "can the extra C_p be absorbed by the resonator," and that became the last row of the table above.

### 8.4 Results

| Inductor | L (nH) | Original n / w / s / d_out | New n / w / s / d_out | Q (old → new) | SRF (GHz, old → new) | Extra C_p |
|---|---|---|---|---|---|---|
| L_G | 4.13 | 3.5 / 10 / 2 / 223.5 | 4.5 / 12 / 2 / 209 | 7.76 → **8.36** | 8.6 → 7.5 | 25 fF |
| L_S | 0.56 | 1.5 / 10 / 2 / 132.5 | 2.5 / 14 / 2 / 111.5 | 4.71 → **6.22** | 43.7 → 33.4 | 17 fF |
| L_D | 3.63 | 3.5 / 10 / 2 / 207 | 3.5 / 14 / 2 / 236.5 | 7.81 → **8.97** | 9.6 → 7.6 | 44 fF |
| L_T | 1.22 | 2.5 / 10 / 2 / 140 | 2.5 / 14 / 2 / 161 | 6.44 → **8.09** | 23.3 → 18.4 | 23 fF |
| L_F | 2.54 | 3.5 / 10 / 2 / 170 | 3.5 / 12 / 2 / 184 | 7.71 → **8.54** | 12.8 → 11.3 | 17 fF |
| L_W | 2.82 | 3.5 / 10 / 2 / 180 | 3.5 / 12 / 2 / 194 | 7.83 → **8.63** | 11.8 → 10.4 | 18 fF |

Q improves by about 17% on average, and L_S improves the most (+32%). L_S is only 0.56 nH. It used to be 1.5 turns with a long wire, and with 2.5 turns the same inductance needs a shorter wire.

On the LNA testbench (with ESD and C_EX 0.27 pF):

| | NF @ 3.5 GHz | S21 @ 3.5 GHz |
|---|---|---|
| Original spirals | 2.62 dB | 5.35 dB |
| Optimized | **2.45 dB** | 5.29 dB |

NF improves by 0.17 dB, mainly from L_G and L_S: their series resistance is right at the input, so the noise adds directly to NF.

> **Model limit**: Q comes from a lumped model, not from an electromagnetic simulation. Before tape-out, run at least one EM simulation on L_G, L_D, and L_T, for example FastHenry for inductance and resistance, or openEMS for full wave, to confirm Q and SRF.

---

## 9. Integration: The v2 Design

### 9.1 Write it back into the project

So far, topics 2, 5, 7 and the inductor optimization exist only in testbenches. `tools/patch_v2.py` writes them into the working copy. It can be run repeatedly, and it keeps the Windows line endings and BOM of the files:

| File | Change |
|---|---|
| `design.py` | Six new spirals; C_EX 0.27 pF; R_DEG 200 Ω; half-size tail transistor MTMH; C_D 0.17, C_T 0.37 pF; ESD_L = 100 µm |
| `blocks.py` | LNA gets two ESD diodes; mixer gets a split tail (mtma / mtmb) + R_DEG |
| `sim.py` | Loads the diode model libraries (`diode_typical` / `diode_ss` / `diode_ff`) |
| `lay_lib.py` | MIM_L_MK marker layer (topic 3); LVPWELL layer |
| `layout_top.py` | Split-tail layout, R_DEG, wide 50 Ω resistors placed horizontally, ESD cells, and the floorplan fixes of Section 9.3 |

The ESD diodes are drawn with the PDK's own generators (`draw_diode_nd2ps` / `draw_diode_pd2nw`). Each is a 100 × 1 µm strip, placed next to the RF pad:

```bash
klayout -b -r <tutorial>/tools/make_esd_cells.py -rd out=lay/fets     # esd_n.gds, esd_p.gds
python3 <tutorial>/tools/patch_v2.py
bash <tutorial>/tools/v2_build.sh                                       # generate GDS (about 30 s) + LVS (about 75 s)
```

![ESD diodes next to the RF pad (v2)](img/l_esd.png)

### 9.2 First LVS: 23 groups matched, 100 not matched

We ran LVS on the first generated v2. The result was **23 groups matched and 100 not matched**, and the report had three shorts: `d1,vdd18`, `gnd,n1`, `vddv,vtune`.

With this many mismatches, do not read them one by one. We changed several things, so **change one thing at a time** and see which one causes it. `tools/spiral_bisect.sh` swaps only one spiral each time (the other five revert to the original), regenerates the layout, and runs LVS:

```bash
bash <tutorial>/tools/spiral_bisect.sh NONE LG LS LD LT LF LW
```

| Only this one swapped | Short |
|---|---|
| None swapped | None (but still mismatched: see items 6 and 7 below) |
| L_G | `d1,vdd18` |
| L_S | `gnd,n1` |
| L_D | None (but DRC has diagonal lines) |
| L_T | `vddv,vtune` |
| L_F, L_W | None |

One inductor maps to one short, so the problem narrows down to a few routes.

### 9.3 The eight errors we found

| # | Symptom | Cause | Fix |
|---|---|---|---|
| 1 | `d1,vdd18` short | L_G got more turns, its inner lead moved left, and M1/M2 moved left with it. The Metal3 horizontal line of the cascode gate (going right to x = 392) now crossed the Metal3 straight line of d1 | Drop the gate straight down to the Metal4 supply line instead of using the Metal3 horizontal line |
| 2 | `gnd,n1` short | L_S got smaller, and its lead and the MetalTop route of s1 moved down by 12.5 µm and hit the lead stack at the inner end of L_G (g1) | Compute the L_S center from the new size so the lead stays at the original y = 881.25 |
| 3 | One side of the VCO resonator open | L_T got larger and the lead position changed; the resonator route still ended at the old lead position | Back-compute the center from "lead position + (d_out − w)/2," with the lead fixed |
| 4 | `vddv,vtune` short | The inner-end stack of L_T (14 µm wide) pressed on the Metal3 straight line of vtune | Route vtune left under L_T to x = 630, then up |
| 5 | DRC: Metal4 diagonal lines, off grid | The L_D center was hard-coded as `dd[0] − 98.5` (98.5 = (207 − 10)/2, true only for the old size), so the lead and the drain did not line up and the two points were joined by a diagonal line | Same as item 3: compute the center with a formula. L_D got larger and hit the vdd18 supply line, so the supply line moved outward |
| 6 | `lo1,lo2` short, DRC Via errors | The 100 Ω ppolyf_u_1k is only 2 µm long, so the 6 µm via stacks at the two ends overlapped (left over from the material change in topic 1) | Move the stacks 5 µm away from the resistor heads and connect with Metal2 |
| 7 | ESD nd2ps not extracted | The official LVS rule deck uses the LVPWELL layer to get the P terminal of nd2ps, and the PDK diode generator does not draw this layer | Add a LVPWELL patch around the diode |
| 8 | All devices matched, only the GND net mismatched | gLayout puts dummy devices at both ends of each transistor group; there is one more group (the tail went from one group to two), and the LVS netlist still had the old count | `lvs_netlist.py` adds them automatically from the design |

In addition, DRC caught one HRES.4 error: the width of the 2000 Ω short resistor is 1.115 µm. The resistor is drawn at ±w/2 from the center, and 0.5575 µm is not on the 5 nm grid. After rounding, the RESISTOR layer enclosure was only 0.399 µm. The fix is to round the width to 10 nm.

> **Lesson of this section**: **hard-coded coordinates in a layout generator each hide the size of some device**. Numbers like 98.5, x = 392, and y = 800 silently break when a device changes. A good generator should compute positions from the real endpoints (leads, bbox) of the devices. All these fixes were changed into formulas, so the next change of inductor size will not hit them again.

After the fixes:

```text
Congratulations! Netlists match.
matched: 65   not matched: 0
```

### 9.4 The v2 layout

![Full chip: Chapter 4 and v2](img/l_chip.png)

![LNA area: L_G becomes 4.5 turns, L_S becomes 2.5 turns, and the ESD appears next to the pad](img/l_lna.png)

![Mixer tail: one tail becomes two, with R_DEG in the middle](img/l_mix.png)

(The screenshots hide the Metal1 ground fill. Otherwise the whole picture would be Metal1.)

---

## 10. Final Verification: The v2 Deliverables

### 10.1 Physical verification

```bash
bash <tutorial>/tools/v2_build.sh                 # GDS + LVS
TAG=v2 bash <tutorial>/tools/chip_drc.sh main     # full-chip DRC (about 7 minutes)
```

| Item | Chapter 4 | v2 |
|---|---|---|
| LVS (official rule deck, device level) | Match was only reached in Chapter 5, topic 3 | **Netlists match, all 65 groups matched** |
| DRC main (661 rules) | 4 MSLOT.1 | **4 MSLOT.1** (the same large metal areas, none added) |

MSLOT.1 says "metal wider than 30 µm must be slotted." All four are the large power/ground metal areas that already existed in Chapter 4. Chapter 4 explained them, and they are handled with a fill tool before tape-out. None of the new items in v2 added a new DRC error. Before the fixes in Section 9, the same DRC caught 289 errors (via stack overlaps, Metal4 diagonal lines, HRES.4).

### 10.2 Post-layout system simulation: all 15 corners lock

```bash
TAG=v2 bash <tutorial>/tools/run_corners.sh       # uses the v2 routes.json, 15 conditions
```

![Full-system corner gain of v2: the Chapter 4 fixed version (topic 1) and v2](img/f10_v2_corners.png)

| Corner | CG after topic 1 fix (−40 / 27 / 85 °C) | v2 CG (−40 / 27 / 85 °C) | v2 LO amplitude (27 °C) |
|---|---|---|---|
| typical | 31.9 / 28.1 / 24.4 | 27.0 / **24.8** / 22.4 | 0.67 V (was 0.52) |
| ff | 33.2 / 29.0 / 26.3 | 27.9 / 25.5 / 23.5 | 0.72 V |
| ss | 29.2 / 24.6* / 19.7 | 24.1 / 22.0 / 19.4 | 0.63 V |
| fs | 32.6 / 29.3 / 26.2 | 27.2 / 25.5 / 23.4 | 0.68 V |
| sf | 30.1 / 26.5 / 22.2 | 26.3 / 23.6 / 21.0 | 0.65 V |

\* The ss 27 °C point of topic 1 did not fully lock. In v2 **all** 15 conditions are locked (|f_LO − 3.6 GHz| < 3 MHz).

Splitting the gain (typical 27 °C):

| | After topic 1 fix | v2 | Reason |
|---|---|---|---|
| LNA part | 22.3 dB | **23.8 dB** | Higher Q of L_G, L_S, L_D |
| Mixer part | 5.8 dB | 1.0 dB | R_DEG 200 Ω (traded for linearity) |
| LO amplitude | 0.52 V | **0.67 V** | Higher Q of L_T, so larger VCO amplitude |
| System CG | 28.1 dB | 24.8 dB | |

Three observations:

1. **The effect of inductor optimization shows up in the system**: the LNA gains 1.5 dB, and the VCO amplitude is 30% larger.
2. **The spread across corners is smaller**: the gap between the highest and lowest CG goes from 13.5 dB to 8.5 dB. With source degeneration, the mixer gain is set by R_DEG, so it depends less on the corner variation of g_m. With a larger LO amplitude, the switches switch more completely.
3. **Typical CG is 24.8 dB, 0.2 dB short of the spec**. This is the trade-off foretold in Section 7, and the inductor optimization recovered most of it.

### 10.3 LNA and linearity

```bash
bash <tutorial>/tools/v2_checks.sh
```

| Item | At the end of topic 5 (old inductors, pre-layout parasitics) | v2 post-layout |
|---|---|---|
| typical NF @ 3.5 GHz | 2.96 dB | **2.80 dB** |
| Worst S11 at six corners (3.3-3.8 GHz) | −11.4 dB | −10.7 dB |
| Band with S11 < −10 dB at six corners | - | 3.00-3.84 GHz (ss) to 3.17-4.13 GHz (ff), all cover n78 |
| IIP3 (typical) | −14.8 dBm (original design) | **−9.1 dBm** |
| IIP3 (ss 85 °C / ff −40 °C) | - | −8.6 / −10.5 dBm |

IIP3 uses the fast testbench of Section 7. The IM3 slope is 3.01 at all three points.

### 10.4 Spec summary

| Spec | Target | Chapter 4 | v2 | |
|---|---|---|---|---|
| Band S11 < −10 dB (3.3-3.8 GHz, six corners) | All covered | ff corner does not cover 3.3 GHz | All covered, worst −10.7 dB | ✔ |
| LNA NF (typical) | - | 2.57 dB (no ESD) | 2.80 dB (with ESD) | Inductor optimization offsets half of the ESD cost |
| System CG (typical 27 °C) | ≥ 25 dB | 28.8 dB | 24.8 dB | ✘ 0.2 dB short |
| System CG (worst of 15 corners) | - | **−8.4 dB** (ss 85 °C) | 19.4 dB | ✔ Big improvement |
| IIP3 | ≥ −11 dBm | −14.8 dBm | −9.1 dBm | ✔ |
| LO lock (15 corners) | All | - | All | ✔ |
| ESD | Yes | None | Dual diodes 100 µm | ✔ (no supply clamp) |
| LVS / DRC | clean | LVS-lite | match / only MSLOT left | ✔ |

---

## 11. Summary: What This Chapter Taught

| Topic | What we learned |
|---|---|
| 1 | Run corners on the **whole chain** and **lock the frequency**. When gain drops, first split it by stage, then look at the **DC operating point**. When choosing a resistor, look at its **corner variation**: silicided poly is a wire, not a precision resistor |
| 2 | Look for the **cheapest knob** first (the size of one capacitor) |
| 3 | To debug LVS, find what the mismatched items have in **common**. The official rule deck can also have gaps. LVS cannot check inductors in RF circuits |
| 4 | **Quantify the benefit before changing**. When the parasitics have already been absorbed by retuning, shortening the route detunes it instead |
| 5 | ESD is part of the matching network and must be **designed together** with it |
| 6 | The IRR of an I/Q receiver is dominated by **LO phase error**. A hard-switching mixer is not sensitive to amplitude error |
| 7 | The gain-versus-linearity trade-off goes back to the **system budget**. It cannot be solved inside one block alone |
| 8 | Compare inductor Q at the **same inductance**. The real limit is whether the resonator can absorb the parasitic capacitance |
| 9 | When many changes come in together, **change one at a time** to locate the error. Hard-coded coordinates in a generator are hidden dependencies |

---

## 12. Not Done Yet (Topics for v3)

1. **System gain 0.2 dB short**: add an amplifier stage at IF (the IF frequency is low, so it is easy to make linear), or lower R_DEG to 150 Ω, and redo the trade-off with the platform of Section 7.
2. **I/Q mixer** (topic 6): needs a second mixer, 90° LO generation (divide-by-two or polyphase filter), and IF combining. It is an architecture change.
3. **Rail clamp**: the ESD diodes discharge current to VDD18, so a clamp circuit from VDD18 to GND is still needed to complete the path.
4. **System NF** was not rerun with v2. The LNA NF has been measured, but the lower mixer gain makes the later stages contribute a bit more noise.
5. **Electromagnetic simulation of the inductors**: the Q comes from a lumped model.
6. **Metal slotting and density** (MSLOT, density): the fill step before tape-out.

---

## Appendix: Simulation Records of This Chapter

| Record | Content |
|---|---|
| `logs/corners_v11.log`, `logs/corners_fix.log` | The 15 locked results of topic 1, before and after the fix |
| `logs/mixer_op_fix.log` | Mixer operating point after the topic 1 fix |
| `logs/lna_ff_fix.log` | C_EX sweep of topic 2 |
| `lvs/report_final.txt` | Final LVS report of topic 3 (Chapter 4 layout) |
| `logs/esd_lna.log` | Topic 5 |
| `logs/iq_tb.log` | Topic 6 |
| `logs/spiral_opt.log`, `data/spiral_opt.json` | Inductor optimization of Section 8 |
| `lvs/report_v2.txt` | LVS report of v2 (all 65 groups matched) |
| `logs/chip_drc_v2_main.log`, `.lyrdb` | Full-chip DRC of v2 |
| `logs/corners_v2.log` | The 15 locked results of v2 |
| `logs/lna_v2.log`, `logs/lin_v2.log` | v2 LNA at six corners and IIP3 |
| `data/*.json*` | All data (`tools/figs_ch5.py` draws the plots from it) |
