# From Schematic to Tape-out GDS: GF180 Layout, DRC, and LVS Tutorial (WSL)

> English translation of the Chinese original (GUIDE_Layout_DRC_WSL.md), made with Claude. If anything differs, the Chinese version is authoritative.

The first two tutorials taught "how to simulate" and "how to choose devices and draw a schematic." This one goes to the last step of making a chip: **draw the circuit as a layout, pass all design rule checks, and output a GDS file that you can hand to the foundry**. The audience is the same: students who have taken "Introduction to Microwave Systems" and do not have much measurement experience yet. So it explains more "why we do it this way," and how these steps relate to probing the chip on a probe station later.

The chip we build is very small, but the flow is the same as a real tape-out:

```text
rfin ──||── vg ──[ M1 ]── vd ──||── rfout        M1: nfet_03v3, W = 10 µm (4 fingers), L = 0.28 µm
         C1     gate        drain  C2           C1, C2: 200 fF MIM capacitors (DC block)
                 source, body = gnd               vg, vd: DC bias (fed in from probes)
```

This is an LNA core without inductors: one common-source transistor, with a DC-blocking capacitor at the input and at the output. If we add two sets of GSG RF probe pads and two DC pads on the chip, we can put it on a probe station and measure S-parameters with a network analyzer.

When you finish, you should get the results in the table below:

| Check | Target | Expected result |
|---|---|---|
| DRC main rules (660 rules) | Circuit block `rf_cs_stage` | 0 violations |
| LVS (layout vs. Xschem schematic) | Circuit block `rf_cs_stage` | Match (Netlists match) |
| Density (before fill) | Whole chip | 6 violations (expected, used to learn fill) |
| DRC main rules | Whole chip (with pads, seal ring, fill) | 0 violations |
| Density (after fill) | Whole chip | 0 violations, 33 to 45 % on each metal layer |
| Antenna rule | Whole chip | 0 violations |
| File for the foundry | `layout/chip_top.gds` | 600 µm × 440 µm, about 6 MB |

---

## 1. From schematic to chip: the whole flow

| Step | What to do | Tool | File in this tutorial |
|---|---|---|---|
| 0 | Draw the schematic, simulate | Xschem, ngspice | `xschem/rf_cs_stage.sch` |
| 1 | Generate the transistor layout | gLayout (Python) | `tools/gen_fet.py` |
| 2 | Place capacitors, route, add pins | KLayout (Python script) | `tools/assemble.py` |
| 3 | **DRC**: check for violations of process rules | KLayout + PDK rule file | `tools/run_drc.sh` |
| 4 | **LVS**: check that the layout equals the schematic | KLayout + PDK rule file | `tools/run_lvs.sh` |
| 5 | Chip top level: probe pads, ground, bias lines | KLayout | `tools/chip_top.py` |
| 6 | Add seal ring | PDK generator | `tools/add_sealring.py` |
| 7 | Metal fill | PDK fill script | `fill_all.rb` |
| 8 | Final sign-off: DRC, density, antenna | KLayout + PDK rule file | `tools/run_drc.sh` |
| 9 | Hand over the GDS | — | `layout/chip_top.gds` |

The whole flow can run with one command (Section 12). But the first time, please go step by step and understand the output of each step.

> **What are DRC and LVS?**
> - **DRC** (Design Rule Check): the foundry process has limits. For example, a metal line cannot be thinner than 0.23 µm, and two metal lines cannot be closer than 0.28 µm. Otherwise the chip will have open or short circuits. DRC checks hundreds of such rules one by one. **The foundry will not accept a GDS that fails DRC.**
> - **LVS** (Layout Versus Schematic): it "works backward" from the layout to a circuit (which transistors and capacitors there are, and how they connect), then compares it with your schematic. DRC only cares whether it "can be made." LVS cares whether what is made "is the circuit you want."

---

## 2. Prepare the environment

### 2.1 Required software

| Software | Where | Purpose |
|---|---|---|
| ciel GF180MCU PDK | WSL: `/root/.ciel/gf180mcuD` | Layer definitions, DRC / LVS rules, fill script, seal ring |
| KLayout 0.30.0 | WSL: `klayout` | View layout, assemble, DRC, LVS |
| Xschem 3.4.4 | WSL: `xschem` | Reference schematic for LVS |
| gLayout 0.2.0 (with gdsfactory 7.7) | Windows: `D:\cursor\openPDK\tools\glayout-venv\` | Generate the transistor layout (the tool used in Chipathon 2025) |
| KLayout 0.30.13 | Windows: `D:\cursor\openPDK\tools\klayout\` | Used only to run the antenna rule (see Section 9.3) |

The files of this tutorial are in `docs/layout_drc_tutorial/`. Open a WSL Ubuntu terminal:

```bash
cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial
export PDK_ROOT=/root/.ciel PDK=gf180mcuD
```

> **Why are there two Windows programs?** WSL can run Windows `.exe` files directly (called WSL interop). So the flow is still typed in the WSL terminal, and only two steps borrow versions already installed on Windows. gLayout needs an older combination of Python packages, which is installed in a Windows conda environment. The Ubuntu package of KLayout 0.30.0 lacks a function that the antenna rule needs, but the Windows version 0.30.13 has it.

### 2.2 Process option: first decide "which kind of wafer to build on"

GF180MCU is not just one process. The foundry offers several **metal stack combinations**, which the PDK calls variants:

| variant | Metal layers | Top metal thickness | MIM capacitor position |
|---|---|---|---|
| A | 3 | 30 kÅ | Between Metal2 and Metal3 (option A) |
| B | 4 | 11 kÅ | Between the top two layers (option B) |
| C | 5 | 9 kÅ | option B |
| **D** | **5** | **11 kÅ** | **option B: between Metal4 and Metal5** |

The `gf180mcuD` installed by ciel on this machine is **variant D**, and this whole tutorial uses it. DRC and LVS must both specify `metal_level=5LM metal_top=11K mim_option=B`. **The variant must match your real order (or the shared MPW wafer)**, because different variants draw the MIM capacitor on different layers and have different rules.

> The netlist of the previous LNA tutorial used `cap_mim_2f0_m2m3_noshield` (option A, Metal2/Metal3). That is fine for simulation only. But for tape-out it must match the variant, so this tutorial uses `cap_mim_2f0_m4m5_noshield` instead.

---

## 3. Understand layout: GDS and layers

A chip is made layer by layer. The layout file (GDS) holds **the pattern of every mask layer**. Each shape belongs to a "layer / datatype" number. For example, Metal1 is 34/0. The layers used in this tutorial:

| Layer | GDS number | Meaning |
|---|---|---|
| COMP | 22/0 | Active area (diffusion). Transistors and diodes are made here |
| Nplus / Pplus | 32/0, 31/0 | N+ / P+ implant. Decides whether the diffusion is N type or P type |
| Poly2 | 30/0 | Polysilicon, the gate of the transistor |
| Contact | 33/0 | Contacts from diffusion and polysilicon up to Metal1 |
| Metal1 to Metal5 | 34, 36, 42, 46, 81 /0 | Five metal wiring layers. Metal5 is the 11 kÅ thick top metal |
| Via1 to Via4 | 35, 38, 40, 41 /0 | Vias between two metal layers |
| FuseTop | 75/0 | Top plate of the MIM capacitor |
| CAP_MK, MIM_L_MK | 117/5, 117/10 | MIM capacitor marker layers: tell DRC / LVS "this is a capacitor" |
| DIODE_MK, LVPWELL | 115/5, 204/0 | Diode marker and P-well |
| Pad | 37/0 | Passivation opening: the probe touches metal here |
| Text labels | 34/10, 36/10, 42/10, 81/10... | Pin / net names (datatype 10 is the text layer) |

Imagine cutting the chip from the side: silicon substrate → diffusion and gate → Contact → Metal1 → Via1 → Metal2 → ... → Metal5 → passivation (open only at Pad). The MIM capacitor is a thin dielectric layer between Metal4 and Metal5, and the top plate is FuseTop.

---

## 4. Step 1: Generate the transistor with gLayout

The transistor is the part of the layout with the most rules and the most chances for errors, so we let gLayout generate it. It draws the gate, diffusion, contacts, and metal according to the PDK rules, plus the substrate tie ring around it.

```bash
cd tools
PYTHONWARNINGS=ignore /mnt/d/cursor/openPDK/tools/glayout-venv/python.exe gen_fet.py 2>/dev/null
cd ..
```

![gLayout generates the transistor and lists the terminal positions](img/t01_gen_fet.png)

The output is `layout/m1_nfet.gds` (13.06 µm × 7.59 µm) and `layout/m1_ports.json`: the center coordinates of each terminal (gate, drain, source, substrate ring), which the routing in the next step needs.

![M1: nfet_03v3 with 4 fingers](img/l01_m1_nfet.png)

In the picture you can see:

- **The 4 vertical bars in the middle are the gates** (Poly2). Each is 2.5 µm wide, so the total width is W = 4 × 2.5 = 10 µm. When a transistor is cut into several fingers, both the gate resistance and the drain area become smaller. This helps RF gain and fT.
- **One dummy gate on each side**: it makes the surroundings of the real fingers the same on both sides, so etching and stress are more uniform and matching is better. Their gate, source, and drain are all tied to ground.
- **The ring around the outside is the substrate tie ring**: P+ diffusion tied to ground. It keeps the substrate potential stable and prevents latch-up.
- The metal bars on top are the drain bus and the source bus. The one at the bottom is the gate bus. All are in Metal2.

---

## 5. Step 2: Assemble the circuit block

`tools/assemble.py` puts the transistor, capacitors, routing, and pins together in KLayout to make `rf_cs_stage`:

```bash
klayout -b -r tools/assemble.py
```

`-b` is batch mode (no window) and `-r` runs a script. Open the script to see which layer each shape is drawn on and why. We suggest reading it together with the pictures below.

![rf_cs_stage: MIM capacitors on the left and right, M1 in the middle, antenna diode at the lower left](img/l02_rf_cs_stage.png)

### 5.1 MIM capacitor

![Layers of the MIM capacitor (only MIM-related layers shown)](img/l03_mim_layers.png)

Following the PDK reference layout, one option B MIM capacitor is:

- **FuseTop** (top plate) 10 µm × 10 µm, 2 fF/µm² × 100 µm² = **200 fF**;
- **Metal5** covers the top plate and is tied to it with a full **Via4** array. This is the top terminal of the capacitor (`rfin` or `rfout`);
- **Metal4** is the bottom plate. It is 0.6 µm larger than the top plate on each side, and it extends 3 µm on the side near the transistor. It connects to Metal3 with **Via3**, and then to the transistor;
- **CAP_MK** marks the capacitor area. **MIM_L_MK** is a thin 0.1 µm strip at the bottom edge of the top plate. It tells LVS which side is the "length."

> The impedance of 200 fF at 3.5 GHz is 1/(2π·3.5G·200f) ≈ 227 Ω. As a DC-blocking capacitor this is actually on the large side. A real design would choose it according to the matching network. The point here is the flow.

### 5.2 Routing: why does everything climb to Metal3 first?

The substrate tie ring around the transistor is made of Metal1 + Metal2. If the gate and drain wires were pulled outward on Metal2, they would hit the ground ring and **short**. So the script first places a Via2 on the gate and drain buses to climb to **Metal3**, and crosses over the ring from above. The source uses a Metal3 jumper (a Via2 at each end) to the ground ring, so the source and the substrate have the same potential.

### 5.3 Antenna protection diode

![Antenna diode on the gate net (N+ / P substrate)](img/l04_antenna_diode.png)

The small square at the lower left is a 1 µm × 2 µm `diode_nd2ps_03v3` (N+ diffusion on a P substrate), connected to the gate net vg. It is normally reverse biased and does not affect the circuit. Its purpose becomes clear only with the antenna rule in Section 9.3. For now, just know this: **every device in the layout must also be in the schematic**, so D1 is also drawn in the Xschem schematic.

### 5.4 Pins

Putting a text label (the datatype 10 text layer) on metal tells LVS "this piece of metal is called rfin." The five pins in this example are: `rfin`, `rfout` (Metal5, capacitor top plate), `vg`, `vd` (Metal3 routing), and `gnd` (Metal2 ground ring).

### 5.5 View the layout in KLayout

```bash
GDS=layout/rf_cs_stage.gds klayout -e -rm tools/gui_view.py
```

`gui_view.py` opens the file, loads the PDK layer colors (`gf180mcu.lyp`), and shows the whole layout. Using `klayout layout/rf_cs_stage.gds` directly also works, but the colors are the default ones. Later you can use **File → Load Layer Properties** to load `$PDK_ROOT/$PDK/libs.tech/klayout/tech/gf180mcu.lyp`.

![KLayout main window: cell hierarchy on the left, layer list on the right](img/g01_klayout_main.png)

Common operations: scroll wheel to zoom, hold the middle button and drag to pan, **F2** to show the whole layout. Right-click a layer in the Layers panel on the right to hide / show it. The **Ruler** in the toolbar measures distances.

---

## 6. Step 3: DRC

```bash
bash tools/run_drc.sh layout/rf_cs_stage.gds main
```

![DRC of the circuit block: 660 rules, 0 violations](img/t02_assemble_drc.png)

`run_drc.sh` calls the official PDK rule file `gf180mcu.drc` with variant D. The result is saved in `drc/rf_cs_stage_main.lyrdb`. At the end, `drc_summary.py` lists the number of violations of each rule.

### 6.1 Make a mistake on purpose: see how DRC catches errors

`tools/make_bad.py` copies the layout and adds two errors on purpose: a Metal1 line only 0.10 µm wide, and two Metal2 shapes only 0.15 µm apart:

```bash
klayout -b -r tools/make_bad.py -rd src=layout/rf_cs_stage.gds -rd dst=layout/rf_cs_stage_bad.gds
bash tools/run_drc.sh layout/rf_cs_stage_bad.gds main
```

![DRC catches two errors](img/t03_drc_bad.png)

How to read rule names: **M1.1** = Metal1 rule 1 (minimum line width 0.23 µm). **M2.2a** = Metal2 rule 2a (minimum spacing 0.28 µm). The full description of each rule is in the GF180MCU design rule manual. The description text in the rule file also states the values directly.

![Violation locations (yellow boxes)](img/l05_drc_markers.png)

Open the report in KLayout to jump to each violation one by one:

```bash
GDS=layout/rf_cs_stage_bad.gds RDB=drc/rf_cs_stage_bad_main.lyrdb klayout -e -rm tools/gui_view.py
```

![Marker Browser: expand By Category and click a violation, and the view jumps to that location](img/g02_marker_browser.png)

In the Marker Browser, expand **By Category** on the left and click a rule. The right side lists every violation of it. Click one, and the main window zooms to that location and marks it. When you draw a layout by hand, this is how you go around "run DRC → look at violations → fix → run again" several times until there are 0 violations.

> **A DRC reminder**: passing DRC only means "it can be made." It does not mean the circuit is right or that the performance is good. For example, if you draw the capacitor as 100 fF instead of 200 fF, DRC will not notice at all. That is the job of LVS and simulation.

---

## 7. Step 4: LVS

### 7.1 Reference schematic

LVS needs a "correct answer." It is the Xschem schematic `xschem/rf_cs_stage.sch`:

![Reference schematic for LVS](img/x01_rf_cs_stage_sch.png)

It differs from the simulation schematic in three ways:

1. **iopin** at the lower left marks the five pins of this block;
2. Everything that is in the layout must be drawn in: the **dummy transistors** (Mdum, two of them, all tied to ground) and the **antenna diode** (D1);
3. The MIM capacitor model must match the variant: `cap_mim_2f0_m4m5_noshield`.

### 7.2 Run LVS

```bash
bash tools/run_lvs.sh
```

![LVS: schematic netlist and layout-extracted netlist](img/t04_lvs.png)

`run_lvs.sh` does three things:

1. It uses the Xschem "LVS netlist mode" (the same as the menu Simulation → LVS netlist: Top level is a .subckt) to output the schematic netlist `lvs/rf_cs_stage.spice`. This mode uses the `lvs_format` of each device and outputs device lines such as `M1`, `C1`, `D1`, instead of the subcircuit calls used for simulation;
2. It renames the MIM parameter names `c_width` / `c_length` written by Xschem to `W` / `L`, which the LVS rules understand, and computes the diode area expression (`area='1u * 2u'`) into a number;
3. It runs the PDK LVS rule file: it extracts a circuit from the layout (`lvs/rf_cs_stage_extracted.cir`) and compares it with the schematic.

Look at the two netlists in the picture. The schematic says "M1: W = 10 µm, nf = 4." The layout extraction gives "one W = 10 µm device" (the 4 fingers in parallel are merged). The dummies are merged into W = 5 µm, the two capacitors are A = 100 µm², and the diode is A = 2 µm². Everything matches, so it is **LVS CLEAN**.

To see the comparison result for every device and every net:

```bash
klayout -b -r tools/lvs_report.py -rd db=lvs/rf_cs_stage.lvsdb
```

![Item-by-item comparison result](img/t05_lvs_report.png)

You can also look at it interactively in the KLayout **Netlist Browser** (click a net, and the whole net is highlighted in the layout):

```bash
GDS=layout/rf_cs_stage.gds LVSDB=lvs/rf_cs_stage.lvsdb klayout -e -rm tools/gui_view.py
```

![Netlist Browser: green means match](img/g03_netlist_browser.png)

### 7.3 LVS errors we actually ran into

When we made this tutorial, LVS did not pass the first time. The problems below really happened, and each one is a very typical error:

| LVS symptom | Cause | Fix |
|---|---|---|
| The extracted circuit has no capacitors, and `rfin` and `vg` merge into one net | The capacitor had no top plate layer (FuseTop). The via tied the two metal layers directly together, so the **capacitor was shorted** | Draw FuseTop, CAP_MK, and MIM_L_MK following the PDK reference layout |
| The source becomes a separate net called `$I5` | The routing from the source to the ground ring was not really connected | Use a Metal3 jumper with a Via2 at each end |
| The layout has two extra transistors, all tied to ground | Dummies that gLayout added automatically, not in the schematic | Add Mdum to the schematic |
| The schematic side has no devices at all | The netlist used subcircuit calls `XM1 ...`, which LVS cannot read | Use the Xschem LVS netlist mode |
| Capacitor "mismatch," area is 0 on the schematic side | The parameter names are `c_width` / `c_length`, but LVS reads `W` / `L` | Rename them in the netlist |
| The anode of the diode is a separate net `$3` | The P-well (LVPWELL) of the diode is not grounded | Use Metal1 to tie the P+ contact to the ground ring |

> The first error is especially worth remembering: **DRC did not catch it at all** (a shorted capacitor is legal metal and vias by the rules). Only LVS can catch it. If you send the chip to the foundry without running LVS, what you measure when the chip comes back will be a straight-through wire, not an amplifier.

---

## 8. Step 5: Chip top level: probe pads

The circuit block is only 49 µm × 11 µm, so a probe cannot even touch it. To measure it, you must add pads around it:

```bash
klayout -b -r tools/chip_top.py
```

![Chip top level: GSG RF pads on the left and right, DC pads on top and bottom, Metal5 ground ring around the outside](img/l06_chip_nofill.png)

`chip_top.py` puts the circuit block in the center of a 600 µm × 440 µm chip and adds:

| Item | Spec | What it connects to in measurement |
|---|---|---|
| Left GSG pad (G-S-G from top to bottom) | 60 µm × 60 µm, pitch 100 µm | GSG probe → network analyzer port 1 (`rfin`) |
| Right GSG pad | Same as above | GSG probe → port 2 (`rfout`) |
| `vg` pad (top) | 60 µm × 60 µm | DC probe, gives the gate bias through a bias tee or directly |
| `vd` pad (bottom) | 60 µm × 60 µm | DC probe, gives the drain bias |
| Ground ring | Metal5, 10 µm wide | Ties all G pads and the circuit ground together |
| RF line | Metal5, 10 µm wide | From the S pad to the capacitor top plate |
| DC bias line | Metal5, 3 µm wide; at the circuit end it uses a Via to stack down to Metal3 | — |

A pad is made of Metal5 plus the **Pad layer** (passivation opening, inset 4 µm on each side from the metal). Where there is no Pad layer, the chip surface is covered with an insulating passivation layer and the probe cannot touch the metal.

> **For students who will use a probe station:**
> - The **pitch** of the GSG pads must match the probes in your lab (commonly 100 µm or 150 µm). Confirm this before tape-out.
> - The 10 µm RF line here is not designed as a 50 Ω transmission line. It is just a short connection. A real design should run electromagnetic simulation on the pads and the connections together.
> - A pad has parasitic capacitance. In a real tape-out you usually put extra **open / short de-embedding structures** on the same chip (the same pads, only open or shorted in the middle). After measurement you subtract the effect of the pads, and only then can you see the S-parameters of the circuit itself.
> - In measurement, apply DC first: check that the current of vd matches the simulated operating point, then connect the network analyzer. Remember to set a current limit on the supply.

---

## 9. Steps 6 to 8: seal ring, fill, and final sign-off

### 9.1 Seal ring

```bash
klayout -b -r tools/add_sealring.py -rd input=layout/chip_top_nofill.gds \
        -rd output=layout/chip_top_seal.gds -rd w=600 -rd h=440
```

A **seal ring** is a "wall" along the chip edge, stacked from every metal layer and via. When the wafer is diced, it stops cracks and also keeps moisture from seeping in from the side. Every chip that is taped out needs one. This script calls the PDK's own seal ring generator (`libs.tech/klayout/tech/pymacros/sealring_cells`).

![Seal ring (lower left corner of the chip)](img/l07_sealring_corner.png)

### 9.2 Density and fill

First run the density rules on the chip without fill:

```bash
klayout -b -r tools/chip_top.py
klayout -b -r tools/add_sealring.py -rd input=layout/chip_top_nofill.gds -rd output=layout/chip_top_seal.gds -rd w=600 -rd h=440
bash tools/run_drc.sh layout/chip_top_seal.gds density
```

![Before fill: Metal1 to 4 are only about 12 %, 6 violations](img/t06_chip_density.png)

The foundry requires the **coverage** of each layer over the whole chip to be within a range (for example, metal must be above 30 %, and Poly2 above 14 %). Chemical mechanical polishing (CMP) flattens the wafer. If a region has too few shapes, it gets polished lower, which affects every layer above it. Most of our chip is empty, so naturally it fails.

The fix is **fill**: automatically place small squares that connect to no circuit (dummy fill) in the empty areas to bring the density up:

```bash
klayout -b -r $PDK_ROOT/$PDK/libs.tech/klayout/tech/drc/filler_generation/fill_all.rb \
        -rd input=layout/chip_top_seal.gds -rd output=layout/chip_top.gds
```

![Whole chip after fill](img/l08_chip_filled.png)

![Zoomed in: fill squares automatically avoid the circuit and the routing](img/l09_fill_zoom.png)

> **Be careful with fill in RF circuits**: when metal fill squares are too close to inductors, transmission lines, or MIM capacitors, they add parasitic capacitance and change the inductance and Q. A real RF design draws "fill block" areas over these devices and includes the fill in the electromagnetic simulation. The fill in this example is not treated specially. It is used only to show the flow.

### 9.3 Final sign-off: main rules, density, antenna

Before tape-out, run all the checks on **the GDS you will actually hand over**:

```bash
bash tools/run_drc.sh layout/chip_top.gds main
bash tools/run_drc.sh layout/chip_top.gds density
bash tools/run_drc.sh layout/chip_top.gds antenna
sha256sum layout/chip_top.gds
```

![Final sign-off: all three have 0 violations](img/t07_fill_signoff.png)

What is the **antenna rule**? When metal is etched during the process, plasma makes the metal wires collect charge. If a long metal line connects only to the gate of a transistor (the gate oxide is very thin, only 2.8 µm² here), the charge has nowhere to go and may break down the oxide. The chip is then damaged before it even leaves the factory. Rule ANT.16_i_ANT.7 requires:

> Metal5 side area ÷ (gate area + 2 × diode area) < 400

In this example, vg connects to a 60 µm pad and a Metal5 bias line about 200 µm long. The first time we ran the antenna rule, the ratio was **494, a violation**. The fix is the antenna diode in Section 5.3: it gives the charge a path to the substrate, and the ratio drops to about 1383 ÷ (2.8 + 2 × 2) ≈ **203**, which passes. The drain (vd) does not need one, because it is itself connected to a diffusion.

The final `sha256sum` is the "fingerprint" of this GDS. Provide it with your files at tape-out. The receiver can then confirm that the file they received is the one you checked. (Each time you write the GDS again, the timestamp in the file header is different, so the fingerprint changes too.)

---

## 10. Pre-tape-out checklist

When you really send a chip to the foundry (or to an MPW shared wafer), the organizer has its own specifications. **Always read their documents first.** They usually check these items:

| Item | Status in this tutorial |
|---|---|
| Format: GDSII, a single top cell, name meets the requirement | `chip_top.gds`, top cell `chip_top` |
| Process option (variant / metal layers / MIM option) matches the order | variant D (5LM, 11 kÅ, MIM B) |
| Chip size fits the assigned area | 600 µm × 440 µm |
| Seal ring (some shared services add it for you; check whether you must add it) | Added (PDK generator) |
| Fill (some services fill uniformly for you; check) | Filled (PDK fill script) |
| DRC: main rules, density, antenna all 0 violations | ✔ |
| LVS match | Circuit block ✔ (the top level only adds pads and connections) |
| Pad list and probe layout drawing | Table in Section 8 |
| File fingerprint (SHA-256) | `layout/chip_top.gds.sha256` |

---

## 11. Common errors

| Symptom | Cause and fix |
|---|---|
| Lots of DRC violations, all near the MIM | Wrong variant (for example, you drew option B but ran with `mim_option=A`). DRC, LVS, and the MIM model in the schematic must all match. |
| LVS cannot extract the capacitor | FuseTop, CAP_MK, or MIM_L_MK is missing, or the variant is wrong. |
| LVS cannot extract the diode | DIODE_MK or LVPWELL is missing (the LVS rules of this PDK version use LVPWELL as the anode of `diode_nd2ps`). |
| The schematic side of LVS has no devices | The netlist was not made in LVS mode (the device lines are `X...` instead of `M...` / `C...`). Use `tools/run_lvs.sh`. |
| The antenna rule gives `undefined method 'evaluate_nets'` | KLayout is too old (0.30.0). `run_drc.sh` automatically switches to the Windows 0.30.13. You can also upgrade the WSL KLayout to 0.30.1 or newer. |
| All density rules are violated | Fill has not been done yet, or you ran it on the wrong file (use `chip_top.gds`, not `chip_top_seal.gds`). |
| `gen_fet.py` fails with a module not found error | Use `tools/glayout-venv/python.exe` (the Windows conda environment), not the WSL `python3`. |
| Opening the PDK in Magic crashes (segmentation fault) | The Ubuntu package of Magic 8.3.105 is too old and is not compatible with the tech file of this PDK version. This tutorial uses the KLayout flow instead. To use Magic, install a newer version separately. |

---

## 12. Run the whole flow with one command

Once you are familiar with each step, you can use `tools/flow.sh` to run everything from start to end (about 1 minute):

```bash
cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial
bash tools/flow.sh
```

It runs all the steps of Sections 4 to 9 in order, and at the end prints the size and SHA-256 of `chip_top.gds`. Step 1 (gLayout) runs only if `layout/m1_nfet.gds` does not exist.

---

## 13. Exercises

1. **Change the capacitor size**: Change `SIDE = 10.0` in `assemble.py` to 7.0 (about 100 fF) and rerun `flow.sh`. Does DRC pass? What about LVS? What must you change in the schematic to make LVS pass?
2. **Leave the source unconnected on purpose**: Comment out the source jumper in part 3 of `assemble.py`, run LVS, and see how the report describes this error.
3. **Remove the antenna diode**: Comment out the diode section (and delete D1 in the schematic too), rerun the whole flow, and see what the ratio of ANT.16_i_ANT.7 becomes.
4. **Change the pad pitch**: If the probes in your lab are 150 µm pitch, which parameter in `chip_top.py` must you change? Is the chip height still enough?
5. **Think about it**: Why does the drain bias line also have a pad and a long metal line, but no antenna problem?

---

## Appendix A: Retake screenshots, rebuild the PDF and video

```bash
cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial
klayout -z -r tools/render.py                     # Layout pictures img/l*.png (PDK colors)
bash tools/shoot_layout.sh                         # Terminal, KLayout, and Xschem screens (Xvfb virtual screen)
python3 tools/md2pdf.py GUIDE_Layout_DRC_WSL.md    # → .html / .pdf
python3 tools/make_video.py                        # → video/ (Microsoft neural voice narration, needs internet)
```

## Appendix B: Files of this tutorial

| File | Purpose |
|---|---|
| `tools/gen_fet.py` | Step 1: gLayout generates M1 |
| `tools/assemble.py` | Step 2: MIM, routing, antenna diode, pins |
| `tools/run_drc.sh`, `tools/drc_summary.py` | DRC (main / density / antenna) and summary |
| `tools/make_bad.py` | Makes a layout with deliberate violations (DRC exercise) |
| `tools/run_lvs.sh`, `tools/lvs_netlist.tcl`, `tools/eval_params.py`, `tools/lvs_report.py` | LVS and comparison report |
| `tools/chip_top.py` | Chip top level: pads, ground ring, routing |
| `tools/add_sealring.py` | Add the seal ring |
| `tools/flow.sh` | Run the whole flow with one command |
| `tools/gui_view.py` | Open a file in KLayout and apply the PDK colors and DRC / LVS results |
| `xschem/rf_cs_stage.sch` | LVS reference schematic |
| `layout/chip_top.gds` | Final file for the foundry |
