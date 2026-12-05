# ngspice Tutorial: Simulating the RX-5G LNA with the GF180 PDK (Windows)

> English translation of the Chinese original (GUIDE_ngspice_LNA.md), made with Claude. If anything differs, the Chinese version is authoritative.

This tutorial shows you how to run a 3.5 GHz low-noise amplifier (LNA) in ngspice on Windows. You will do three things in order:

1. DC operating point (`op`): check that the transistor bias is correct.
2. S-parameters (`sp`): look at input match S11, gain S21, and output match S22.
3. Noise figure (`.noise`): compute the NF of the LNA.

At the end you will learn batch mode, which saves the results to text files so that Python or Excel can plot them.

When you finish, you should get the numbers in the table below at 3.5 GHz. If your numbers match this table, your environment and your steps are correct.

| Item | Expected value |
|---|---|
| M1 drain current Id | 3.563 mA |
| M1 transconductance gm | 21.51 mS |
| S11 | −14.51 dB |
| S21 | 6.51 dB |
| S22 | −2.18 dB |
| NF | 2.35 dB |

---

## 1. Prepare the environment

### 1.1 Required software and files

| Item | Location (relative to the project root `openPDK\`) |
|---|---|
| ngspice-41 (windowed version) | `tools\Spice64\bin\ngspice.exe` |
| ngspice-41 (command-line version) | `tools\Spice64\bin\ngspice_con.exe` |
| GF180MCU ngspice models | `pdk\Chipathon2025\models_updated_2025.07.19\ngspice\` |
| Netlists for this tutorial | `docs\ngspice_tutorial\` |

ngspice has two executables:

- `ngspice.exe`: has its own window. You can type commands and plot. Good for learning and debugging.
- `ngspice_con.exe`: runs inside a terminal (PowerShell). Good for running many netlists at once (batch mode).

First open PowerShell and check that ngspice runs. The commands below list the ngspice files and print the version:

```powershell
cd D:\clin\openPDK\openPDK
dir tools\Spice64\bin\ngspice*
tools\Spice64\bin\ngspice_con.exe -v
```

If you see `ngspice-41 : Circuit level simulation program`, ngspice is ready.

![Check the ngspice version](img/s01_spice64_bin.png)

> If your project is on another drive or in another folder, replace `D:\clin\openPDK\openPDK` with your own path. All PDK paths in the netlists of this tutorial are relative paths. As long as the folder structure stays the same, they work wherever you move the project.

### 1.2 Contents of the tutorial folder

Open `docs\ngspice_tutorial\`. It has three netlists, one for each step:

| File | Content |
|---|---|
| `lna_1_op.cir` | Step 1: DC operating point |
| `lna_2_sp.cir` | Step 2: S-parameters |
| `lna_3_noise.cir` | Step 3: noise figure |

![Tutorial folder](img/s02_tutorial_folder.png)

The circuit is exactly the same in all three netlists. Only the `.control` section at the end (which analysis to run) is different.

### 1.3 The circuit to simulate

This is a cascode LNA with inductive source degeneration:

- The input goes through CIN and LG to the gate of M1. LS is connected to the source of M1. Together with LG and CEX, it sets the 50 Ω input match.
- M2 is stacked on top of M1 (cascode). This raises the gain and the reverse isolation.
- LD, CD, and CC form the output match. RBG gives the gate of M1 its bias from VB.

![LNA circuit (drawn in xschem)](img/lna_schematic.png)

The inductors in the netlist are not ideal inductors. They are equivalent models of spiral inductors (a series L and R, plus a capacitance and a resistance to the substrate). The capacitors are the PDK MIM capacitor `cap_mim_2f0_m2m3_noshield`. RBG is the polysilicon resistor `ppolyf_u_1k`. The transistors are `nfet_03v3` (3.3 V NMOS, BSIM4 model).

---

## 2. Understand the netlist

Open `lna_2_sp.cir` with Notepad (right-click the file, then "Open with", then Notepad). An ngspice netlist has four parts from top to bottom.

### 2.1 Title and PDK models

![Top of the netlist: title and PDK models](img/s03_notepad_top.png)

- The first line is always the title. ngspice treats the first line as the circuit name, not as a component.
- Lines that start with `*` are comments.
- `.include` reads `design.ngspice`. This file sets global PDK parameters (for example, it turns off mismatch).
- `.lib file_name section_name` reads only one section of the file:
  - `typical`: transistor typical corner (the others are `ff`, `ss`, `fs`, `sf`)
  - `mimcap_typical`: MIM capacitor
  - `res_typical`: resistor
- Next is the spiral inductor subcircuit `.subckt ind_lg p1 p2 sub` … `.ends`. `Ls` and `Rs` are the series inductance and resistance. `Cox`, `Rsi`, and `Csi` are the parasitics to the substrate.

### 2.2 The LNA subcircuit

![LNA subcircuit](img/s04_notepad_lna_subckt.png)

`.subckt lna rfin out vdd vb gnd` defines the LNA itself. The pins are, in order: input, output, supply, bias, ground. The first letter of a component name sets the component type:

| Starts with | Component | Example |
|---|---|---|
| `R` | Resistor | `Rm1g g1l m1_gi 4.345` |
| `C` | Capacitor | `Ccinbp n1 gnd 2.5500e-14` |
| `L` | Inductor | `Ls p1 m 4.13262e-09` |
| `V` / `I` | Voltage source / current source | `Vdd vdd 0 1.8` |
| `X` | Subcircuit (all PDK components are subcircuits) | `Xm1 d1 m1_gi s1 gnd nfet_03v3 w=100u l=0.28u nf=10 m=2 ...` |

The `Xm1` line means: the drain, gate, source, and bulk of M1 connect to `d1`, `m1_gi`, `s1`, and `gnd`. The width is 100 µm, the length is 0.28 µm, there are 10 fingers, and there are 2 devices in parallel (m=2).

The `.subckt bias` that follows is the bias circuit. It uses a current mirror to make the VB that the LNA needs.

### 2.3 Supply, ports, and analysis commands

![End of the netlist: supply, ports, and .control](img/s05_notepad_bottom.png)

- `Vdd vdd 0 1.8`: the 1.8 V supply. `0` is ground.
- `Xlna rfin out vdd vb 0 lna`: places the LNA subcircuit.
- `V1 rfin 0 dc 0 ac 1 portnum 1 z0 50`: port 1 (input), 50 Ω. `portnum` is the port number that ngspice uses for S-parameters. `z0` is the reference impedance.
- `V2 out 0 ... portnum 2 z0 50`: port 2 (output).
- Between `.control` and `.endc` is the ngspice script: which analysis to run, what to plot, and what to print.
- The netlist must end with `.end`.

---

## 3. Start ngspice

1. Go to `tools\Spice64\bin\` and double-click `ngspice.exe`. The window below appears. The top is the output area. The bottom line is the command input box. `ngspice 1 ->` is the prompt.

   ![ngspice just started](img/s06_ngspice_start.png)

2. In the input box, type `cd` to change to the tutorial folder (note: paths in ngspice use forward slashes `/`), then press Enter:

   ```text
   cd D:/clin/openPDK/openPDK/docs/ngspice_tutorial
   ```

   ![Type the cd command](img/s07_type_cd.png)

> Why `cd`? The PDK paths in the netlist are relative paths (`../../pdk/...`). ngspice starts from the folder that contains the netlist file, so the models do not depend on the current folder. But the file name after `source` and the files saved by `wrdata` are relative to the current folder. If you `cd` to the tutorial folder first, you can type short file names, and the output data stays in the tutorial folder.

---

## 4. Step 1: DC operating point (op)

In the input box, type:

```text
source lna_1_op.cir
```

`source` reads the netlist and runs the `.control` section automatically. The `.control` of this netlist is:

```text
op
print v(vb) v(xlna.g1l) v(xlna.s1) v(xlna.d1) v(xlna.d2)
print @m.xlna.xm1.m0[id] @m.xlna.xm1.m0[gm]
print @m.xlna.xm2.m0[id] @m.xlna.xm2.m0[gm]
```

![Operating point result](img/s08_op_result.png)

How to read these names:

- `v(xlna.g1l)`: the voltage of node `g1l` inside subcircuit `xlna`. A node inside a subcircuit is named as "instance name.node name".
- `@m.xlna.xm1.m0[id]`: an internal device parameter. In the PDK `nfet_03v3` subcircuit, the real BSIM4 transistor is called `m0`, so the full name of M1 is `m.xlna.xm1.m0`. `[id]` is the drain current and `[gm]` is the transconductance.

| Quantity | Result | Meaning |
|---|---|---|
| v(vb) = v(xlna.g1l) | 0.901 V | Gate bias of M1 (RBG carries no DC current, so the two are equal) |
| v(xlna.s1) | 9.2 mV | Source of M1, tied to ground through the small resistance of LS |
| v(xlna.d1) | 0.667 V | Drain of M1 / source of M2 |
| v(xlna.d2) | 1.769 V | Drain of M2, tied to 1.8 V through LD |
| M1 Id | 3.563 mA | Current of the whole LNA |
| M1 gm | 21.51 mS | Sets the gain and the real part of the input match |

M1 and M2 are in cascode, so they carry the same current. The operating point must be right first. Only then do the S-parameters and noise that follow mean anything.

---

## 5. Step 2: S-parameters (sp)

```text
source lna_2_sp.cir
```

The `.control` of this netlist:

```text
sp lin 201 2.5g 4.5g
let s11db = db(S_1_1)
let s21db = db(S_2_1)
let s22db = db(S_2_2)
plot s11db s21db s22db ylabel 'dB' xlabel 'frequency (Hz)'
print frequency[100] s11db[100] s21db[100] s22db[100]
wrdata lna_sp.txt s11db s21db s22db
```

- `sp lin 201 2.5g 4.5g`: a linear sweep of 201 points from 2.5 to 4.5 GHz (one point every 10 MHz).
- `S_1_1`, `S_2_1`, and so on are complex vectors made by the sp analysis. `db()` takes 20·log10|S|.
- `print vector[100]` prints point 100 (the index starts at 0).
- `wrdata` saves vectors to a text file (Section 7).

After the run, the ngspice output area prints the values at 3.5 GHz (point 100 = 2.5 GHz + 100 × 10 MHz):

![S-parameter text result](img/s09_sp_text.png)

A plot window also appears:

![S-parameter curves](img/s10_sp_plot.png)

How to read it:

- **S11** (input reflection): lower is better. At 3.5 GHz it is −14.5 dB, which means only about 3.5 % of the power is reflected. The minimum is near 3.7 GHz. A typical LNA needs S11 < −10 dB.
- **S21** (gain): 6.5 dB at 3.5 GHz. It is higher at low frequency and falls as frequency rises.
- **S22** (output reflection): −2.2 dB. The output match is weak. The output of this LNA connects to a mixer, not to 50 Ω, so the design does not push S22 down.

Tips for the plot window:

- Hold the left mouse button and drag a box on the plot to zoom in on that area.
- Click once with the left button on the plot. The output area prints the coordinates of the cursor position.

---

## 6. Step 3: Noise figure (noise)

```text
source lna_3_noise.cir
```

This netlist changes the two ports to the connections used for noise analysis:

```text
Vs src 0 dc 0 ac 1
Rs src rfin 50
RL out 0 50 noisy=0
```

- `Vs`: the input signal source.
- `Rs`: the 50 Ω source resistance. Its thermal noise is the "reference noise" in the definition of NF.
- `RL`: the 50 Ω load. `noisy=0` means the load adds no noise (NF counts only the noise that the LNA itself adds).

The `.control`:

```text
noise v(out) Vs lin 201 2.5g 4.5g
setplot noise1
let k = 1.380649e-23
let nf = 10*log10(1 + (inoise_spectrum^2 - 4*k*300.15*50) / (4*k*290*50))
plot nf ylabel 'NF (dB)' xlabel 'frequency (Hz)'
print frequency[100] nf[100]
wrdata lna_nf.txt nf
```

- `noise v(out) Vs ...`: runs a noise analysis with `v(out)` as the output and `Vs` as the input.
- ngspice makes two sets of results: `noise1` (the noise spectrum versus frequency) and `noise2` (the integrated values). `setplot noise1` switches to the spectrum set.
- `inoise_spectrum` is the input-referred noise voltage (V/√Hz). It includes the thermal noise 4kTRs of the source resistance Rs itself.
- The definition of NF uses a source resistance at T0 = 290 K as the reference. The circuit temperature is 27 °C (300.15 K), so the formula is written as:

  NF = 10·log10( 1 + (inoise² − 4kT·Rs) / (4kT0·Rs) )

![Noise text result](img/s11_noise_text.png)

![NF curve](img/s12_nf_plot.png)

The NF at 3.5 GHz is 2.35 dB. The lowest NF is near 3.45 GHz, and it gets worse toward higher frequency.

> **Note**: The ngspice `sp` analysis can also take the `donoise` parameter to compute NF directly. But on the ngspice-41 used in this project, the NF from `sp` (about 4.3 dB) does not agree with `.noise`. A cross-check with ADS confirmed that `.noise` is the correct one (ADS gives 2.39 dB). Use the `.noise` method in this section to compute NF.

---

## 7. Batch mode and exporting data

When you change parameters and rerun many times, opening a window each time is slow. Use the batch mode (`-b`) of the command-line version `ngspice_con.exe` instead:

```powershell
cd D:\clin\openPDK\openPDK\docs\ngspice_tutorial
chcp 65001
D:\clin\openPDK\openPDK\tools\Spice64\bin\ngspice_con.exe -b lna_2_sp.cir
```

- `chcp 65001` switches the terminal to UTF-8, so the Chinese comments in the netlist do not turn into garbled text.
- Batch mode cannot plot. `plot` is skipped (you see `Warning: command 'plot' is not available during batch simulation`, which is normal), but `print` and `wrdata` still run.
- Add `-o run.log` to save all output to a file: `ngspice_con.exe -b -o run.log lna_2_sp.cir`.

![Batch mode](img/s14_batch_mode.png)

`wrdata lna_sp.txt s11db s21db s22db` creates `lna_sp.txt` in the tutorial folder. Open it with Notepad:

![Data exported by wrdata](img/s13_wrdata_txt.png)

Each line is one frequency point. The columns are "frequency, s11db, frequency, s21db, frequency, s22db": the frequency column is repeated before each vector. An example that reads it with Python:

```python
import numpy as np
import matplotlib.pyplot as plt

d = np.loadtxt("lna_sp.txt")
f = d[:, 0] / 1e9
plt.plot(f, d[:, 1], label="S11")
plt.plot(f, d[:, 3], label="S21")
plt.plot(f, d[:, 5], label="S22")
plt.xlabel("GHz"); plt.ylabel("dB"); plt.grid(); plt.legend(); plt.show()
```

Excel can also open it directly: "Data → From Text/CSV", and choose "Space" as the delimiter.

---

## 8. Common interactive commands

You can type these commands directly in the input box of the ngspice window (they are most useful after a netlist has run):

| Command | What it does |
|---|---|
| `source file_name.cir` | Read and run a netlist |
| `display` | List the vectors in the current result set |
| `setplot` | List all result sets (op1, sp1, noise1, ...). `setplot sp1` switches to one |
| `plot vector ...` | Plot, for example `plot db(S_1_1)` |
| `print vector ...` | Print values, for example `print s21db[100]` |
| `let new_vector = expression` | Compute a new vector, for example `let mag = mag(S_2_1)` |
| `wrdata file_name vector ...` | Save vectors to a text file |
| `show m.xlna.xm1.m0` | List all operating-point parameters of M1 (Vth, gds, Cgs, ...) |
| `listing` | List the netlist that ngspice actually read (check whether .include was read) |
| `reset` | Clear the results of the previous analysis |
| `quit` | Exit |

---

## 9. Exercises

After each exercise, compare S11, S21, and NF at 3.5 GHz, and think about why they change this way.

1. **Change the source inductor**: In `.subckt ind_ls`, change `Ls p1 m 5.59481e-10` to `7e-10` and rerun Step 2. Which way does the S11 minimum move? The real part of the input impedance ≈ gm·LS/Cgs, so a larger LS makes the real part larger.
2. **Change the bias**: Change `Ib vdd33 ibias 0.0001` (100 µA) to `0.00008` and rerun Steps 1 to 3. How do Id, gm, S21, and NF change?
3. **Change the corner**: Change `.lib ... typical` to `.lib ... ss` (slow transistors) and look at the change in S21 and NF.
4. **Change the temperature**: Add `option temp=85` as the first line of `.control` (and change 300.15 in the NF formula to 358.15). See how much Id and NF change. At 85 °C the Id of M1 is about 3.62 mA.

---

## 10. Common errors

| Message | Cause and fix |
|---|---|
| Cannot find `design.ngspice` or `sm141064.ngspice` | The netlist was moved out of `docs\ngspice_tutorial\`, so `../../pdk/...` no longer points to the right place. Put the netlist back, or change `.include` / `.lib` to the full PDK path. |
| `lna_1_op.cir: No such file or directory` | The current folder is wrong, or the file name is misspelled. Check with `cd`. |
| `cd: too many args` | The path contains a space. Use a folder path without spaces, or wrap the path in quotes. |
| Chinese text in the terminal is garbled | Run `chcp 65001` first. |
| `Warning: command 'plot' is not available during batch simulation` | Batch mode cannot plot. This is normal. Look at the `wrdata` output instead. |
| ngspice closes by itself when you use `meas sp ...` | In this Windows ngspice-41, `meas` on sp results crashes. Use `print vector[index]` to get a single value instead. |
| `unknown subckt: nfet_03v3` | The `.lib ... typical` line was not read. Check the path and the section name. |

---

## Appendix A: Install Xschem (Windows)

> Status: **in progress**. Xschem does not provide an official Windows installer. It provides only Linux source code. On Windows, first install MSYS2, then build Xschem with the MinGW compiler and Tcl/Tk from MSYS2. A.1 below is confirmed. A.2 and later will be filled in after a successful build on a local machine.

### A.1 Install MSYS2

1. Download the installer `msys2-x86_64-20261120.exe` (about 81 MB) from <https://www.msys2.org/> (the 2026-11-20 release of GitHub `msys2/msys2-installer`).
2. Double-click to run it. Use the default install path `C:\msys64` (the path must not contain spaces or Chinese characters).
3. When the install finishes, the **MSYS2 UCRT64** terminal opens. First update the packages:

   ```bash
   pacman -Suy
   ```

   If it asks you to close the terminal, close it, reopen "MSYS2 UCRT64" from the Start menu, and run `pacman -Suy` once more.

### A.2 Build Xschem (to be added)

To be added after local build verification: the required packages (gcc, make, tcl, tk, cairo, and so on), getting the source code, `./configure`, `make`, `make install`, and setting the ngspice path in Xschem (Simulation → Configure simulators and tools).
