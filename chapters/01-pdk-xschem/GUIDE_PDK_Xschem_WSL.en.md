# GF180 PDK Device Tour and Xschem Drawing Tutorial (WSL / Linux)

> English translation of the Chinese original (GUIDE_PDK_Xschem_WSL.md), made with Claude. If anything differs, the Chinese version is authoritative.

This tutorial is for students who **have taken "Introduction to Microwave Systems" but do not have much experience with measurement or chip design yet**. In Windows WSL Ubuntu, you will use a full set of open-source tools (ciel PDK, Xschem, ngspice, Python) to do four things:

1. Learn which ready-made devices are in the GF180MCU PDK, and how to read device names.
2. Use one command to **quickly find** the device you want in the device list.
3. Without drawing a schematic, use one command to **quickly look up the small-signal parameters of a transistor** (gm, gds, Cgs, fT, ...).
4. Use Xschem to draw a transistor test circuit from a blank page, generate the netlist, run ngspice, and view the waveforms.

When you finish, you should get the numbers in the table below. If your numbers match, your environment and your steps are correct.

| Item (nfet_03v3, W=10 µm, L=0.28 µm, VGS=0.9 V, VDS=1.65 V) | Expected value |
|---|---|
| Total PDK devices (Xschem symbols) | 60 |
| Drain current Id | 233.4 µA |
| Threshold voltage Vth | 0.623 V |
| Transconductance gm | 1.232 mS |
| Output conductance gds | 43.97 µS |
| fT (AC simulation, frequency where the current gain h21 falls to 1) | 16.9 GHz |

> The previous tutorial, "ngspice Tutorial: Simulating the RX-5G LNA with the GF180 PDK" (`docs/ngspice_tutorial/`), teaches "how to simulate once you have a netlist." This tutorial goes one step earlier: **where the devices in the netlist come from, how to choose them, and how to draw them**. You can read the two tutorials separately.

---

## 1. Prepare the environment

### 1.1 Required software

All of it is inside WSL Ubuntu (already installed on this machine):

| Software | Purpose | Version on this machine |
|---|---|---|
| ciel + GF180MCU PDK | Process data: device symbols, SPICE models, layout rules | `gf180mcuD` (`PDK_ROOT=/root/.ciel`) |
| Xschem | Draw schematics and generate netlists | 3.4.4 |
| ngspice | Circuit simulation | 45.2 |
| Python 3 | The two small tools in this tutorial | 3.x (numpy and matplotlib also needed) |

The files for this tutorial are all in `docs/xschem_pdk_tutorial/`:

| File | Content |
|---|---|
| `tools/pdk_catalog.py` | PDK device catalog and search tool (Section 3) |
| `tools/mos_quick.py` | Quick transistor parameter lookup tool (Section 4) |
| `xschem/xschemrc` | Xschem settings file: loads the PDK symbol library and model paths |
| `xschem/tb_nfet_char.sch` | The test circuit drawn in Section 5 (you can open it directly to compare) |
| `pdk_catalog.csv`, `pdk_catalog.md` | Output of the device catalog (Excel can open the CSV directly) |

### 1.2 Open a WSL terminal

In the Windows Start menu, type "Ubuntu", or type `wsl -d Ubuntu` in PowerShell. You get a Linux terminal. The Windows D drive is called `/mnt/d` in WSL, so the project path is:

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
```

Next, set the PDK location. These two environment variables tell all tools "where the PDK is installed and which version to use":

```bash
export PDK_ROOT=/root/.ciel
export PDK=gf180mcuD
```

> You must set them again in every new terminal. To avoid typing them each time, add these two lines to the end of `~/.bashrc`. (This machine already has `/root/.bashrc.openpdk`. You can load it in one step with `source /root/.bashrc.openpdk`.)

Check that all tools can be found:

```bash
echo $PDK_ROOT $PDK
which xschem ngspice klayout magic
ngspice -v | grep ngspice-
xschem --version | head -1
```

![Check the environment](img/t01_env_check.png)

If you see the paths of the four programs, ngspice-45.2, and XSCHEM V3.4.4, you can continue.

> **How do WSL windows appear?** Windows 11 has WSLg built in. Linux graphical programs (Xschem, the ngspice plot window) pop up as normal Windows windows. You do not need to install a separate X server. If typing `xschem` gives `cannot open display`, see Section 9.

---

## 2. What is in the PDK

### 2.1 What is a PDK?

A PDK (Process Design Kit) is the "manual plus parts library" that the foundry gives to designers. For us, three things matter most:

| Content | Where | Purpose |
|---|---|---|
| **Symbols** | `libs.tech/xschem/symbols/*.sym` | The icons you place when you draw a schematic in Xschem |
| **SPICE models** | `libs.tech/ngspice/sm141064.ngspice` and others | Tell ngspice the electrical behavior of each device |
| Layout rules and layers | `libs.tech/klayout`, `magic`, and others | Used when you draw the layout and run DRC / LVS |

You can look at them directly with `ls`:

```bash
ls $PDK_ROOT/$PDK/libs.tech
ls $PDK_ROOT/$PDK/libs.tech/xschem/symbols | column -c 150
ls $PDK_ROOT/$PDK/libs.tech/ngspice
```

![PDK folders and symbol list](img/t02_pdk_tree.png)

The passive devices you learned about in the microwave course (resistors, capacitors, transmission lines) and the active devices (transistors, diodes) all have to be built on a chip with devices from the PDK.

### 2.2 How to read device names

PDK device names look like random characters, but they follow rules. Take `nfet_03v3` as an example: `n` = N type, `fet` = field-effect transistor, `03v3` = rated 3.3 V.

| Name part | Meaning | Example |
|---|---|---|
| `nfet_` / `pfet_` | NMOS / PMOS transistor | `nfet_03v3`, `pfet_06v0` |
| `03v3`, `05v0`, `06v0`, `10v0` | Rated voltage 3.3 / 5 / 6 / 10 V (`v` is the decimal point) | `nfet_05v0` = 5 V NMOS |
| `_dss` | Salicide block on drain / source. More robust against ESD, used for I/O | `nfet_03v3_dss` |
| `_nvt` | Native transistor, threshold voltage close to 0 V | `nfet_06v0_nvt` |
| `cap_mim_1f5fF` | MIM capacitor, 1.5 fF per square micrometer (`f` is the decimal point) | `cap_mim_2f0fF` = 2.0 fF/µm² |
| `cap_nmos_`, `cap_pmos_` | MOS capacitor (gate capacitor). Can be used as a variable capacitor (varactor) | `cap_nmos_03v3` |
| `ppolyf_u_1k` | P+ polysilicon resistor, no salicide (`_u`), about 1 kΩ/□ | `ppolyf_u_3k` = about 3 kΩ/□ |
| `_s` / `_u` | With / without salicide. `_s` has very low resistance. `_u` has higher resistance and is more accurate | `npolyf_s`, `npolyf_u` |
| `diode_nd2ps` | Diode: N+ diffusion to P substrate (nd2ps = n-diffusion to p-substrate) | `diode_pd2nw_03v3` = P+ to N-well |
| `npn_00p54x02p00` | Parasitic NPN, emitter 0.54 µm × 2.00 µm (`p` is the decimal point) | `pnp_10p00x10p00` |
| `rm1`, `rm2`, `rm3` | Line resistance of metal layers 1 / 2 / 3 | |

> **Choose the voltage class first.** The gate oxide of `nfet_03v3` can take only about 3.3 V. Above that, it can break down permanently. The simulator does **not** report an error if you apply 5 V. It calculates a number anyway, but a real chip would be damaged. This is like setting the current limit (compliance) on the power supply before a measurement: it is the first step in protecting the device.

### 2.3 All 60 devices in five groups

Using the tool in Section 3, we sorted the GF180 PDK Xschem symbol library. It has 60 devices:

| Group | Count | Typical devices | Common use in RF circuits |
|---|---|---|---|
| MOSFET | 13 | `nfet_03v3`, `pfet_03v3`, `nfet_06v0` | Active devices in LNAs, mixers, and VCOs; switches |
| Capacitor | 13 | `cap_mim_2f0fF`, `cap_nmos_03v3` | MIM: DC block, matching networks, bypass. MOS capacitor: varactor in a VCO |
| Resistor | 15 | `ppolyf_u_1k`, `ppolyf_u_3k`, `nplus_u` | Bias resistors (high-resistance poly, blocks RF from leaking into the bias), feedback resistors |
| Diode | 9 | `diode_nd2ps_03v3`, `diode_pd2nw_03v3` | ESD protection, junction capacitance |
| BJT | 10 | `npn_00p54x02p00`, `pnp_10p00x10p00` | Bandgap reference, temperature sensing (not high-frequency HBTs) |

> **There are no inductors in the PDK!** The spiral inductors and transmission lines that microwave circuits often use are not ready-made devices in this PDK. You draw them yourself with metal layers, then extract an equivalent circuit with electromagnetic (EM) simulation. The `ind_lg`, `ind_ls`, and `ind_ld` subcircuits in the LNA netlist of the previous tutorial were made this way (series L and R, plus C and R to the substrate).

The full list of 60 devices, with L / W ranges and descriptions, is in `pdk_catalog.md`. Open `pdk_catalog.csv` in Excel to sort and filter.

---

## 3. Quickly find the device you want

There are 60 devices. Opening them one by one is too slow. Here are three ways to find them:

| Method | When to use it |
|---|---|
| 3.1 `pdk_catalog.py` keyword search | You roughly know what you want (for example "3.3 V NMOS" or "poly resistor") and want the name and parameter range right away |
| 3.2 The PDK's built-in test circuit index | You want to "look at" each device and see how it is connected |
| 3.3 The Xschem insert-symbol dialog | You are already drawing and just want to pick one |

### 3.1 Search with `pdk_catalog.py`

`pdk_catalog.py` reads the symbol files and SPICE model files of the local PDK directly and puts them in one table. The first time you run it, give no arguments. It lists all devices and writes `pdk_catalog.csv` and `pdk_catalog.md`:

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
python3 tools/pdk_catalog.py | tail -3
```

![Generate the device catalog](img/t03_catalog_summary.png)

Next, use `find` with keywords. The keywords can be in English or Chinese. A device is listed only if it matches **all** of them. Case does not matter:

```bash
python3 tools/pdk_catalog.py find nmos 3.3v
python3 tools/pdk_catalog.py find 電阻 poly
```

![Keyword search](img/t04_catalog_find.png)

What each column means:

| Column | Meaning |
|---|---|
| Device | The name. The Xschem insert dialog and the `X...` line in the netlist both use this name |
| Voltage | Rated voltage, taken from the name |
| Lmin, Wmin | The minimum gate length and width (µm) written in the model file, read from the bin ranges of the BSIM4 model |
| .lib section | Which section of the model file to load for simulation. Transistors use `typical`, resistors use `res_typical`, MIM uses `mimcap_typical`, ... |
| Description | A short note on the use, in Chinese |

> **Model range ≠ design rule.** Lmin in the table means "the model is calibrated in this range." It does not mean the foundry lets you draw this small. For example, `nfet_05v0` and `nfet_06v0` share one set of models, so both start from 0.6 µm in the table. But the minimum length in the design rules of the 6 V NMOS is larger than that of the 5 V one (about 0.7 µm). Whether you can really build it is decided by the DRC (design rule check) in the PDK documents.

To see the full data of one device (pin order, default parameters of the Xschem symbol), use `show`:

```bash
python3 tools/pdk_catalog.py show nfet_03v3
```

![Details of one device](img/t05_catalog_show.png)

Look at two things:

- `pins D G S B`: the pin order is **drain, gate, source, body**. The four nodes in the netlist line `XM1 d g GND GND nfet_03v3 ...` follow this order.
- `model=nfet_03v3`, `spiceprefix=X`: PDK transistors are **subcircuits** in ngspice, so the netlist line starts with `X`, not `M`.

> The tool also finds devices that "have a symbol but are not in the ngspice model file." In the PDK version on this machine, `nfet_10v0_asym`, `pfet_10v0_asym` (10 V LDMOS), and `cap_mim_analog` are like this. Simulating them in ngspice gives `unknown subckt`. Avoid them when you choose devices.

### 3.2 The PDK's built-in test circuit index

The PDK authors drew a test circuit for every device. They are in `libs.tech/xschem/tests/`, and the index is `0_top.sch`. In Xschem, open it with **File → Open** (or type the line below in the terminal):

```bash
xschem $PDK_ROOT/$PDK/libs.tech/xschem/tests/0_top.sch &
```

![PDK test circuit index: all five device groups at a glance](img/x01_pdk_tests_index.png)

The screen is split into five columns: MOSFETS, CAPACITORS, BJTs, DIODES, and RESISTORS. Each green box is the test circuit of one device. Click a green box to select it, then press **e** (descend, go into the next level) to see inside. Press **Ctrl+e** to go back up. For example, go into `test_nfet_03v3`:

![Test circuit of nfet_03v3](img/x02_pdk_test_nfet.png)

This picture shows you three things: how the symbol is connected (the four pins D, G, S, B), which models to load (the MODELS box at the lower left), and which analysis to use (the `dc` sweep in the NGSPICE box). When you draw a new circuit yourself, copying these two boxes is the safest way.

> The graph at the upper right shows that i(vd) is negative. SPICE defines current as positive when it "flows into the + terminal of the voltage source." The drain current flows out of the voltage source and into the transistor, so it has a minus sign. This is the same issue as paying attention to the current direction when you measure with a source-measure unit (SMU). The circuit in Section 5 turns it into a positive value.

### 3.3 The Xschem insert-symbol dialog

When you draw, press the **Insert** key. The "Choose symbol" dialog appears. The left side shows the symbol library folders. Click `.../libs.tech/xschem/symbols` to get the PDK devices. The right side is the file list. The **File/Search** field below lets you filter by keyword, for example `nfet`.

![Press Insert to insert a device](img/x04_insert_symbol.png)

The red `devices` on the left holds the generic devices built into Xschem (voltage source, ground, label, ...). You will use them often too.

---

## 4. Quickly look up transistor parameters

Before you design an LNA, what you most want to know is: "At this bias, how big is gm for this transistor? How big is Cgs? Up to how many GHz can it amplify?" The traditional way is to draw a test circuit, run a simulation, and print the parameters one by one. `mos_quick.py` wraps these steps into one command.

### 4.1 A single operating point

```bash
python3 tools/mos_quick.py nfet_03v3 --w 10u --l 0.28u --vgs 0.9 --vds 1.65
```

Arguments:

| Argument | Meaning | Default |
|---|---|---|
| First argument | Device name (the name you found in Section 3) | — |
| `--w`, `--l` | Gate width and length. You can write `10u` (micrometers) or `280n` (nanometers) | 10u, 0.28u |
| `--nf` | Number of fingers (how many parallel gates the width is cut into) | 1 |
| `--m` | Number of devices in parallel | 1 |
| `--vgs`, `--vds` | Gate-source and drain-source voltage (V). For PMOS, also enter positive numbers. The program reverses the sign automatically | 0.9, 1.65 |
| `--corner` | Process corner: `typical`, `ff`, `ss`, `fs`, `sf` | typical |

![Operating point parameters](img/t06_mos_quick_op.png)

How each parameter relates to what you have learned:

| Parameter | This example | Meaning in RF design |
|---|---|---|
| Id | 233.4 µA | DC bias current. Sets the power (P = VDD × Id) |
| Vth | 0.623 V | Gate voltage at which the device starts to conduct |
| VGS − Vth | 0.277 V | Overdrive voltage. Too small and the device goes into weak inversion and gets slow. Too large and it wastes current |
| Vdsat | 0.254 V | VDS must be larger than this for the device to be in saturation, so it "acts like a current source" and can amplify |
| gm | 1.232 mS | Transconductance: the ability to turn an input voltage change into an output current. Gain of a common-source amplifier ≈ gm × load impedance |
| gds (ro = 1/gds) | 43.97 µS (22.7 kΩ) | Output resistance. The larger it is, the closer the device is to an ideal current source |
| gm/Id | 5.28 V⁻¹ | "How much gm you get per 1 mA of current." Measures power efficiency |
| gm/gds | 28 (28.9 dB) | Intrinsic gain: the most a single transistor can amplify |
| Cgs, Cgd | 8.73 fF, 2.82 fF | Input capacitance and Miller capacitance. The input match of an LNA mainly deals with Cgs |
| fT | 16.9 GHz | Frequency at which the current gain falls to 1. Roughly shows "how high in frequency this transistor can be used" |

> **How to read fT?** A rule of thumb is that the operating frequency should be below 1/5 to 1/10 of fT for enough gain. Here fT ≈ 17 GHz, which is just in a usable range for a 3.5 GHz LNA. For higher frequency, raise VGS (more current) or shorten L.

> **Why are the two fT values different?** "Estimated gm/2πCgg" is the textbook formula. "AC simulation |h21| = 1" actually shorts the drain of the transistor in AC, then sweeps the frequency to find where the current gain h21 = id/ig falls to 1. This is the same definition as measuring fT with a vector network analyzer (VNA). A difference of about 10 % between them is normal. **The fT you measure on a real chip will be lower**, because the simulation does not include layout parasitics (metal wire capacitance, gate resistance) or the measurement pads. In a measurement you also need de-embedding to remove the effect of the pads.

### 4.2 Sweep the bias: see Id, gm/Id, and fT at once

Add `--sweep`. The program sweeps VGS from 0 to the rated voltage and draws three plots:

```bash
python3 tools/mos_quick.py nfet_03v3 --w 10u --l 0.28u --vds 1.65 --sweep --png img/mos_sweep_nfet_03v3.png
```

![Sweep command](img/t07_mos_quick_sweep.png)

![Id–VGS, gm/Id, and fT curves](img/mos_sweep_nfet_03v3.png)

How to read them:

- **Left plot, Id–VGS (log scale)**: below about 0.5 V of VGS it is a straight line (weak inversion, the current grows exponentially with VGS). After that it bends down into strong inversion.
- **Middle plot, gm/Id**: highest in weak inversion (about 28 V⁻¹, lowest power but slowest). It gets lower as VGS grows. Analog circuits often pick a value between 8 and 15 V⁻¹.
- **Right plot, fT versus Id**: the more current, the higher the fT. It peaks at about 23.6 GHz near 2.6 mA, then falls (velocity saturation). **Choosing the bias point of an LNA means trading "current (power)" for "speed (gain)" on this plot.**

### 4.3 Try it

With this tool you can answer the questions below quickly. Each one needs you to change only one parameter:

1. Change `--l` from 0.28u to 0.5u. How do gm, Cgs, and fT change? Why do RF circuits almost always use the shortest L?
2. Double `--w` to 20u. Do Id, gm, and Cgs all exactly double? What about gm/Id and fT?
3. Switch to `pfet_03v3` (`--vgs 0.9`). Compared with NMOS at the same size, how different are gm and fT? This is why LNAs mostly use NMOS.
4. Add `--corner ss` and see how much Id drops in the slowest process corner. A design must work at all corners.

---

## 5. Draw a schematic with Xschem

This section starts from a blank page and draws an I–V characteristic test circuit for `nfet_03v3`: the gate is connected to VG and the drain to VD. You sweep VD and VG and plot the Id–VDS curve family. This is the "simulation version" of measuring transistor characteristic curves with a semiconductor parameter analyzer.

### 5.1 Start Xschem

When Xschem starts, it reads the `xschemrc` in the **current folder**. So you must `cd` to the `xschem/` folder before you start it:

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial/xschem
xschem &
```

![Contents of xschemrc](img/t08_xschem_launch.png)

`xschemrc` does three things: it loads the PDK's own settings (symbol library path, model folder `$180MCU_MODELS`), adds this folder to the symbol search path, and puts the netlists and simulation results in the `simulations/` subfolder. The `&` at the end runs Xschem in the background, so you can keep typing commands in the terminal.

### 5.2 Common keyboard shortcuts

Almost every Xschem operation has a shortcut. **The mouse cursor must be on the Xschem canvas when you press a key**, or the key is not sent to Xschem.

| Key | Action |
|---|---|
| **Insert** | Insert a device (opens the Choose symbol dialog) |
| **w** | Draw a wire: press w, move the mouse, and click the left button at the end point |
| **q** | Edit the properties of the selected device (you can also double-click the device) |
| **m** / **c** | Move / copy the selected objects |
| **Shift+R** / **Shift+F** | Rotate / flip left-right (also works while you place a device) |
| **Delete** | Delete the selected objects |
| **u** / **Shift+U** | Undo / redo |
| **f** | Zoom to fit the whole drawing (press it when you cannot find things on screen) |
| **Esc** | Cancel the current action |
| **Ctrl+S** | Save |
| **e** / **Ctrl+e** | Go into / out of the next level of the circuit |

The full list is in the menu **Help → Keys**.

### 5.3 Draw step by step

**Step 1: Open a new drawing.** Choose **File → New Schematic**. The screen is a blank black canvas. The menu and toolbar are at the top. At the upper right there are three buttons: **Netlist**, **Simulate**, and **Waves**.

![Blank new schematic](img/x03_new_empty.png)

**Step 2: Place the transistor.** Press **Insert**. On the left, click the PDK `symbols` folder. On the right, choose `nfet_03v3.sym` and press **OK**. Then click the left button on the canvas to place it.

![nfet_03v3 placed](img/x05_place_nfet.png)

The small red squares on the symbol are the pins: D (drain, top), G (gate, left), S (source, bottom), B (body, right). The yellow text next to it, `nf=1` and `1 x 10u / 0.28u`, shows the current parameters.

**Step 3: Set the size.** Double-click the transistor (or select it and press **q**). The Edit Properties dialog opens:

![Edit transistor properties](img/x06_edit_props.png)

Change `W=0.22u` to `W=10u`. Keep `L` at `0.28u`. Press **OK**. What the other properties mean:

| Property | Meaning |
|---|---|
| `name=M1` | Device name. In the netlist it becomes `XM1` (the spiceprefix X is added in front) |
| `W`, `L` | Total width and length. **Always write the unit**: `10u` is 10 µm. Writing only `10` makes it 10 meters |
| `nf` | Number of fingers. W is split equally among the fingers. RF circuits often use many fingers to lower the gate resistance |
| `m` | Number of devices in parallel |
| `ad`, `as`, `pd`, `ps` | Area and perimeter of the drain / source, used to compute junction capacitance. They are already computed by formula. Do not change them |
| `model=nfet_03v3` | Which device in the model file this maps to |

> **Be careful with SPICE unit suffixes:** `f`=10⁻¹⁵, `p`=10⁻¹², `n`=10⁻⁹, `u`=10⁻⁶, `m`=10⁻³, `k`=10³, `meg`=10⁶, `g`=10⁹. **`M` is the same as `m`, both mean "milli"** (SPICE is not case-sensitive). To write mega, you must use `meg`. If you write 1 MΩ as `1M`, the simulation sees 1 mΩ. This is the most common beginner mistake.

**Step 4: Place voltage sources and ground.** Press **Insert**. This time click the red `devices` folder on the left, choose `vsource.sym` and place two (VG and VD), then choose `gnd.sym` and place four grounds. Double-click a voltage source and change `name` to VG and `value=0.9`. Change the other one to VD and `value=1.65`.

![Voltage sources and ground placed](img/x07_sources_gnd.png)

**Step 5: Wires and labels.** Press **w** and drag from the red square of one pin to another pin. Click the left button to finish. Connect them as in the table below:

| From | To |
|---|---|
| + terminal of VG | G of M1 |
| + terminal of VD | D of M1 |
| S and B of M1 | Ground |
| − terminals of VG and VD | Ground |

Then use Insert to place two `devices/lab_pin.sym` (net labels). Set the property `lab` to `g` and `d`, and put them on the gate wire and the drain wire. The label names become the node names in the netlist. They are much easier to recognize than `net1` and `net2` when you look at waveforms or debug.

![Wires connected and labels added](img/x08_wires_labels.png)

> **A wire must end exactly on a pin end point.** Two wires that only "cross" are not connected. Where they are connected, a blue dot appears. If you are not sure whether a wire is connected, select it and press **k**. The whole connected net is highlighted.

**Step 6: Add the models and analysis commands.** Use Insert to place two `devices/code_shown.sym` (text boxes that are shown on the drawing):

- `MODELS`: loads the PDK models (copy the content of the PDK test circuit in Section 3.2)

  ```text
  .include $::180MCU_MODELS/design.ngspice
  .lib $::180MCU_MODELS/sm141064.ngspice typical
  ```

  Also add a property line `format="tcleval( @value )"`. Only then does Xschem replace `$::180MCU_MODELS` with the real model path.

- `NGSPICE`: the analysis commands

  ```text
  .control
  save all
  op
  print @m.xm1.m0[id] @m.xm1.m0[vth] @m.xm1.m0[gm] @m.xm1.m0[gds]
  dc VD 0 3.3 0.02 VG 0.6 1.8 0.3
  let id = -i(VD)
  write tb_nfet_char.raw id
  .endc
  ```

  - `op`: first compute one operating point and print Id, Vth, gm, and gds of M1. The PDK `nfet_03v3` is a subcircuit. The real transistor inside is called `m0`, so the full name is `m.xm1.m0`.
  - `dc VD 0 3.3 0.02 VG 0.6 1.8 0.3`: a **nested sweep**. The outer loop sweeps VG from 0.6 V to 1.8 V, one curve every 0.3 V. The inner loop sweeps VD from 0 to 3.3 V, one point every 0.02 V.
  - `let id = -i(VD)`: adds a minus sign to the voltage source current, so it becomes a positive current "flowing into the drain" (the sign issue from Section 3.2).
  - `write`: saves the result as a raw file for Xschem to plot.

Finally, place a waveform graph (**Simulation → Add waveform graph**) and an arrow that loads waveforms (`devices/launcher.sym`). These two settings are more tedious. You can open the finished `tb_nfet_char.sch` to compare, or copy (**c**) its graph frame into your own drawing.

![Finished test circuit](img/x09_tb_complete.png)

Press **Ctrl+S** to save. Use an English file name with no spaces, for example `my_nfet.sch`.

### 5.4 Generate the netlist

Click **Netlist** at the upper right. Xschem turns the schematic into a text netlist that ngspice can read, saved as `simulations/tb_nfet_char.spice`:

```bash
cat simulations/tb_nfet_char.spice
```

![Netlist generated by Xschem](img/t09_netlist.png)

Read it once against the schematic:

- `XM1 d g GND GND nfet_03v3 L=0.28u W=10u nf=1 ...`: pin order D, G, S, B, connected to `d`, `g`, `GND`, `GND`.
- `VG g GND 0.9`, `VD d GND 1.65`: the two voltage sources. The node names are the labels you placed.
- `$::180MCU_MODELS` has been replaced by `/root/.ciel/gf180mcuD/libs.tech/ngspice`.

> If `net1` or `net2` appears in the netlist, that wire has no label. If `?` appears or a device is missing, a pin is not connected properly. Fix the netlist first, then simulate.

### 5.5 Simulate

Click **Simulate** at the upper right. Xschem opens a terminal window and runs ngspice:

![Click Simulate: ngspice runs in a terminal window](img/x11_simulate_xterm.png)

The result of `op` is printed in the middle: `@m.xm1.m0[id] = 2.333125e-04`, which is 233.3 µA. It matches the 233.4 µA that `mos_quick.py` computed in Section 4. **Cross-checking the same number with two methods** is the best habit in simulation (and in measurement). When you are done, type `quit` at `ngspice 1 ->` to close the window.

### 5.6 View the waveforms

Hold **Ctrl** and click the green arrow (Load waves) on the drawing with the left mouse button. Xschem reads `simulations/tb_nfet_char.raw` and draws the Id–VDS curve family:

![Id–VDS characteristic curves](img/x12_waves.png)

- From bottom to top, the five lines are VGS = 0.6, 0.9, 1.2, 1.5, 1.8 V. The x-axis `v(v-sweep)` is the swept value of VD.
- The sloped area on the left is the **linear region** (VDS < Vdsat), where the transistor acts like a resistor. The flat area on the right is the **saturation region**, where the transistor acts like a current source. An amplifier must be biased here.
- The lines in saturation are not perfectly flat. The slope is gds (channel-length modulation).

Graph controls: move the mouse over the graph, use the scroll wheel to zoom, hold the middle button and drag to pan, and press **f** to go back to the full view.

---

## 6. Extension: open the RX-5G LNA schematic

The LNA simulated in the previous ngspice tutorial has its Xschem schematic at `projects/rx5g_student/xschem/lna.sch`. Open it with its own `xschemrc`:

```bash
cd /mnt/d/cursor/openPDK/projects/rx5g_student/xschem
xschem lna.sch &
```

![RX-5G LNA schematic](img/x13_lna_sch.png)

Now you can understand every device on it: M1 and M2 are `nfet_03v3` (W = 100 µm, L = 0.28 µm, nf = 10). CIN, CEX, CD, and CC are `cap_mim_2f0fF`. RBG is `ppolyf_u_1k`. LG, LS, and LD are equivalent models of spiral inductors that we made ourselves. You can use `mos_quick.py` to look up the parameters of M1 at the LNA bias:

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
python3 tools/mos_quick.py nfet_03v3 --w 100u --l 0.28u --nf 10 --m 2 --vgs 0.892 --vds 0.658
```

VGS and VDS come from the operating point in Section 4 of the LNA tutorial (gate 0.901 V, source 9.2 mV, drain 0.667 V, then subtract). The result is Id ≈ 3.61 mA and gm ≈ 21.6 mS. This differs by about 1 % from the 3.563 mA and 21.5 mS of the LNA tutorial. That tutorial used the model files in `pdk/Chipathon2025/` in the repo. Here we use the PDK models installed by ciel. The two versions differ slightly. **When you compare numbers, first confirm that everyone uses the same model version.** This is the same as making sure you use the same calibration standards and cables in a measurement.

---

## 7. Reminders for beginners on simulation and measurement

1. **DC first, then AC / RF.** Each time you change the circuit, first check the DC operating point (Id, node voltages, transistors in saturation). If the operating point is wrong, the S-parameters and noise that follow mean nothing. In measurement it is the same: apply the DC bias first, check that the current is right, and then connect the network analyzer.
2. **Units and suffixes.** `u` is micro, `m` is milli, and only `meg` is mega (see Section 5.3). If you see an unreasonable number, suspect the units first.
3. **Current direction.** The current of a SPICE voltage source is positive when it "flows into the + terminal," so the supply current is often negative. Measurement instruments (SMUs) also have their own sign rules. When you record data, write down the direction clearly.
4. **Do not exceed the rated voltage.** The simulator does not stop you, but a real device will break. In measurement, always set the current limit of the supply first, then raise the voltage slowly.
5. **A model is not the real thing.** A simulation has no layout parasitics, pads, probes, or bond wires. The fT and gain of a real chip are usually lower than in simulation, and the gap grows with frequency. This is why the chip design flow has "post-layout simulation" later, and why measurements need calibration (SOLT and so on) and de-embedding.
6. **Consider process corners and temperature.** `typical` is only the average. At least also run `ss` (slow) and `ff` (fast), and high temperature (for example 85 °C), to confirm that the circuit still works in the worst case.
7. **Model range is not a design rule.** The L and W ranges listed by `pdk_catalog.py` are the valid range of the model. Whether you can build it is decided by DRC.
8. **Record your settings.** For every simulation, note the device size, bias, corner, temperature, and ngspice version. Only then can you find the cause of a difference when you compare with measured data later.

---

## 8. Command cheat sheet

| What you want to do | Command |
|---|---|
| Set the PDK path | `export PDK_ROOT=/root/.ciel PDK=gf180mcuD` |
| List all devices, make the CSV | `python3 tools/pdk_catalog.py` |
| Find a device by keyword | `python3 tools/pdk_catalog.py find keyword ...` |
| Show data for one device | `python3 tools/pdk_catalog.py show device_name` |
| Look up transistor operating point parameters | `python3 tools/mos_quick.py device --w ... --l ... --vgs ... --vds ...` |
| Sweep and plot Id, gm/Id, fT | The line above plus `--sweep --png file_name.png` |
| Open the PDK test circuit index | `xschem $PDK_ROOT/$PDK/libs.tech/xschem/tests/0_top.sch &` |
| Open the Xschem files of this tutorial | `cd xschem && xschem &` |
| Run a netlist without a window | `ngspice -b simulations/tb_nfet_char.spice` |

---

## 9. Common errors

| Symptom | Cause and fix |
|---|---|
| `cannot open display`, or the Xschem window does not appear | WSLg did not start. Run `wsl --shutdown` in PowerShell and reopen Ubuntu. Or check that `echo $DISPLAY` has a value (usually `:0`). |
| Xschem opens empty, or symbols show as red boxes with `symbol not found` | You did not start it in the `xschem/` folder, so `xschemrc` was not read. Or `PDK_ROOT` and `PDK` are not set. First `cd` to `xschem/` and set the environment variables, then open it. |
| `pdk_catalog.py` shows "symbol library not found" | Same as above: `PDK_ROOT` / `PDK` is not set. |
| ngspice: `unknown subckt: nfet_03v3` | The netlist did not load `.lib ... typical`, or the path is wrong. Check the MODELS box and the path in the netlist. |
| ngspice: `unknown subckt: nfet_10v0_asym` | The ngspice models of this PDK version do not have this device (see Section 3.1). Use another device. |
| The netlist has `net1` and `net2`, or all simulation results are 0 | A wire is not connected to a pin end point, or a label is not on a wire. Select the wire and press **k** to check. |
| A parameter looks a million times too big | Wrong unit suffix (`M` is milli, not mega; or you forgot to write `u`). |
| The graph is still empty after Ctrl+click on the arrow | You did not click Simulate yet, or the simulation failed and made no raw file. Check that `simulations/tb_nfet_char.raw` exists. |
| Chinese text on the drawing turns into boxes | Use only English on Xschem drawings. Put the Chinese notes in the document. |

---

## Appendix A: Retake screenshots, rebuild the PDF and video

All screenshots, the PDF, and the video can be regenerated by scripts in WSL. You do not need to take screenshots by hand:

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
bash tools/shoot.sh                       # Retake all screenshots under img/ in a virtual screen (Xvfb)
python3 tools/md2pdf.py GUIDE_PDK_Xschem_WSL.md   # Make the .html and .pdf (calls Windows Edge)
python3 tools/make_video.py               # Make the narrated tutorial video and subtitles under video/
```

- `shoot.sh` needs `xvfb openbox xterm xdotool imagemagick x11-xserver-utils` (install with `apt install`). The Xschem steps are written in `tools/shots.tcl`, and the terminal screens are written in `term_shot` in `shoot.sh`.
- By default `make_video.py` uses the Microsoft neural voice `zh-TW-HsiaoChenNeural` for narration (through `edge-tts`, needs internet; install: `python3 -m venv /root/.venvs/tts && /root/.venvs/tts/bin/pip install edge-tts`). It then uses ffmpeg to build a 1920×1080 video, burns the subtitles into the picture, and also provides an `.srt`. Without internet, add `TTS_ENGINE=windows` to use the built-in Windows Microsoft Yating voice (offline, but it sounds more robotic).
