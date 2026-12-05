# Chapter 4 (Capstone): Finish a Receiver System Project from Scratch: the RX-5G n78 Receiver Front End

> English translation of the Chinese original (GUIDE_RX5G_System.md), made with Claude. If anything differs, the Chinese version is authoritative.

The first three chapters practiced "simulation", "drawing and the PDK", "layout and verification", and "the design of a single circuit". This chapter ties them all together: **how a real system project goes, step by step, from one line of specification to a complete chip, a report, and a handoff document.**

The example is `projects/rx5g_student` in this repo: a receiver front end for the 5G NR n78 band (3.3–3.8 GHz). It contains an LNA, a Gilbert mixer, an LC VCO, an LO buffer, a low-pass filter, a Wilkinson divider, and a bias circuit, all built on GF180MCU, with a layout of 1.86 × 1.50 mm.

> **Where this chapter comes from**: RX-5G is the original author's project. The values, scripts, layout, and report (`report/rx5g_system_report_v1.1.pdf`) are all results of the original project. This chapter **uses that project as teaching material** and organizes it into 12 steps. It explains what to do at each step, why, how to check it, and which pitfalls came up.
>
> To make sure every number in the material holds up, we **re-ran the whole project from scratch** in WSL: all block simulations, the full-system transient, P1dB/IIP3, system noise, phase noise, LVS-lite, and a full-chip DRC re-run with the PDK's official rule files. The comparison table of our re-run against the original report is in Section 13. The layout (GDS) itself was not regenerated. The reason is in Step 7.

---

## 0. Before You Start: Set Up Your Own Workspace

### 0.1 Project structure

Spend 10 minutes first to understand what a system project "looks like":

| File | Role | In one sentence |
|---|---|---|
| `design.py` | **The only source of values** | All transistor sizes, capacitors, resistors, and inductors are written here. The netlists and the layout both read it |
| `blocks.py` | Block subcircuits | Generates the SPICE subcircuits of the LNA, mixer, VCO, and so on from `design.py`, and can add wire parasitics |
| `spiral.py` | Spiral inductor model | The PDK has no inductor, so we compute it ourselves (Chapter 3, Section 4.2) |
| `sim.py` | Simulator interface | Writes the netlist, calls ngspice, reads the data back |
| `tb_lna.py`, `tb_mixer.py`, `tb_vco.py`… | Block testbenches | Each block is simulated alone and prints its key metrics |
| `system.py` | Full-system assembly | Connects all blocks, pads, and wire parasitics into one netlist and runs a transient to measure conversion gain |
| `sys_meas.py`, `nf_sys.py`, `pn_vco.py` | System metrics | P1dB/IIP3, system noise figure, phase noise |
| `layout_top.py`, `lay_lib.py`, `lay_fets.py` | Layout | Generates the full-chip GDS and records the R, L, C of every wire segment |
| `run_drc.py`, `lvs_lite.py` | Verification | Full-chip DRC, connectivity check |
| `reference/data/` | Reference answers | The data used in the report. **Do not overwrite** |
| `HANDOFF.md` | Handoff document | For the next person who takes over: design decisions, pitfalls, next steps |

> **The first principle of a system project: every value lives in exactly one place.** If a capacitor value is written in the netlist, the layout script, and the report at the same time, and you change one and forget another, you are no longer simulating what you drew. RX-5G defines everything once in `design.py`, and all other programs read it.

### 0.2 Create a working copy

Do not run directly in the project folder inside the repo: the simulations overwrite `data/`. Use a script to copy the project to the WSL home directory (the Linux file system is much faster than `/mnt/d`):

```bash
cd /mnt/d/cursor/openPDK/docs/rx5g_system_tutorial
bash tools/setup_workcopy.sh
```

![Create the working copy](img/t01_setup.png)

It does four things: it copies the project to `/root/rx5g_work/projects/rx5g_student`. It links the repo's `pdk/` there (`sim.py` looks for the ngspice models there). It changes the simulator in `sim.py` from Windows `ngspice_con.exe` to WSL `ngspice`, **the only line changed in the whole project**. Finally, it sets ngspice to use only one thread in `~/.spiceinit` (see the warning below for the reason).

After that, all commands run inside the working copy:

```bash
cd /root/rx5g_work/projects/rx5g_student
```

You can also re-run the whole project at once (about 25 minutes, results saved in the tutorial folder's `logs/`):

```bash
bash /mnt/d/cursor/openPDK/docs/rx5g_system_tutorial/tools/run_all.sh
```

> **A pitfall from the re-run: CPU oversubscription.** By default, ngspice 45.2 in WSL starts as many parallel threads per process as there are CPU cores (12 on this machine). The project's `sys_meas.py`, `nf_sys.py`, and `block_data.py` start several ngspice processes at once, for example 4 × 12 threads = 48 threads competing for 12 cores. As a result every simulation was 10–20 times slower, and one mixer sweep did not finish in 17 minutes, which looked like the "simulation is stuck". The `OMP_NUM_THREADS` environment variable has no effect on this ngspice version. You have to write the line `set num_threads=1` in `~/.spiceinit` (`setup_workcopy.sh` already adds it). After this change, the same system transient dropped from over 10 minutes to 31 seconds, and the "stuck" sweep finished in 37 seconds.
>
> **Lesson**: when a simulation "never finishes", first check the load average from `uptime` and the CPU use from `ps`. Confirm whether the circuit really is hard to converge, or whether the computer is fighting itself for resources.

### 0.3 Overall roadmap

![Project roadmap: 12 steps; post-layout debugging goes back to change values or layout](img/f0_roadmap.png)

A system project is **not a straight line**. Step 10 (post-layout simulation) almost always finds problems. You then go back to Step 5 to change values, or back to Step 7 to change the layout, and re-run all the later steps. RX-5G went back and forth several times (Step 10). Leave time for this when you plan the schedule.

---

## Step 1: Specifications and Frequency Planning

### Goal

Turn "build a 5G receiver" into a **table of numbers that can be checked**.

### Specification table

| Item | Target | Why |
|---|---|---|
| RF band | 3.3–3.8 GHz (3GPP n78), center 3.5 GHz | System specification |
| LNA S11 | < −10 dB over the whole band | The antenna is 50 Ω |
| LNA NF | < 3 dB | The first stage sets the overall sensitivity |
| System conversion gain | > 25 dB | Amplify the weak signal enough for the later stages (the filter and amplifier before the ADC) |
| Input P1dB | > −30 dBm | Must not compress with large signals |
| IIP3 | > −20 dBm | Strong nearby interferers must not create intermodulation |
| VCO tuning range | Covers 3.5–3.7 GHz | Must lock at f_LO and cover process variation |
| LO output | > −20 dBm per port, HD2 and HD3 < −40 dBc | For measurement or the next stage |
| DC power | < 50 mW | |
| Area | ≤ 3 mm² | Chip cost |

### Frequency planning: why low-IF and f_LO = 3.6 GHz

The receiver must bring the 3.5 GHz signal down to a low frequency. Three common architectures:

| Architecture | Method | Advantage | Drawback |
|---|---|---|---|
| Superheterodyne (high IF) | IF of several hundred MHz or more | The image is easy to filter | Needs an off-chip filter |
| Zero-IF (direct conversion) | f_LO = f_RF, IF = 0 | No image problem | DC offset, flicker noise, and LO leakage fall right on the signal |
| **Low-IF** | **f_LO = 3.6 GHz, IF = 100 MHz** | Avoids DC and flicker noise, and the IF is low enough to handle | **The image is at 3.7 GHz, inside the band** |

RX-5G chose low-IF. Note its cost: the image frequency f_LO + f_IF = 3.7 GHz (or, more generally, f_IM = 2 f_LO − f_RF) **falls inside the n78 band**, and the LNA and filter in front cannot block it. In its system noise simulation, the original project measured that the conversion gain at the image (3.72 GHz) is only 3.1 dB lower than at the signal, which means **there is almost no image rejection**. A real product would use a quadrature (I/Q) mixer with a polyphase filter to cancel the image. This design deliberately does not do that, and leaves it for later (Section 14).

> **A lesson for the specification stage**: when you write down the specifications, also write down "which problems this architecture does **not** handle". They do not go away by themselves. They just show up later in system simulation or measurement.

---

## Step 2: System Budget (Before Designing Any Circuit)

### Goal

**Allocate** the system specifications to each block: how much gain and NF the LNA needs, and how noisy and how linear the mixer may be.

### Theory

Two formulas govern the whole receive chain:

```text
Friis (noise):    F_total = F1 + (F2 − 1) / G1 + (F3 − 1) / (G1·G2) + …
Cascaded IIP3:    1 / IIP3_total = 1 / IIP3_1 + G1 / IIP3_2 + (G1·G2) / IIP3_3 + …
```

- The larger the first-stage gain G1, the more the later-stage noise is "divided away" → **good noise**.
- But the same G1 also amplifies the signal before it goes to the later stages, so they saturate sooner → **poor linearity**.

### Method

`tools/budget.py` does this calculation with **typical planning values** (not simulation results):

```bash
cd /mnt/d/cursor/openPDK/docs/rx5g_system_tutorial
python3 tools/budget.py
```

| | Gain | NF | IIP3 |
|---|---|---|---|
| LNA (planning value) | 15 dB | 2.5 dB | −5 dBm |
| Mixer (planning value, SSB) | 10 dB | 12 dB | +5 dBm |
| **Cascaded result** | **25.0 dB** | **3.52 dB** | **−11.2 dBm** |
| System specification | > 25 dB | — | > −20 dBm |

![Output of the budget calculation](img/t02_budget.png)

Although the mixer has a 12 dB NF, after the LNA's 15 dB gain it makes up only 38 % of the total excess noise (F − 1).

![Two sides of LNA gain: better noise, worse linearity](img/b1_budget.png)

This figure is the core trade-off of system design: raising the LNA gain from 15 dB to 25 dB improves the system NF by only about 0.5 dB more, while IIP3 drops by almost 10 dB.

> **Compare with the final result**: RX-5G finally reached a system conversion gain of 28.6 dB (higher than planned), a system SSB NF of 3.3 dB, and an IIP3 of −16.0 dBm, which is 5 dB worse than the planned −11 dBm. The original report's own conclusion is also "once the gain is high, linearity is the weak point of this front end". **The budget table predicted this at the very start.**

---

## Step 3: Architecture and Power Planning

![System block diagram (from the original project; the die size at the bottom of the figure is the v1.0 size of 2.0 × 1.5 mm, which v1.1 reduced to 1.86 × 1.50 mm)](img/p_fig_sys_block.png)

### Six blocks

| Block | Architecture | Supply | In one sentence |
|---|---|---|---|
| LNA | Inductive source degeneration plus cascode | VDD18 (1.8 V) | The whole of Chapter 3 |
| Mixer | Double-balanced Gilbert cell | VDD33 (3.3 V) | RF × LO → 100 MHz IF |
| VCO | NMOS cross-coupled LC, MOS varactor | VDDV (1.8 V) | 3.45–3.92 GHz |
| LO buffer | Differential pair, 50 Ω back termination | VDDV | Isolates the VCO and drives 50 Ω |
| π low-pass plus Wilkinson | Lumped components | — | Filters LO harmonics and splits into two paths |
| Bias | One 100 µA reference current plus current mirrors plus dividers | VDD33 | Biases all blocks |

### Three supplies: why they are separate

- **The VCO is separate from the other circuits** (VDDV): the large-amplitude current of the VCO creates 3.6 GHz ripple on the supply line. If it shared a supply with the LNA, it would couple into the most sensitive input. In the other direction, current changes in the LNA or mixer would also modulate the VCO frequency (pulling).
- **The mixer uses 3.3 V** (VDD33): the Gilbert cell stacks three layers of transistors (tail current, RF pair, LO switches) plus a 1 kΩ load, and 1.8 V cannot stack that high.
- **The LNA uses 1.8 V**: nfet_03v3 is enough, and the power is low.

### Bias: one reference current feeds all blocks

An external 100 µA reference current goes through current mirrors to make V_B (for the LNA) and V_BT (for the tail currents of the mixer, VCO, and buffer, with ratios of 20, 45, and 40). The two common-mode voltages come from resistor dividers (2.30 V and 1.60 V). The benefits: **during measurement you adjust only one current, and all blocks scale in proportion**. Under process variation, the current mirrors keep the block currents relatively stable (Chapter 3, Section 10: the LNA current changes only ±5 % across corners).

---

## Step 4: Build a Single Source of Values (design.py)

Open `design.py` and all the values are clear at a glance:

```python
F_RF, F_LO, F_IF = 3.5e9, 3.6e9, 100e6
VDD_LNA, VDD_VCO, VDD_MIX = 1.8, 1.8, 3.3
IBIAS = 100e-6
SPIRALS = {"LG": Spiral("ind_lg", 3.5, 10, 2, 223.5), ...}     # turns, line width, spacing, outer diameter
FET = {"M1": dict(w=100, nf=10, m=2, l=0.28), ...}             # transistors
C = {"CIN": 3.0e-12, "CD": 0.21e-12, ...}                       # capacitors (MIM)
R = {"RBG": 10e3, "RL": 1000.0, ...}                            # resistors (poly)
```

A few good habits in how it is written:

- **Comments say why**, not only what. For example `"CD": 0.21e-12,  # LNA drain tank trim, retuned post-layout (0.29 pF pre-layout)`. Three months later you will forget why it is 0.21.
- Transistor width uses the **total width** (BSIM4 convention), and the finger count is written separately, so the layout and the netlist do not differ by a factor of nf.
- The actual sizes of MIM capacitors and resistors are computed from the values by functions (for example `mim_side()`). **Do not calculate sizes by hand.**

---

## Step 5: Block Design and Testbenches

Every block needs its own **testbench**: one program, one command, printing all the key metrics of that block. Then every time you change a value, you know within 30 seconds whether it got better or worse.

### 5.1 LNA (Chapter 3)

```bash
python3 tb_lna.py          # pre-layout
python3 tb_lna.py post     # post-layout (with wire parasitics added)
```

| | S11 | S21 | NF | K | S11 < −10 dB | I_DD |
|---|---|---|---|---|---|---|
| Pre-layout | −14.5 dB | 6.5 dB | 2.27 dB | 16.0 | 3.26–4.26 GHz | 3.56 mA |
| Post-layout | −14.1 dB | 5.6 dB | 2.57 dB | 17.4 | 3.30–4.41 GHz | 3.52 mA |

![Block testbenches: LNA pre- and post-layout, mixer, VCO](img/t03_blocks.png)

(The NF here is the value from the `.sp` analysis. Chapter 3 got 2.35 dB with `.noise`, a difference of 0.08 dB.) See Chapter 3 for design details.

### 5.2 Gilbert mixer

![Mixer circuit (from the original project)](img/p_sch_mixer.png)

**Theory**: with an ideal square-wave LO, the conversion gain of a double-balanced Gilbert cell is

```text
CG = (2/π) · gm_RF · R_L
```

With the RF pair gm = 7.78 mS and R_L = 1 kΩ → CG = 13.9 dB (upper limit).

```bash
python3 tb_mixer.py
```

```text
Vrf(gate)=4.91 mV  Vif,diff=13.86 mV  CG=9.02 dB      current 2.69 mA
```

The simulation gives only **9.0 dB**, 4.9 dB less than the formula. The reasons: the LO is a sine wave, not a square wave (during commutation all four switches conduct at the same time and current is wasted). Also, at 3.5 GHz the parasitic capacitance of the internal nodes n1 and n2 shunts away part of the RF current. **The formula gives the upper limit and the simulation gives the real value.** The report should state clearly how much they differ and why.

![Mixer: IF waveform and spectrum, CG vs. LO amplitude and R_L sweeps (from the original project)](img/p_fig_mixer.png)

Two sweeps decide the design point:

- **LO amplitude**: CG saturates above about 0.45 V_pk. The actual VCO amplitude at the mixer gate is 0.52 V_pk, in the flat region, so VCO amplitude drift does not affect the gain.
- **R_L**: 1.0–1.3 kΩ is best. If it is larger, the DC drop pushes the LO switches into the triode region and CG goes down instead.

### 5.3 LC VCO

![VCO circuit (from the original project)](img/p_sch_vco.png)

**Theory**:

```text
Oscillation frequency   f_osc = 1 / (2π √(2·L_T·C_diff))     → 3.6 GHz needs C_diff ≈ 0.76 pF
Start-up condition      gm (cross pair) > 1 / R_p,  R_p = Q·ω·L_eff ≈ 182 Ω   → gm > 5.5 mS
```

L_T is 1.22 nH per side (Q = 6.3). C_diff is made of the fixed capacitor C_T, the MOS varactor, and the transistor and load capacitances. The tail current of 5.21 mA gives enough start-up margin.

```bash
python3 tb_vco.py      # single point
python3 sweep_vco.py   # tuning curve
```

```text
f=3.5975 GHz  Vdiff,pk=1.094  LOgate,pk=0.520  LO1=-18.4 dBm  HD2/HD3 at LO1=-49.0/-66.5 dBc  Itail=5.21 mA
```

Tuning range: for V_TUNE from 0 to 1.5 V, 3.454 → 3.920 GHz. This covers 3.6 GHz with margin on both sides (for process variation and the frequency shift after layout).

![VCO: start-up, steady-state waveform, tuning curve (from the original project)](img/p_fig_vco.png)

### 5.4 LO buffer, low-pass filter, Wilkinson

![LO chain circuit (from the original project)](img/p_sch_lochain.png)

- **Buffer**: a differential pair separates the VCO from the external 50 Ω load. The loads on the two sides are symmetric (R_D and the dummy load R_DUM are both 50 Ω), so that both sides of the VCO tank see the same load. Otherwise frequency and amplitude become unbalanced. The cost: the 50 Ω back termination uses a lot of power, and the VCO plus buffer take half of the chip power (16.6 mW).
- **Wilkinson divider** (learned in the microwave course): a lumped π network replaces the quarter-wavelength line (λ/4 at 3.6 GHz is several millimeters on a chip):

  ```text
  L_W = √2·Z0 / ω0 = 3.13 nH,   C_W = 1 / (√2·Z0·ω0) = 0.625 pF,   R_ISO = 2·Z0 = 100 Ω
  ```

- **π low-pass**: the cutoff frequency is placed between f_LO and 2f_LO, to suppress the second and third LO harmonics.

Results (`block_data.py`): S21 = −5.4 dB at f_LO (an ideal split is −3 dB, and the rest is inductor loss) and −29.7 dB at 2f_LO. The LO output is −18.4 dBm per port, and HD2/HD3 = −49/−67 dBc, which meets the specification.

![S-parameters of the low-pass plus Wilkinson (from the original project)](img/p_fig_lochain.png)

### 5.5 Bias

```text
V_CM,LO = 3.3 × (19.6 + 44.8) / (28 + 19.6 + 44.8) = 2.30 V
V_CM,RF = 3.3 × 44.8 / 92.4 = 1.60 V                      divider current 35.7 µA
```

The bias circuit is not eye-catching, but **all blocks depend on it**. The testbench must confirm that every tail current matches the design ratio, every bias point has its transistor in saturation, and every block still works with the reference current at ±20 %.

---

## Step 6: System Assembly (Pre-Layout)

Connect all blocks, the pad models (0.15 pF, 1 nH bond wire), and the decoupling capacitors into one netlist and run a transient:

```bash
python3 system.py pads cd=0.29 vt=0.68
```

The pre-layout conversion gain is **30.08 dB** (RF input −40 dBm, LO 3.597 GHz).

![System transient: pre-layout (top) and post-layout (bottom) LO frequency, IF, conversion gain, and supply currents](img/t04_system.png)

> **Why add `cd=0.29 vt=0.68`?** The C_D in `design.py` is already the **post-layout** re-tuned value of 0.21 pF (Step 10). If you run `python3 system.py pads` directly, the pre-layout netlist gets the post-layout C_D, the drain resonance is off, and the gain is only 27.1 dB, 3 dB below the correct value. When we re-ran this chapter we got 27.1 dB first, and only `HANDOFF.md` told us that the pre-layout conditions were C_D = 0.29 pF and V_TUNE = 0.68 V. **The "single source of values" stores only the latest values. To reproduce an old result, you must record the conditions of that time separately.**

> **The first check of system simulation: cross-validation.** Do not look at only one number. The original project cross-checked three ways:
> 1. The `.sp` S21 of the LNA is 5.59 dB, and the voltage gain measured in the transient at the same bias is 5.58 dB.
> 2. Mixer: the square-wave formula gives 13.9 dB vs. 9.0 dB in simulation. The direction and the reason of the difference make sense.
> 3. Full-chain gain with an ideal LO is 28.81 dB, vs. 28.7 dB with the real VCO.
>
> You trust that the netlist is not wired wrong only when two methods agree.

---

## Step 7: Full-Chip Layout

![Full-chip layout 1.86 × 1.50 mm (from the original project, with the Metal1 ground plane)](img/p_lay_chip.png)

![The same layout with the ground plane hidden, so all the routing is visible](img/p_lay_chip_nofill.png)

### Floorplan (block placement)

| Position | Content | Reason |
|---|---|---|
| Left | RF GSG pad plus LNA (three inductors) | Shortest RF input path |
| Center | Mixer and VCO | The VCO has to feed both the mixer and the buffer |
| Right | LO buffer, low-pass, Wilkinson; LO pads at the top and bottom edges | LO output far from RF input |
| Lower left | Bias | |
| Next to each supply pad | Decoupling capacitor | Decoupling must be "close by" (Step 10) |

### Layer assignment

| Metal | Use |
|---|---|
| Metal5 (11 kÅ thick) | RF/LO signals, spiral inductors |
| Metal4 | Supply, V_B |
| Metal3 | V_BT, V_TUNE, I_BIAS |
| Metal2 | The two common-mode voltages |
| Metal1 | Full ground plane, with openings around inductors, MIMs, and pads |

**Set the layer rules first, then draw the wires.** Then crossing wires do not collide on the same layer, and parasitics are easier to estimate.

### Generate the layout

The layout is generated by a program (the same method as Chapter 2): gLayout generates the transistors, and the rest (passive components, routing, ground plane, pads) is drawn with the KLayout API by `layout_top.py` plus `lay_lib.py`.

```powershell
D:\cursor\openPDK\tools\glayout-venv\python.exe layout_top.py      # run on Windows
```

It writes three files at the same time: `lay/rx5g_top.gds`, `lay/routes.json` (R, C, L of every wire segment), and `lay/area.json` (area of each block). **We did not regenerate the layout in this chapter's re-run**: once regenerated, `routes.json` changes, and the original report's post-layout numbers would no longer be the reference baseline (the README also warns about this).

> **A pitfall of the original project**: the earliest version took MetalTop (53/0) as the top metal, but that layer exists only in the 6-layer-metal process. This process has 5 layers, and the top layer is Metal5 (81/0). **Before layout, check the PDK's layer table and process options** (Chapter 2, Section 2.2).

---

## Step 8: DRC and LVS-lite

### 8.1 Full-chip DRC

The original project ran the full-chip DRC with a copy of the rule file shipped with gLayout. It took about 25 minutes and found **0 violations**. In this chapter, in WSL, we re-ran it with the **official PDK rule files installed by ciel**, with the same process options (5LM, 11 kÅ, MIM option A), in about 11 minutes:

```bash
cd /mnt/d/cursor/openPDK/docs/rx5g_system_tutorial
bash tools/chip_drc.sh main
bash tools/chip_drc.sh density
```

The result is **not 0**:

| Check | Violations | Content |
|---|---|---|
| Main rules | **MSLOT.1 × 4** | "Metal wider than 30 µm must be slotted." One is the full Metal1 ground plane (a single sheet of 1860 × 1500 µm). The other three are metal plates about 50–75 µm wide (near the decoupling capacitors, in the pad area, and the supply strips between blocks) |
| Density | **7 items** (M5.4 and MT.3 are the same Metal5 layer in a 5-layer-metal process, so it is really 6 problems) | The chip has no fill: Metal2–5 coverage is only 9–11 % (the rule requires > 30 %), Poly2 is 0.1 % (> 14 %), and COMP is too low (> 25 %). Metal1 passes because of the full ground plane, with 75 % coverage |

![Full-chip DRC result (official PDK rule files)](img/t06_chip_drc.png)

Why did the original project not catch it? The rule file versions differ. The one shipped with gLayout is an older copy and does not contain the metal slot rule. Density is in a separate rule file, which the original project did not run.

Both items are **work that must be added before real tape-out**:

- **Metal slotting**: large metal areas deform and peel in the process because of stress and chemical-mechanical polishing (CMP). The ground plane must become a mesh or have regular slots, and wide supply strips must be slotted or split into several parallel strips.
- **Fill**: use the PDK fill script from Chapter 2 to add dummy metal in the empty areas. In RF circuits, draw no-fill regions around inductors, MIMs, and transmission lines.

> **Lesson**: "0 violations" in DRC is valid only for **that one rule file**. Before real tape-out, always use the **latest** rule file specified by the foundry (or the shuttle service), and run the main rules, density, and antenna checks (Chapter 2, Section 9).

### 8.2 LVS-lite (connectivity check)

The original project did not do the full device-level LVS of Chapter 2. It did an "LVS-lite" instead: it extracts the connectivity of metal and vias from the layout, then checks it with the text labels at each terminal. **One net with two names is a short, and one name on two nets is an open.**

```bash
klayout -b -r tools/klayout_run.py -rd script=lvs_lite.py
```

![LVS-lite: 333 labels, 38 nets, no shorts, no opens](img/t05_lvs_lite.png)

(`lvs_lite.py` uses the Python module `klayout.db`. Python 3.14 in WSL does not have that package, so `tools/klayout_run.py` runs it inside KLayout's built-in Python, with exactly the same interface.)

> **LVS-lite is not LVS**: it does not check devices (transistor sizes, capacitor values), and it cannot see shorts or opens on wires without labels. The full LVS of Chapter 2 extracts every device and its parameters. Before real tape-out, you should run a full LVS on every block.

---

## Step 9: Parasitic Extraction

Every metal segment in the layout is a small resistor and a small inductor, plus capacitance to ground. When `layout_top.py` draws each wire segment, it also computes from length, width, and layer:

- R = sheet resistance × length / width (sheet resistance from the PDK)
- C = area capacitance + fringe capacitance (to the substrate)
- L = Grover's straight-wire inductance formula

They are stored in `lay/routes.json`, 53 segments in total. The segments that matter most for RF:

| Net | Layer | Length | R | C | L |
|---|---|---|---|---|---|
| lnaout (LNA → mixer) | M5 | 753.8 µm | 8.94 Ω | 73.4 fF | 851 pH |
| tp_mix (VCO → mixer LO+) | M5 | 283.0 µm | 1.89 Ω | 28.0 fF | 277 pH |
| tp_buf (VCO → buffer) | M5 | 491.0 µm | 3.27 Ω | 48.6 fF | 535 pH |
| s1 (M1 source → L_S) | M5 | 106.4 µm | 0.53 Ω | 11.9 fF | 79 pH |

(Values from the original project's report.)

**How you put them into the netlist matters**: long wires between blocks use "series R–L with C/2 to ground at each end". Short wires inside a block get only capacitance to ground.

> **The most painful lesson of the original project (HANDOFF.md calls it a "lesson learned in blood")**: one supply has many branches. The earliest model put the resistances of all branches **in series** into the netlist, which pretends that all the current flows through all the wires. The supply impedance in the model was badly overestimated, and the LNA gain "collapsed". The right way is to **split by the real topology**: one segment from the pad to the decoupling capacitor, and one segment from the decoupling capacitor to each load. When the parasitic model is wrong, post-layout simulation sends you to fix a problem that does not exist.

---

## Step 10: Post-Layout Simulation and Debugging

This is the step that **takes the most time and teaches the most** in the whole project.

![Gain before and after layout, with parasitics added group by group and fixed one by one (from the original project)](img/p_fig_lna_gain.png)

The first time the parasitics were added back, the gain from the pad to the mixer gate **dropped from 25.8 dB to 12.3 dB**, and the system conversion gain was only about 16 dB. The debugging process:

| Step | Method | Finding | Action | Gain |
|---|---|---|---|---|
| 0 | All parasitics | — | — | 12.3 dB |
| 1 | Add the parasitics back **group by group** | Adding only VDD18 drops it to 14.4 dB. The wires inside the LNA drop it by only 0.6 dB. lnaout drops it by 2.3 dB | Focus on the supply line | — |
| 2 | Check the supply model | Branch resistances were chained in series (Step 9) | Split by topology | Improved |
| 3 | Check the layout | The cascode gate reaches the decoupling capacitor through a 720 µm thin wire, so it is not an AC ground at GHz | Add a 7 pF C_DL nearby | 20.8 dB |
| 4 | Check the LNA locally | There is a 0.5 µm wide neck (5.6 Ω) from the M1 source to L_S, NF 2.27 → 3.11 dB | Route it in 8 µm wide Metal5 (0.53 Ω) | NF back to 2.57 dB |
| 5 | Look at the frequency response | The drain resonance is pulled to 3.28 GHz by the wire capacitance | Re-sweep C_D from 0.29 to 0.21 pF | 23.8 dB |
| 6 | Look at the LO frequency | The VCO frequency shifts down after layout | V_TUNE 0.68 → 0.72 V, to lock the IF back to 100 MHz | System 28.6 dB |

Verify the final state:

```bash
python3 system.py post vt=0.72
```

Original report: post-layout system conversion gain **28.6 dB**, LO 3.601 GHz. Our re-run: LO 3.602 GHz, 28.1 dB (0.5 dB off, see "Simulator version" below).

> **The simulator version is also a design condition**: we ran the same post-layout netlist with ngspice 45.2 in WSL and with ngspice-41 on Windows, and the **LO frequency differed by 40 MHz** (3.602 vs. 3.562 GHz). The original report used ngspice 47, whose LO (3.601 GHz) agrees with 45.2. We guess the remaining 0.5 dB gain difference comes from differences between 45 and 47 (we do not have 47 on hand and cannot confirm). A small-signal circuit like the LNA agrees almost exactly across the three versions, but **a large-signal oscillator is very sensitive to the numerical method of the simulator**. Every number in a report should state the simulator version.

**The methodology of this step**:

1. **Bisect to find the problem**: grouping the parasitics and adding one group at a time is much faster than adding everything and guessing the cause.
2. **Confirm the model before changing the circuit**: Step 2 found that half of the "problems" came from model errors.
3. **Adjust in pairs**: when the frequency shifts after layout, **lock the frequency first** (V_TUNE so that IF = 100 MHz), **then compare gain**. Otherwise you are comparing the gain at two different frequency points.
4. **Write down the remaining problems honestly**: lnaout is still 754 µm long and costs about 2 dB. Fixing it needs a re-placement (the VCO is in the way). The original project did not do it and listed it under "not finished".

---

## Step 11: System Metrics

### 11.1 P1dB and IIP3 (linearity)

```bash
python3 sys_meas.py           # P1dB
python3 sys_meas.py 4 iip3    # IIP3 (4 parallel processes)
```

- **P1dB = −25.7 dBm**: the input power at which the conversion gain drops 1 dB below its small-signal value.
- **IIP3 = −16.0 dBm**: two-tone test at 3.500 and 3.540 GHz, fitted from −40 to −35 dBm. It agrees with the rule of thumb P1dB + 9.6 dB.

> **A pitfall in reproduction: a constant in the script was not updated with the version.** `sys_meas.py` hard-codes `VT_POST = 0.705`, which is the V_TUNE that locks the **v1.0 layout** at 3.6 GHz. The current GDS is v1.1 (smaller die, fixed buffer routing), and the locking value became 0.72 V. The original report also states that P1dB, IIP3, and system NF "still use the long transients of v1.0". So when you re-run `sys_meas.py` directly, you get the result of the v1.1 layout with the wrong V_TUNE: LO 3.593 GHz, small-signal CG 27.94 dB, P1dB about −23.2 dBm, which does not match the report.
>
> **Lesson**: conditions that change with versions (V_TUNE, C_D, layout version) should not be hard-coded in individual scripts. Put them in a single source such as `design.py`, or at least state in the report which layout version and which conditions each number comes from.
>
> In this chapter we re-ran the v1.1 linearity with V_TUNE = 0.72 V (`run_all.sh` steps 17 and 18): LO 3.602 GHz, small-signal CG 28.12 dB, **P1dB −26.9 dBm**, and IIP3 (the report's method) **−15.9 dBm**.

> **Always check the slope of IM3.** The power of the third-order intermodulation product rises **3 dB for every 1 dB** of input power. If the slope is not 3, what you measured is not (or not only) IM3. A two-tone test makes two IM3 products: 2f1 − f2 = 3.46 GHz (IF ≈ 140 MHz after down-conversion) and 2f2 − f1 = 3.58 GHz (IF ≈ 20 MHz). In this chapter we checked the two separately (`tools/linearity.py`):
>
> | Data | Lower IM3 (IF ≈ 140 MHz) | Upper IM3 (IF ≈ 20 MHz) | Report's method (average of the two in dB) |
> |---|---|---|---|
> | Original report v1.0 | slope 1.71, IIP3 −15.2 dBm | slope 2.16, IIP3 −16.8 dBm | −16.0 dBm |
> | This chapter v1.1 (V_TUNE 0.72) | **slope 3.03, IIP3 −14.3 dBm** | slope 2.71, IIP3 −17.4 dBm | −15.9 dBm |
> | This chapter v1.1 (wrong V_TUNE 0.705) | slope 2.96, IIP3 −14.4 dBm | slope 1.56, IIP3 −19.3 dBm | −16.9 dBm |
>
> ![Two-tone test: fundamental and the two IM3 products vs. input power (left: original report data; right: this chapter's v1.1 re-run)](img/f2_iip3_slope.png)
>
> In the original report's data, the slopes of both products are not 3 (in the left plot, at low input power IM3 is stuck at the −70 to −80 dBm noise floor), so −16.0 dBm is not reliable. The report says the spectral leakage was fixed, but by this check the fix is not complete. The product at a very low IF (about 13–20 MHz) is the most easily contaminated by low-frequency components near DC and by window leakage. The lower product in this chapter's v1.1 has a slope of 3.03 and is the most credible, so **IIP3 is about −14.3 dBm**.
>
> ![Results using the report's method and checking the slopes one by one](img/t07_linearity.png)
>
> The same applies to lab measurement: when you measure IIP3 with a spectrum analyzer, measure at least three input powers, confirm that the IM3 slope is 3 and the fundamental slope is 1, and only then extrapolate in the linear region.

![Left: CG vs. input power; right: two-tone fundamental and IM3 (from the original project)](img/p_fig_sys_lin.png)

> **A pitfall in the measurement method**: the first two-tone test used 10 MHz spacing and a Hann window. IM3 fell within 2 frequency points of the main tones, so what was measured was actually **spectral leakage** (slope 1 instead of 3). It became correct with 40 MHz spacing and a Blackman–Harris window. **How to check: the slope of IM3 vs. input power must be 3.** This is the same as watching the RBW and confirming the slope when you measure IIP3 with a spectrum analyzer in the lab.

### 11.2 System noise figure

The `.noise` analysis of ngspice is a small-signal analysis and **cannot be computed together with a large-signal LO**. The mixer noise has to be computed with a transient. Place a TRNOISE noise current source at every noise source (channel, gate resistance, poly resistor, inductor loss, wires, the 50 Ω source), run a 1.2 µs transient, and compare the IF output noise density with "all noise sources on" and with "only the 50 Ω source":

```text
F = S_out,all / S_out,source
```

```bash
python3 nf_sys.py cal            # calibrate the TRNOISE density
python3 nf_sys.py lna            # compute the LNA with the same method, compare with .sp
python3 nf_sys.py sys 1.2e-6     # full system (about 10 minutes)
python3 nf_band.py               # average over 40–160 MHz
```

Original report: system SSB NF = **3.3 dB** (1σ about 0.6 dB), which is 0.7 dB higher than the 2.57 dB of the LNA stage alone. The difference is the mixer. Our re-run gave **3.66 dB** (115 frequency points), within one standard deviation. Transient noise uses random noise sources, so each run naturally differs. The narrow-window (80–120 MHz) value of the same run was 2.70 dB, which shows the pitfall below.

![LNA transient noise comparison (Av 5.58 dB vs. S21 5.59 dB), full-system transient noise, 40–160 MHz average](img/t08_noise.png)

> **A statistics pitfall**: `nf_sys.py sys` prints the value of the narrow 80–120 MHz window, and it jumps between 1 and 4 dB from run to run. There are too few frequency points, and the noise estimate itself is a random variable. **Report the 40–160 MHz average (about 115 frequency points).** When you measure a noise figure, also watch the number of averages and the bandwidth.

> **SSB and DSB**: this design has no image rejection, so noise in the image band also folds down to the IF. The system NF in the literature is often DSB (a nicer number, about 3 dB lower). State the definition when you compare.

### 11.3 VCO phase noise

ngspice **has no periodic steady-state (PSS) analysis**, so it cannot simulate oscillator phase noise directly. The original project used **Leeson's formula** instead. All coefficients come from the same post-layout netlist: amplitude, tank Q, the noise factor γ of the cross pair, and the flicker corner angular frequency.

```bash
python3 pn_vco.py
```

At 1 MHz offset: −122 dBc/Hz with thermal noise only, and −104 dBc/Hz with the device flicker corner added (−103.6 dBc/Hz in our re-run; cross-pair gm = 8.94 mS, γ = 0.63). **This is not a PSS result.** It is an informed estimate, and the report states the method, the assumptions, and the direction of the error (for example, differential symmetry usually lowers the 1/f³ corner, so −104 is on the conservative side).

![Leeson estimate of VCO phase noise (from the original project)](img/p_fig_vco_pn.png)

> **A principle of project writing**: for an analysis the tool cannot do, **you may use a reasonable substitute method, but state that it is a substitute and state the assumptions**. Do not report an estimate as a simulated value.

---

## Step 12: Process Corners, Power and Area, Report, and Handoff

### 12.1 Process corners

The LNA has been run at five corners and at 85 °C (Chapter 3, Section 10; post-layout NF 2.38–2.86 dB). The full system and the VCO have only typical, 27 °C. **This is a known gap of the original project.** A complete project should run at least: does the VCO tuning range still cover 3.6 GHz at ss/ff, and how does the system conversion gain change across corners.

### 12.2 Power and area

![Power and the area of each block (from the original project)](img/p_fig_power_area.png)

Total power is 33.0 mW, of which the VCO plus buffer take 16.6 mW (the 50 Ω termination of the buffer is the main cost). The chip is 2.79 mm², and the LNA block (three inductors) is the largest at 0.28 mm².

### 12.3 Comparison with the literature

At the end, the report should compare with the literature at the same process node, **and honestly write down where it is worse**. The conclusion of the original report:

- **Better**: conversion gain of 28.6 dB is higher than most front ends of the same class. LNA NF 2.57 dB. P1dB −25.7 dBm. Power 33 mW.
- **Worse**: IIP3 of −16 dBm clearly lags (the gain is too high). Power is higher than some of the literature (the LO buffer). Area is large. This work is post-layout simulation, while the others are mostly measured on chip.

### 12.4 The handoff document

`HANDOFF.md` is a very worthwhile part of this project to learn from. A good handoff document contains:

| Section | Content |
|---|---|
| Goal and status | How far it got, what is not done |
| How to reproduce | Tool paths, command order, expected numbers |
| Key design decisions | Why C_D is 0.21, why V_TUNE is 0.72 |
| **Pitfalls and "do not repeat"** | 5LM vs 6LM, supply parasitics in series, narrow neck, IIP3 leakage, NF narrow window… |
| Suggested next steps | In order of priority |

> The best time to write the handoff document is **the moment you hit a pitfall**, not at the end of the project.

---

## 13. Re-Run Results of This Chapter vs. the Original Report

The results of re-running the whole project in WSL (ngspice 45.2, KLayout 0.30.0). The run records are in `logs/` and the summary is in `logs/summary.txt` (run time of each step; after switching to single thread, everything takes about 25 minutes, of which the system noise transient takes about 10 minutes):

![Run summary of run_all.sh](img/t09_summary.png)

| Step | Item | This chapter's re-run | Original report | Verdict |
|---|---|---|---|---|
| 5.1 | LNA pre-layout: S11/NF (`.sp`) | −14.5 dB/2.27 dB | −14.5 dB/2.27 dB | ✅ Same |
| 5.1 | LNA post-layout: S11/NF | −14.1 dB/2.57 dB | −14.1 dB/2.57 dB | ✅ Same |
| 12.1 | LNA corner NF (tt/ff/ss/fs/sf/85 °C) | 2.57/2.38/2.86/2.43/2.75/2.79 dB | Same as left | ✅ Same |
| 5.2 | Mixer CG, current | 9.02 dB, 2.69 mA | 9.0 dB, 2.69 mA | ✅ Same |
| 5.2 | CG vs. LO amplitude/R_L | Saturates above 0.45 V (8.2–9.2 dB); R_L 1–1.3 kΩ highest | Same | ✅ Same |
| 5.3 | VCO frequency, LO output, HD2/HD3 | 3.5975 GHz, −18.4 dBm, −49.0/−66.5 dBc | Same | ✅ Same |
| 5.3 | VCO tuning range | 3.454–3.920 GHz | 3.454–3.927 GHz | ✅ Same |
| 5.4 | LO chain S21 @ f_LO/2f_LO | −5.4/−29.8 dB | −5.4/−29.7 dB | ✅ Same |
| 6 | System pre-layout CG (C_D 0.29 pF, V_TUNE 0.68 V) | 30.08 dB | 30.1 dB | ✅ Same |
| 6 | Same, but with the current C_D of `design.py` (0.21 pF) | 27.1 dB | — | ⚠️ Different conditions (see Step 6) |
| 8 | LVS-lite | 333 labels, 38 nets, no shorts/opens | Same | ✅ Same |
| 8 | Full-chip DRC (official PDK rule files) | MSLOT.1 × 4, density × 7 | 0 markers (gLayout rule file copy) | 🆕 New finding (see Step 8) |
| 10 | System post-layout CG (V_TUNE 0.72 V) | 28.1 dB, LO 3.602 GHz | 28.6 dB, LO 3.601 GHz | ≈ 0.5 dB off (simulator version, see Step 10) |
| 10 | Same netlist with ngspice-41 | LO 3.562 GHz | — | 🆕 Version difference of 40 MHz |
| 11.1 | P1dB | −26.9 dBm (v1.1, V_TUNE 0.72) | −25.7 dBm (v1.0) | ⚠️ Different layout version |
| 11.1 | IIP3 (report's method) | −15.9 dBm | −16.0 dBm | ✅ Same |
| 11.1 | IIP3 (only IM3 with slope ≈ 3) | −14.3 dBm (slope 3.03) | — | 🆕 See Step 11.1 |
| 11.2 | System SSB NF (40–160 MHz average) | 3.66 dB | 3.3 dB (1σ ≈ 0.6 dB) | ✅ Within one standard deviation |
| 11.2 | CG with ideal LO / image CG | 28.85/25.78 dB | 28.81/25.8 dB | ✅ Same |
| 11.3 | Phase noise @ 1 MHz (with flicker corner) | −103.6 dBc/Hz | −104 dBc/Hz | ✅ Same |

Summary: **all blocks and the pre-layout system were reproduced exactly.** Every difference has a findable cause: conditions that were not recorded (C_D, V_TUNE), the simulator version, and the statistical error of the noise transient. In addition, two items were not found by the original report: the metal slot and density violations from the official PDK rule files, and the IM3 slope problem in the IIP3 data.

> **Reproducing someone else's project** is an important engineering skill in itself. When things "do not match", do not rush to doubt yourself or the original author. Rule things out one by one: conditions (bias, tuning values, layout version) → tool version → statistical error → the method itself. Every row of this section was tracked down in that order.

---

## 14. What Is Not Finished: Project Topics for You

From the original project's "not finished" list and this chapter's analysis, ordered by difficulty:

1. **Full-system process corners**: VCO tuning range and system conversion gain at ss/ff/85 °C (simulation only).
2. **LNA bandwidth at the ff corner**: S11 < −10 dB starts only at 3.45 GHz at the ff corner and does not cover the lower edge of n78 (Chapter 3, exercise 1).
3. **Full LVS**: use the method of Chapter 2 to run a device-level LVS on every block.
4. **Shorten lnaout**: re-place the blocks so the mixer is close to the LNA, to recover about 2 dB of gain. Steps 7–12 must be re-run.
5. **ESD protection**: none of the pads has ESD yet. The ESD capacitance at the RF input must be put into the LNA matching design.
6. **Image rejection**: change to an I/Q quadrature mixer with a polyphase filter, to handle the 3.7 GHz image that falls inside the band. This is a complete new project.
7. **Improve linearity**: lower the LNA-to-mixer gain, or improve the mixer linearity, to push IIP3 above −10 dBm (go back to the budget table of Step 2 and re-allocate).

---

## Appendix A: Suggested Project Schedule (One Semester)

| Week | Step | Deliverable |
|---|---|---|
| 1–2 | 1–3 Specifications, budget, architecture | Specification table, budget table, block diagram |
| 3–6 | 4–5 Block design | `design.py`, testbench and results of every block |
| 7 | 6 System assembly | Pre-layout system simulation |
| 8–10 | 7–9 Layout, DRC, LVS, parasitics | GDS, 0 violations, connectivity correct |
| 11–13 | 10 Post-layout debugging | Fix log, post-layout results |
| 14–15 | 11–12 System metrics, corners, report | Report PDF, HANDOFF.md |
| 16 | Oral presentation | |

**Post-layout debugging (weeks 11–13) will always take longer than you think.** The gain collapse of the original project took several rounds.

## Appendix B: Tools of This Chapter

| File | Use |
|---|---|
| `tools/setup_workcopy.sh` | Create the WSL working copy (changes only one line of `sim.py`) |
| `tools/run_all.sh` | Re-run the whole project in the README order and log to `logs/` |
| `tools/budget.py` | System budget: Friis NF, cascaded IIP3, gain trade-off figure |
| `tools/chip_drc.sh` | Full-chip DRC with the official PDK rule files (main rules, density) |
| `tools/klayout_run.py` | Run the project's `lvs_lite.py` inside KLayout's built-in Python |
| `tools/roadmap.py` | Roadmap |
