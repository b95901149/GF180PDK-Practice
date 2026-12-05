# Appendix A: VACASK and Xyce — checking two more open-source simulators against chapter 0

> English translation of the Chinese original (GUIDE_Simulators.md), made with Claude. If anything differs, the Chinese version is authoritative.

Chapter 0 simulates the RX-5G LNA with ngspice and compares it with the commercial ADS, to show that the open-source results can be trusted. This appendix adds two more open-source simulators:

- **VACASK**: a new simulator from the University of Ljubljana, Slovenia. All device models are Verilog-A. It has built-in harmonic balance (HB), HBAC and PSS (including oscillators); version 0.3.4 has no periodic noise analysis (PNOISE) yet.
- **Xyce**: a parallel SPICE simulator from Sandia National Laboratories, USA.

Both run the same transistor and the same LNA as chapter 0. Their numbers are compared one by one with ngspice and ADS. At the end, the speed is compared.

The focus of this chapter is **how to set up the simulation environment correctly**. The design parameters of the transistor and the LNA were explained in chapter 0 and are not repeated here.

| Item compared | ngspice (PDK as is) | ADS | VACASK | Xyce |
|---|---|---|---|---|
| M1 drain current | 3.562777 mA | 3.562779 mA | 3.565500 mA (+0.076 %) | 3.565501 mA (+0.076 %) |
| LNA S21 (3.5 GHz) | 6.5134 dB | 6.5134 dB | 6.5150 dB | 6.5032 dB |
| LNA NF (3.5 GHz) | 2.345 dB | 2.391 dB | 2.713 dB | 2.715 dB |
| vs "BSIM4 4.8 ngspice" | — | — | Id diff < 10⁻⁵ %, S-parameter diff < 10⁻⁶ dB | Id diff 4×10⁻⁵ %, S-parameter diff ≤ 0.022 dB over the whole band |

The VACASK offset in the table is **not a VACASK error**:

- The GF180 model card says `version = 4.5`. ngspice and ADS follow this and run the BSIM4 4.5 code.
- VACASK has only BSIM4 4.8.
- When ngspice is also forced to 4.8, the two agree to six decimal places.

This is the most important lesson of this appendix: **before you compare simulators, check that both sides use the same version of the device model.**

> **Division of work in this chapter** (done by the author with Claude Code; the author only reviewed): Opus 5.5 did the installation, debugging, comparison and writing.

---

## 0. Before you start

### 0.1 Environment

Everything runs in Ubuntu on WSL, the same as chapters 1 to 7. The environment used for this appendix:

| Item | Version |
|---|---|
| Ubuntu (WSL2) | 26.04 LTS, 12 cores |
| ngspice | 45.2 (apt) |
| VACASK | 0.3.4 (official Linux prebuilt) |
| Xyce | 7.10 (built from Sandia source, serial version) |
| ADS | 2025 (results saved in chapter 0; not re-run on this machine) |

Why not install on Windows: VACASK also has a Windows version, but its Verilog-A compiler needs the Visual Studio linker on Windows and runs into a VC++ runtime version problem (see section 11). None of this happens on Ubuntu.

### 0.2 Files of this appendix

| Path | Content |
|---|---|
| `tools/setup_vacask_wsl.sh` | Install VACASK, convert the GF180 models, create the environment files |
| `tools/build_xyce_wsl.sh` | Build Trilinos and Xyce from source |
| `tools/make_sims.py` | Generate the VACASK and ngspice netlists from the chapter 0 data |
| `tools/make_xyce.py` | Generate the Xyce netlists and patch the PDK Xyce model card (`nf`, `fox_sub`) |
| `tools/run_all.sh` | Run all simulations and compare |
| `tools/compare.py` | Read the outputs of the four simulators; produce `data/results.json` and the figures |
| `tools/make_bench.py`, `tools/bench.sh`, `tools/bench_plot.py` | Speed comparison |
| `sim/device/`, `sim/lna/`, `sim/ngspice/`, `sim/xyce/` | Netlists and simulation results |

---

## 1. What each of the two simulators offers

| | VACASK | Xyce |
|---|---|---|
| Developer | University of Ljubljana EDA Lab (Árpád Bűrmen) | Sandia National Laboratories |
| License | AGPL-3.0 | GPL-3.0 |
| Device models | All Verilog-A, compiled by OpenVAF into OSDI shared libraries | Built-in C++ models; Verilog-A can also be attached |
| Netlist syntax | Own format, similar to Spectre | SPICE (close to PSpice/HSPICE) |
| RF analyses | `acsp` (S-parameters), `noise`, **HB**, **HBAC**, **PSS** (including oscillators); no PNOISE in 0.3.4 | `.LIN` (S-parameters), `.NOISE`, **HB** |
| Parameter sweeps | Any analysis can be swept with multiple nested levels, without re-reading the netlist | `.STEP`, `.SAMPLING` |
| Parallelism | OpenMP (device evaluation) | MPI (large circuits) |
| Maturity | New (version 0.3); documentation still being written | Mature; complete documentation |

As in chapter 0, this appendix uses only small-signal analyses (operating point, S-parameters, noise) to compare accuracy, because every simulator has these three and they can be compared item by item.

---

## 2. Install VACASK (WSL)

### 2.1 One line

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_tutorial/tools/setup_vacask_wsl.sh
source ~/.vacask_env
```

The script does five things. They are explained below. If you want to do it step by step yourself, type the commands in sections 2.2 to 2.5.

### 2.2 System libraries

The Linux version of VACASK is built on Debian. At run time it needs KLU (a sparse matrix solver) and OpenBLAS:

```bash
apt-get install -y libklu2 libopenblas0 python3-numpy python3-matplotlib
```

If they are missing, running `vacask` gives:

```text
vacask: error while loading shared libraries: libklu.so.2: cannot open shared object file
```

`ldd` shows all missing libraries at once:

```bash
ldd /opt/vacask/vacask_0.3.4_linux-x86_64/bin/vacask | grep "not found"
```

### 2.3 Download and unpack

The official release page is <https://codeberg.org/arpadbuermen/VACASK/releases>. This appendix uses version 0.3.4:

```bash
cd /root/dl
curl -LO https://codeberg.org/arpadbuermen/VACASK/releases/download/_0.3.4/vacask_0.3.4_linux-x86_64.tar.gz
sha256sum vacask_0.3.4_linux-x86_64.tar.gz      # 780949fc...c44027
mkdir -p /opt/vacask && tar -xzf vacask_0.3.4_linux-x86_64.tar.gz -C /opt/vacask
```

Structure after unpacking:

| Path | Content |
|---|---|
| `bin/vacask` | The simulator |
| `bin/openvaf-r` | Verilog-A compiler (OpenVAF-Reloaded) |
| `lib/vacask/mod/` | Precompiled devices (`resistor.osdi`, `spice/bsim4v8.osdi`, etc.) |
| `lib/vacask/python/` | Python tools: `rawfile.py` (read results), `ng2vc.py` (ngspice netlist converter), `gf180tovc.py` (PDK converter) |
| `share/doc/` | Documentation and examples (`demo/gf180mcu`, `demo/sp`, etc.) |

On Linux, OpenVAF links with the system `ld`. You do not need to install another compiler.

### 2.4 Environment files

The script creates two files.

`~/.vacask_env`: `source` it every time you open a new terminal.

```bash
export PATH=/opt/vacask/vacask_0.3.4_linux-x86_64/bin:$PATH
export PDK_ROOT=/root/vacask_pdk
export PDK=gf180mcuD
export PYTHONPATH=/opt/vacask/vacask_0.3.4_linux-x86_64/lib/vacask/python:$PYTHONPATH
```

`~/.vacaskrc.toml`: tells VACASK where to find the converted PDK models.

```toml
[Paths]
include_path_prefix = [ "$(PDK_ROOT)/$(PDK)/libs.tech/vacask/models" ]
```

VACASK reads `.vacaskrc.toml` from the home folder and then from the current folder. With the file in the home folder, a netlist in any folder can use `include "mos_tt.lib"` directly.

### 2.5 Check

```bash
vacask -dp
```

You should see the simulator, OpenVAF and Python paths, for example:

```text
Simulator binary:   /opt/vacask/vacask_0.3.4_linux-x86_64/bin/vacask
OpenVAF-Reloaded compiler: /opt/vacask/vacask_0.3.4_linux-x86_64/bin/openvaf-r
Python path addition: /opt/vacask/vacask_0.3.4_linux-x86_64/lib/vacask/python
```

---

## 3. Convert the GF180 ngspice models for VACASK

VACASK cannot read ngspice model cards directly. They must first be converted with the `gf180tovc` tool that comes with VACASK. To match chapter 0 exactly, the conversion source is the same model card as in chapter 0 (`pdk/Chipathon2025/models_updated_2025.07.19/ngspice/`).

### 3.1 Convert

The converter expects the folder structure `$PDK_ROOT/$PDK/libs.tech/ngspice/`, so copy the model cards there first:

```bash
mkdir -p $PDK_ROOT/$PDK/libs.tech/ngspice
cp /mnt/d/cursor/openPDK/pdk/Chipathon2025/models_updated_2025.07.19/ngspice/*.ngspice $PDK_ROOT/$PDK/libs.tech/ngspice/
cd $PDK_ROOT/$PDK/libs.tech/ngspice
python3 -m gf180tovc
```

It takes about 10 seconds. The result is in `$PDK_ROOT/$PDK/libs.tech/vacask/models/`, one file per process corner:

| File | Content |
|---|---|
| `gf180_vacask_common.lib` | Loads the OSDI devices (BSIM4, resistor, capacitor, diode) and the default models |
| `design.lib` | Global parameters (statistics switch, MIM corner, etc.) |
| `mos_tt.lib`, `mos_ff.lib` … | MOSFETs, with 16 size bins |
| `mimcap_tt.lib`, `res_tt.lib` … | MIM capacitors, resistors |

The converter maps ngspice `level = 54` (BSIM4) to VACASK `sp_bsim4v8` in every case. That is **BSIM4 4.8**. Section 6 explains the effect.

### 3.2 Two places that need a manual fix

After the conversion, using a PDK resistor directly (for example `ppolyf_u_1k`) gives:

```text
Parameter 'r_length' not found.
  xrbg (vb g1l gnd) ppolyf_u_1k  r_length=9.830u r_width=1.000u
```

**Cause 1: a default value refers to a variable that does not exist.**

In ngspice the subcircuit is written as `.subckt ppolyf_u_1k 1 2 3 r_length=l r_width=w`. When the instance gives `r_length`, ngspice does not evaluate the default `l`. VACASK evaluates every default value. `l` does not exist, so the parameter is not created, and the `r_length` given by the instance becomes "not found".

Fix: replace this kind of default with a concrete number.

```bash
sed -i -E 's/^parameters ([rc]_(length|width))=[lw]$/parameters \1=1e-6/' $PDK_ROOT/$PDK/libs.tech/vacask/models/*.lib
```

**Cause 2: the temperature variable has a different name.**

After the first fix, the next message is:

```text
Variable or constant 'temper' not defined.
```

The circuit temperature variable is called `temper` in ngspice and `$temp` in VACASK. The converter does not replace it.

```bash
sed -i -E 's/\btemper\b/$temp/g' $PDK_ROOT/$PDK/libs.tech/vacask/models/*.lib
```

`setup_vacask_wsl.sh` already contains both fixes. MOSFETs are not affected. Only resistors and MIM capacitors need them.

---

## 4. The first VACASK netlist: a single transistor

Test T10 of chapter 0 takes M1 out of the LNA, biases it at the LNA operating point with ideal bias tees (1 H / 1 F), and measures the 3-port S-parameters. The VACASK version generated by `tools/make_sims.py` (`sim/device/dev_M1.sim`) is:

```text
GF180 nfet_03v3 M1: op, gm/gds by finite differences, 3-port S (chapter 0 T10)

include "gf180_vacask_common.lib"
include "design.lib"
include "mos_tt.lib"

load "inductor.osdi"
load "capacitor.osdi"
model v vsource
model l inductor
model c capacitor
model r sp_resistor

vg (vg 0) v dc=0.9013332
vd (vd 0) v dc=0.6666975
vs (vs 0) v dc=0.00923899
lg (vg g) l l=1
...
vp1 (a1 0) v dc=0
rp1 (a1 pg) r r=50
...
xm (d g s 0) nfet_03v3 w=100u l=0.28u nf=10 ad=31p as=37.2p pd=106.2u ps=127.44u m=2

control
  options temp=27
  save default p("xm:m0","id")
  analysis op1 op
  sweep vgs instance="vg" parameter="dc" values=[0.9008332, 0.9013332, 0.9018332]
    analysis gmop op
  sweep vds instance="vd" parameter="dc" values=[0.6661975, 0.6666975, 0.6671975]
    analysis gdsop op
  analysis sp1 acsp ports=["vp1","rp1","vp2","rp2","vp3","rp3"] from=1e8 to=1e10 step=1e7
endc
```

What differs from ngspice:

| Item | ngspice | VACASK |
|---|---|---|
| Device syntax | `Xm d g s 0 nfet_03v3 w=...` | `xm (d g s 0) nfet_03v3 w=...` (nodes in parentheses) |
| Device type | Set by the first letter (R, C, L, M, X) | Set by the `model` statement; the first letter has no meaning |
| Model loading | `.lib file section` | `load "xxx.osdi"`, `include "xxx.lib"` |
| Control block | `.control … .endc` | `control … endc` |
| S-parameter ports | `V1 pg 0 dc 0 ac 1 portnum 1 z0 50` | Voltage source + series resistor, listed in `ports` of `acsp` |
| Sweeps | `.dc` or an `alter` loop | `sweep` wraps any `analysis` |
| Output | `wrdata` text file | One SPICE raw file per analysis (`op1.raw`, `sp1.raw`) |

Run it and read the result:

```bash
cd /mnt/d/cursor/openPDK/docs/vacask_tutorial/sim/device
vacask dev_M1.sim
python3 -c "from rawfile import rawread; p=rawread('sp1.raw').get(); print(p['s(2,1)'][340])"
```

On the first run, VACASK uses OpenVAF to compile the behavioral resistor in the PDK into `dev_M1.sim__behavioral.osdi`. This takes about 0.6 s. Later runs use the cache.

> **Pitfall:** the opvar `gm` cannot be compared directly. The BSIM4 output variable `id` in VACASK is the current **per m unit** (M1 has m=2, so multiply by 2). The definition of `gm` also differs from ngspice: for M1 it reads 4.69 mS, while the real value is 21.5 mS. In this appendix, gm and gds are always computed by central differences of ±0.5 mV (the two `sweep` blocks above). The opvars are not used.

---

## 5. Single-transistor comparison (chapter 0, T10)

"ng 4.5" is ngspice with the PDK as is. "ng 4.8" is ngspice with the model card changed to BSIM4 4.8 (section 6). gm and gds are central differences of ±0.5 mV.

**M1** (m=2)

| Simulator | Id (mA) | gm (mS) | gds (mS) | Id diff vs ng 4.5 | Id diff vs ng 4.8 | S3P diff vs ng 4.5 (dB/°) |
|---|---|---|---|---|---|---|
| ngspice (4.5) | 3.562777 | 21.5112 | 0.93757 | — | −0.0764 % | — |
| ADS | 3.562779 | 21.5113 | 0.93757 | +0.0001 % | −0.0763 % | 0.00005/0.0003 |
| ngspice (4.8) | 3.565499 | 21.5219 | 0.93829 | +0.0764 % | — | 0.017/0.10 |
| VACASK | 3.565500 | 21.5152 | 0.93835 | +0.0764 % | **+2×10⁻⁶ %** | 0.017/0.14 |
| Xyce | 3.565501 | 21.5219 | 0.93835 | +0.0765 % | **+4×10⁻⁵ %** | 0.018/0.30 |

**M2** (m=1)

| Simulator | Id (mA) | gm (mS) | gds (mS) | Id diff vs ng 4.5 | Id diff vs ng 4.8 | S3P diff vs ng 4.5 (dB/°) |
|---|---|---|---|---|---|---|
| ngspice (4.5) | 3.562776 | 14.0168 | 0.65251 | — | −0.0596 % | — |
| ADS | 3.562780 | 14.0168 | 0.65251 | +0.0001 % | −0.0595 % | 0.00005/0.0009 |
| ngspice (4.8) | 3.564902 | 14.0212 | 0.65290 | +0.0597 % | — | 0.014/0.02 |
| VACASK | 3.564902 | 14.0190 | 0.65291 | +0.0597 % | **< 10⁻⁶ %** | 0.021/0.07 |
| Xyce | 3.564904 | 14.0212 | 0.65291 | +0.0597 % | **+4×10⁻⁵ %** | 0.025/0.28 |

![S21 difference of M1](img/a3_device_s21_delta.png)

The Id of VACASK agrees with ngspice (4.8) to 10⁻⁶ %, but gm differs by 0.03 %. The cause is the **convergence tolerance**. The three points of the difference are only ±0.5 mV apart. A 0.03 % difference in gm is only about 7 nA (2 ppm) of current, which falls inside the default Newton convergence tolerance of VACASK. After adding `options reltol=1e-9 abstol=1e-15 vntol=1e-12` to the netlist and re-running, the VACASK gm becomes 21.52184 mS and gds becomes 0.938287 mS, which agree with ngspice (4.8) to six digits. When you compute small-signal parameters by differences, tighten the tolerances.

The S3P column is the largest |Δ dB| of the nine S-parameters over 0.1 to 10 GHz.

VACASK and ngspice differ by 0.076 %, while ADS differs by only 0.0001 %. The next section explains why.

---

## 6. Key finding: the BSIM4 version

The GF180 model card writes `version = 4.5` in every bin:

```bash
grep -o -iE "version *= *[0-9.]+" sm141064.ngspice | sort | uniq -c
#    194 version = 4.5
#      4 version = 4.6
```

The three simulators treat this parameter differently:

| Simulator | Effect of `version = 4.5` |
|---|---|
| ngspice | Selects the code by version: 4.5 → BSIM4v5, 4.8 → BSIM4 (current version) |
| ADS | Also selects by `version`, so it agrees with ngspice |
| VACASK | Has only the Verilog-A BSIM4 4.8; the converter maps all versions to it |

To check this, copy the model card, change `version = 4.5` to `4.8`, and re-run ngspice (`sim/ngspice/v48/`, generated by `make_sims.py`). Result:

| | M1 Id | Diff to VACASK |
|---|---|---|
| ngspice, PDK as is (4.5) | 3.562777 mA | −0.076 % |
| ngspice, changed to 4.8 | 3.565499 mA | **< 10⁻⁵ %** |
| VACASK (4.8) | 3.565500 mA | — |

After the change to 4.8, the gap between VACASK and ngspice drops from 0.076 % to below 10⁻⁵ %. So the VACASK calculation itself is correct, and the difference comes entirely from the model version.

> **Pitfall:** the BSIM4 4.8 in ngspice-45 does not accept `mulu0`. The `nfet_03v3` subcircuit of the PDK passes `mulu0='1-mis_k*sw_stat_mismatch'` to the transistor. ngspice-41 accepts it. The 4.8 version in ngspice-45.2 reports `unknown parameter (mulu0)`. With mismatch turned off, the value is 1, so the 4.8 copy of the model card simply removes it.

---

## 7. The whole LNA

### 7.1 Convert the netlist with ng2vc

The LNA circuit (spiral inductor model, LNA, bias circuit) comes from `t4_lna.cir` of chapter 0. `make_sims.py` extracts only the circuit part, without models and sources, and saves it as `sim/lna/lna_body.cir`. It is then converted with the converter that comes with VACASK:

```bash
cd sim/lna
python3 -m ng2vc -dr 0 lna_body.cir lna_body.inc
```

`-dr 0` means do not expand `.include`, because the PDK models were already converted in section 3.

> **Pitfall:** ng2vc 0.3.4 converts C and L without a model incorrectly. The ngspice line `Ccinbp n1 gnd 2.55e-14` becomes `ccinbp (n1 gnd) defmod_c 2.5500e-14=1`, which VACASK cannot read. One sed line changes it to `c=` and `l=`:
>
> ```bash
> sed -i -E 's/(defmod_c) +([0-9.eE+-]+)=1/\1 c=\2/; s/(defmod_l) +([0-9.eE+-]+)=1/\1 l=\2/' lna_body.inc
> ```

The converter does not generate the definitions of `defmod_r`, `defmod_c` and `defmod_l`. Add them in the testbench. `sim/lna/lna_common.inc`:

```text
include "gf180_vacask_common.lib"
include "design.lib"
include "mos_tt.lib"
include "mimcap_tt.lib"
include "res_tt.lib"

load "spice/inductor.osdi"
model defmod_r sp_resistor
model defmod_c sp_capacitor
model defmod_l sp_inductor
model v vsource
model i isource

include "lna_body.inc"

vdd (vdd 0) v dc=1.8
vdd33 (vdd33 0) v dc=3.3
ib (vdd33 ibias) i dc=0.0001
xbias (ibias vb vbt vcmlo vcmrf vdd33 0) bias
xlna (rfin out vdd vb 0) lna
```

The S-parameter (`lna_sp.sim`) and noise (`lna_noise.sim`) files each add only a few lines:

```text
// lna_sp.sim
vp1 (a1 0) v dc=0
rp1 (a1 rfin) defmod_r r=50
vp2 (a2 0) v dc=0
rp2 (a2 out) defmod_r r=50
  analysis sp1 acsp ports=["vp1","rp1","vp2","rp2"] from=2.5e9 to=4.5e9 mode="lin" points=200

// lna_noise.sim: the load is excluded with noisy=0, same as chapter 0
vs (src 0) v dc=0 mag=1
rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50 noisy=0
  analysis noise1 noise out="out" in="vs" from=2.5e9 to=4.5e9 mode="lin" points=200
```

The `noise` analysis of VACASK outputs `onoise` (output noise PSD) and `gain` (power gain from the input source to the output). The input-referred noise is `onoise / gain`. NF is computed the same way as in `ng_noise.py` of chapter 0:

```text
F = 1 + (vin² − 4kT·Rs) / (4kT0·Rs),   T = 300.15 K, T0 = 290 K
(vin² = onoise / gain)
```

### 7.2 S-parameters

![LNA S-parameters](img/a1_lna_sparam.png)

Values at 3.5 GHz (dB), and the largest difference to ngspice (4.8) over 2.5 to 4.5 GHz:

| Simulator | S11 | S21 | S12 | S22 | Largest diff over the band vs ng 4.8 |
|---|---|---|---|---|---|
| ngspice (4.5) | −14.5057 | 6.5134 | −44.9490 | −2.1811 | 0.0028 dB |
| ADS | −14.5057 | 6.5134 | −44.9489 | −2.1811 | 0.0026 dB |
| ngspice (4.8) | −14.5061 | 6.5150 | −44.9471 | −2.1811 | — |
| VACASK | −14.5061 | 6.5150 | −44.9471 | −2.1811 | **2×10⁻⁷ dB** |
| Xyce | −14.5065 | 6.5032 | −44.9590 | −2.1771 | 0.022 dB |

The S-parameters of VACASK and ngspice (4.8) agree to 10⁻⁷ dB. This means they are numerically identical.

The currents in the LNA are set by the bias current mirror. So the effect of the model version on the operating point is much smaller than for the single transistor (biased with fixed voltages). The M1 current differs by only 0.004 %, and the S-parameter difference over the whole band is no more than 0.003 dB.

### 7.3 Noise figure

![LNA NF](img/a2_lna_nf.png)

| Simulator | NF (3.5 GHz) | Largest diff over the band vs ng 4.5 | Largest diff over the band vs ng 4.8 |
|---|---|---|---|
| ngspice (4.5) | 2.345 dB | — | 0.55 dB |
| ADS | 2.391 dB | 0.063 dB | 0.49 dB |
| ngspice (4.8) | 2.671 dB | 0.55 dB | — |
| VACASK | 2.713 dB | 0.61 dB | 0.055 dB |
| Xyce | 2.715 dB | 0.61 dB | 0.059 dB |

The 0.05 dB gap between ADS and ngspice already existed in the chapter 0 comparison (T12). The pass criterion there was ≤ 0.063 dB, so it is not investigated again here. The NF of VACASK and Xyce differ from each other by only 0.002 dB, but both are about 0.04 dB higher than ngspice (4.8). The noise breakdown below explains why.

The NF of VACASK is 0.37 dB higher than ngspice. To find the cause, `lna_nzc.sim` outputs the contribution of every device to the output noise at 3.5 GHz (`save full`). ngspice outputs the same data with `.noise ... 1` (`pts_per_summary`):

![Noise breakdown](img/a4_noise_breakdown.png)

Item-by-item result:

- **Source resistance Rs, inductor series resistance, gate resistance**: all three are identical. This means the circuit, the gain and the temperature all agree.
- **Channel thermal noise of M1 and M2**: VACASK is 38 to 54 % higher than ngspice (4.5), but **identical** to ngspice (4.8). The PDK has `tnoimod = 0`, and this thermal noise model is computed differently in BSIM4 4.5 and 4.8.
- **ppolyf resistor body (RBG)**: VACASK adds 1.6×10⁻²⁰ V²/Hz. The ppolyf body in ngspice is a behavioral resistor built from a B-source and **produces no noise**. VACASK converts it into a Verilog-A resistor that produces thermal noise. Physically, the VACASK way is more reasonable.

So the 0.37 dB NF difference splits as follows:

| Source | NF difference |
|---|---|
| Channel thermal noise, BSIM4 4.5 → 4.8 | +0.33 dB |
| ppolyf body noise | +0.04 dB |

> This result is also a reminder: the NF of 2.35 dB calculated with ngspice in chapter 0 **is the value under the BSIM4 4.5 thermal noise model**. Which version is closer to the silicon can only be decided by measurement. A comparison between simulators cannot answer this question.

---

## 8. Xyce

### 8.1 Build from source

Sandia does not provide a prebuilt version for Ubuntu, so you build it yourself. Xyce depends on Trilinos (the numerical libraries of Sandia). Both are downloaded as source from GitHub:

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_tutorial/tools/build_xyce_wsl.sh
/opt/xyce/bin/Xyce -v        # Xyce Release 7.10.0-opensource
```

The steps of the script:

1. `apt-get install` the build tools, SuiteSparse, FFTW, BLAS/LAPACK.
2. Download Xyce 7.10.0 and Trilinos 14.4.0.
3. Build Trilinos with the configuration file `cmake/trilinos/trilinos-base.cmake` that comes with Xyce, and install it to `/opt/xyce/trilinos`.
4. Build Xyce and install it to `/opt/xyce`.

This appendix builds the **serial version** (no MPI). It takes about one hour on 12 cores. Most of the time goes to Trilinos.

> **Pitfall:** GCC 15 cannot build Trilinos 14.4. GCC 15 on Ubuntu 26.04 treats `-Wtemplate-body` as an error, and an unused template in kokkos-kernels inside Trilinos triggers it. Add `-D CMAKE_CXX_FLAGS="-Wno-template-body"` to the Trilinos cmake call (the script already has it).

### 8.2 Model card: use the official Xyce version of the PDK

The Xyce syntax is close to PSpice and cannot read the ngspice model cards directly. The GF180 in open_pdks comes with a Xyce version of the model cards (`libs.tech/xyce/`). Get it with ciel (the version manager of open_pdks):

```bash
pip install ciel
ciel enable --pdk-family gf180mcu 7b70722e33c03fcb5dabcf4d479fb0822d9251c9
ls ~/.ciel/gf180mcuD/libs.tech/xyce/      # design.xyce, sm141064.xyce …
```

The ngspice model card of this version is identical line by line to the Chipathon model card used in chapter 0 (only the line-ending characters differ). So Xyce uses the same parameters as the other simulators.

### 8.3 Two problems in the official Xyce model card

**Problem 1: `nf` is not passed to the transistor.** The `nfet_03v3` subcircuit declares the parameter `NF=1`, but the inner `M0` passes only `M={m}`, not `NF={nf}`:

```text
.SUBCKT nfet_03v3 d g s b
+ PARAMS: W=1e-5 L=2.8e-7 AS=0 AD=0 ... NF=1
M0 d g s b nfet_03v3
+ AD={ad} AS={as} L={l} NRD={nrd} NRS={nrs} PD={pd} PS={ps} W={w} M={m}
```

M1 and M2 both have nf=10. Without NF, BSIM4 treats the device as one finger 100 µm wide, and the gate resistance and the diffusion parasitics are wrong. With the model card as is, T10 gives an S-parameter difference to ngspice of 0.12 dB for M1 and 0.14 dB for M2. `make_xyce.py` copies the model card to `sim/xyce/pdk_nf/` and adds ` NF={nf}` after `M={m}` in the 6 MOSFETs.

**Problem 2: the poly resistor has no substrate capacitance.** In the ngspice version, each end of `ppolyf_u_1k` has a `fox_sub` capacitor to the substrate, with the model `.model fox_sub c cox=8.85e-05`. The Xyce version has only `.MODEL fox_sub C LEVEL=1` and gives no area capacitance, so the capacitance is 0. You can see this by simulating RBG (9.83 µm) alone: at 3.5 GHz the S21 of ngspice has an imaginary part of −j8.9×10⁻⁶, and the Xyce S21 is purely real.

RBG sits at the resonant node of the LNA input match (the residual analysis T5-b in the chapter 0 comparison with ADS found that its 0.43 fF oxide capacitance alone changes S11 by 0.05 dB), so this difference shows up in S11. `make_xyce.py` also patches it to `.MODEL fox_sub C LEVEL=1 CJ=8.85e-5`. The largest S11 difference of the LNA over the whole band drops from 0.065 dB to 0.013 dB.

> Both are conversion problems of the model card, not problems of Xyce itself. Before you use the "other simulator version" of a model card that comes with the PDK, compare one or two devices alone against ngspice.

### 8.4 Netlist syntax

`make_xyce.py` generates the Xyce version from the chapter 0 LNA netlist. What differs from ngspice:

| Item | ngspice | Xyce |
|---|---|---|
| Subcircuit parameters | `Xm d g s 0 nfet_03v3 w=100u ...` | `Xm d g s 0 nfet_03v3 PARAMS: w=100u ...` |
| S-parameter ports | `V1 rfin 0 dc 0 ac 1 portnum 1 z0 50` | `P1 rfin 0 port=1 z0=50` |
| S-parameter analysis | `sp lin 201 2.5e9 4.5e9 0` | `.AC LIN 201 2.5e9 4.5e9` + `.LIN sparcalc=1 format=touchstone2` |
| S-parameter output | Vectors in memory | `<netlist name>.s2p` (Touchstone 2.0) |
| Noise | `.noise v(out) vs lin 201 ...` | `.NOISE V(out) Vs LIN 201 ...` + `.PRINT NOISE INOISE ONOISE` |
| Noiseless load | `RL out 0 50 noisy=0` | `GRL out 0 out 0 0.02` (voltage-controlled current source, no noise) |
| Sweeps | `alter` loop | `.STEP Vdd 1.5 2.1 0.01` |

Two things to watch when you read the Xyce output:

- A Touchstone 2.0 file has keyword lines such as `[Version]` and `[Number of Ports]`. Skip them first. `[Two-Port Data Order] 12_21` means the data order is S11, S12, S21, S22 (row-major). This differs from the Touchstone 1.0 2-port convention (S11, S21, S12, S22).
- `INOISE` in `.NOISE.prn` is already in V²/Hz (power spectral density). Do not square it again.

### 8.5 Results

The BSIM4 of Xyce (`level=14`) is also version 4.8, so compare with ngspice (4.8):

| Item | Xyce vs ngspice (4.8) |
|---|---|
| Id of M1, M2 | 4×10⁻⁵ % |
| gm of M1, M2 | < 10⁻⁴ % |
| gds of M1 | 0.007 %; 0.0003 % after adding `.OPTIONS NONLIN DELTAXTOL=1e-12 RHSTOL=1e-15` (same as the VACASK case in section 5) |
| Single-transistor S3P (0.1 to 10 GHz) | 0.015 dB/0.30° |
| LNA S-parameters (2.5 to 4.5 GHz) | ≤ 0.022 dB |
| LNA NF | 0.059 dB (only 0.002 dB from VACASK) |

DC agrees completely. At high frequency a small difference remains. In the single-transistor figure you can see that the S21 difference of Xyce grows with frequency, about 0.01 dB at 10 GHz. DC agrees and only high frequency differs, so the difference is in the capacitance (charge) part. This appendix did not follow it further. In the band of the LNA (3.5 GHz) it is below 0.002 dB and does not change any conclusion.

---

## 9. Speed comparison

### 9.1 Method

`tools/make_bench.py` and `make_xyce.py bench` use the chapter 0 LNA to generate five jobs, one copy for each of the three simulators:

| Job | Content |
|---|---|
| S-parameters | 2.5 to 4.5 GHz, 201 points |
| Noise | 2.5 to 4.5 GHz, 201 points |
| VDD sweep | VDD 1.5 to 2.1 V, one point every 10 mV (61 points), 201-point S-parameters at each point |
| Transient 20 ns | 3.5 GHz, 10 mV sine input, maximum step 1 ps (about 20 000 steps) |
| Transient 200 ns | Same, 10 times longer (about 200 000 steps) |

Settings for fairness:

- **Single core everywhere.** ngspice has `set num_threads=1` in `~/.spiceinit`. The OpenBLAS of VACASK automatically uses 1 core. Xyce is the serial version.
- **Files on the Linux file system.** Reading a 40 000-line model card from `/mnt/d` goes through the 9p file system of WSL and is slow. The converted VACASK models are in `/root`, while those of ngspice and Xyce would be on `/mnt/d`. That comparison would be unfair. `bench.sh` first copies the netlists and model cards to `/root/bench_work`, then starts timing.
- **Each job runs 5 times; the median is taken.** The time is the run time of the whole program (including reading the netlist and models).
- **The transient results are checked first for agreement.** All three output about 20 000 time points. The output amplitude at 18 to 20 ns agrees within 0.012 dB. So the speed difference is not caused by one side computing fewer time points.

Environment: Intel Xeon W-2135 (3.7 GHz), WSL2 Ubuntu 26.04.

```bash
N=5 bash /mnt/d/cursor/openPDK/docs/vacask_tutorial/tools/bench.sh   # about 4 minutes
```

### 9.2 Results

![Speed comparison](img/a5_benchmark.png)

| Job | ngspice 45 | VACASK 0.3.4 | Xyce 7.10 | VACASK vs ngspice | VACASK vs Xyce |
|---|---|---|---|---|---|
| S-parameters | 0.054 s | 0.101 s | 0.556 s | 0.54× (slower) | 5.5× |
| Noise | 0.052 s | 0.141 s | 0.537 s | 0.37× (slower) | 3.8× |
| VDD sweep | 0.183 s | 0.185 s | 1.74 s | 1.0× | 9.4× |
| Transient 20 ns | 1.35 s | 0.87 s | 2.94 s | **1.55×** | 3.4× |
| Transient 200 ns | 12.9 s | 7.45 s | 19.4 s | **1.74×** | 2.6× |

In addition, when VACASK sees a new netlist, the first run uses OpenVAF to compile the behavioral resistor in the PDK into `<netlist name>__behavioral.osdi`. This takes about 0.6 s more. The same netlist then uses the cache.

### 9.3 How to read it

- **For small-signal analyses (< 0.2 s), what is compared is the start-up time.** ngspice starts fastest. VACASK must load the OSDI shared libraries such as BSIM4, which adds about 0.05 s. Xyce must initialize Trilinos at start-up, about 0.5 s. A person cannot feel any of these times.
- **For the heavy transients, VACASK is about 1.7 times faster than ngspice and about 2.6 times faster than Xyce.** The longer the simulation, the smaller the share of start-up time, and the closer the factor gets to the real computing speed. For the 200 ns transient, VACASK saves 5.5 s (against ngspice) and 12 s (against Xyce).
- **At the scale of chapter 0 (an LNA of about 15 devices), speed is not a reason to change simulator.** All jobs finish within 20 seconds. The speed advantage of VACASK shows only in long transients, large sweeps or larger circuits. Its real strength is the RF steady-state analyses that ngspice does not have: HB, HBAC and PSS (0.3.4 has no periodic noise yet).
- The strength of Xyce is MPI parallelism, which suits circuits with tens of thousands of devices. Here the serial version runs a small circuit, so its strength does not show.

---

## 10. Summary of common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| `libklu.so.2: cannot open shared object file` | KLU and OpenBLAS missing | `apt-get install libklu2 libopenblas0` |
| `File not found. include "gf180_vacask_common.lib"` | VACASK cannot find the PDK model path | Create `~/.vacaskrc.toml` and `source ~/.vacask_env` |
| `Parameter 'r_length' not found` | The default `r_length=l` refers to a nonexistent `l` | sed fix in section 3.2 |
| `Variable or constant 'temper' not defined` | `temper` of ngspice is `$temp` in VACASK | sed fix in section 3.2 |
| ng2vc produces `defmod_c 2.55e-14=1` | Conversion error in ng2vc 0.3.4 | sed fix in section 7.1 |
| Syntax error in `p(xm:m0,ids)` | Hierarchical names need quotes, and the BSIM4 current is called `id` | `p("xm:m0","id")` |
| opvar `gm` differs from ngspice by more than a factor of two | Different opvar definition, and it is a per-m-unit value | Compute by central differences |
| Current difference of 0.08 % between VACASK and ngspice | BSIM4 4.8 vs 4.5 | Section 6 |
| ngspice 4.8 reports `unknown parameter (mulu0)` | BSIM4 4.8 in ngspice-45 has no `mulu0` | Remove `mulu0` from the 4.8 model card |
| gm, gds from differences are off by 0.01 to 0.03 %, but Id agrees | Default Newton convergence tolerance | VACASK: `options reltol=1e-9 abstol=1e-15 vntol=1e-12`; Xyce: `.OPTIONS NONLIN DELTAXTOL=1e-12 RHSTOL=1e-15` |
| `wsl.exe -- bash -lc "...$R..."` variable is empty | When calling wsl from Git Bash, `$` is expanded too early | Write the command into a script file and run that |
| `-Werror=template-body` when building Trilinos | New check in GCC 15 | `-D CMAKE_CXX_FLAGS="-Wno-template-body"` |
| Xyce transistor S-parameters differ by more than 0.1 dB | The Xyce model card of the PDK does not pass `nf` to BSIM4 | Section 8.3, add `NF={nf}` |
| Xyce LNA S11 differs by 0.06 dB | `fox_sub` in the Xyce model card has no capacitance value | Section 8.3, add `CJ=8.85e-5` |
| Reading Xyce `.s2p` fails, or S12/S21 are swapped | Touchstone 2.0 keyword lines and the `12_21` data order | Section 8.4 |
| ngspice and Xyce are especially slow in the benchmark | Reading the model card from `/mnt/d` goes through 9p | Copy to the Linux file system and run there (`bench.sh` does this) |

---

## 11. Extra: running VACASK directly on Windows

Not recommended. If you must use Windows, you will meet three problems in order (test record of this appendix):

1. **OpenVAF crashes as soon as it runs** (`openvaf-r.exe --help` exit code −1073741819). The Event Viewer shows that the faulty module is `MSVCP140.dll` version 14.29. The program was built with VS2022 17.10 or later, and the system VC++ runtime is too old. Fix: install the latest VC++ Redistributable, or copy the new `msvcp140*.dll` and `vcruntime140*.dll` to `vacask\bin`.
2. **Link failure**: on Windows, OpenVAF needs the MSVC `link.exe` (it finds Visual Studio with `vswhere`). Without Visual Studio, you can rename `lld-link.exe` from LLVM to `link.exe` and put it in PATH.
3. **Missing `msvcrt.lib`**: lld cannot find the import library of the C runtime. An OSDI shared library needs only the two symbols `_DllMainCRTStartup` and `_fltused`. `tools/make_crt_stub.py` generates an object file with only these two symbols. Then `link.exe /lib /out:msvcrt.lib crt_stub.obj` packs it into `msvcrt.lib`, and the `LIB` environment variable is set to point at it.

After all three steps, the Windows results are the same as on Linux. The proper way is to install Visual Studio Build Tools (C++ desktop development), but it needs several GB.

---

## 12. Re-run everything

```bash
T=/mnt/d/cursor/openPDK/docs/vacask_tutorial/tools
bash $T/setup_vacask_wsl.sh        # VACASK + GF180 models (about 1 minute)
bash $T/build_xyce_wsl.sh          # Xyce (serial version, about 1 hour on 12 cores)
bash $T/run_all.sh                 # all simulations + data/results.json + img/a1–a4
N=5 bash $T/bench.sh               # speed comparison → data/bench.json, img/a5
```
