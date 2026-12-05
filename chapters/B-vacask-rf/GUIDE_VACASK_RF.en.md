# Appendix B: Harmonic balance (HB) in VACASK, and checking the inductor with openEMS

> English translation of the Chinese original (GUIDE_VACASK_RF.md), made with Claude. If anything differs, the Chinese version is authoritative.

Appendix A showed that VACASK agrees with ngspice and ADS for DC, S-parameters and noise. This appendix covers only the analysis that VACASK **does well and ngspice does not have**: **harmonic balance (HB)**. The circuit is still the LNA from chapter 0.

Also, the spiral inductors in chapters 0 to 7 have always been modelled with an analytic formula (`projects/rx5g/spiral.py`). Here we use **openEMS**, an open-source 3D electromagnetic simulator, to compute the same inductor once, fit it to a π model, put it back into the LNA and rerun with HB. The goal is to see how much a difference in the inductor model changes the LNA figures.

| Item | Result |
|---|---|
| HB small-signal gain vs S21 from appendix A | 6.51507 dB vs 6.51503 dB (difference 0.00004 dB) |
| Single-tone power sweep −40 to +10 dBm (51 points) | HB 1.4 s; input P1dB = −6.8 dBm |
| Two-tone IM3, HB vs transient + FFT | difference ≤ 0.004 dB (Δf = 1 MHz, −20 dBm/tone) |
| IIP3 (Δf = 10 MHz / 1 MHz) | 3.32 / 3.35 dBm (lower-side IM3), IM3 slope 3.006 |
| Two-tone Δf = 1 MHz, one power point at the same accuracy | HB about 2 s; transient 540 to 550 s |
| openEMS LG inductor vs analytic model (3.5 GHz) | L 4.52 vs 5.02 nH, Q 4.47 vs 7.76, SRF 9.3 vs 8.6 GHz |
| openEMS on GPU (RTX 3080) | about 5000 M cells/s; the 12.65 million-cell fine mesh took 59 minutes for both ports |
| LNA with the openEMS inductor (3.5 GHz) | NF +0.90 dB, gain −1.07 dB, S11 minimum 3.73 → 3.96 GHz |

What this chapter does not do:

- **Periodic noise (PNOISE)**: VACASK 0.3.4 does not have it yet. Phase noise of mixers and oscillators still needs commercial tools.
- **Comparison with HSPICE**: there is no license, and HSPICE RF also has HB. The references here are ngspice (no HB, only transient + FFT) and VACASK's own transient.

> **Division of work in this chapter** (done by the author with Claude Code; the author only reviewed): the plan was reviewed by Fable 5.2; the openEMS installation and electromagnetic simulation automation were done by Sonnet 5.5; HB, comparison and writing were done by Opus 5.5.

---

## 0. Before you start

### 0.1 Environment

This continues the WSL Ubuntu environment of appendix A (VACASK 0.3.4 and ngspice 45.2 are already installed, and `~/.vacask_env` has been created). This appendix adds:

| Item | Version |
|---|---|
| openEMS | openEMS-Project 13a54ec (CSXCAD v0.7.0-11), built from source into `/opt/openEMS` |
| openEMS Python | `/opt/openEMS/venv` (Python 3.14 + numpy, scipy, h5py, matplotlib) |

### 0.2 Files of this appendix

| Path | Content |
|---|---|
| `tools/rf_lab.py` | Netlist generation, running and spectrum calculation for HB and transient (`setup`, `hb1`, `hb2`, `b3`, `tran`) |
| `tools/rf_plots.py` | Compute P1dB and IIP3 from the HB sweeps, draw figures b1 and b2, write `data/rf_summary.json` |
| `tools/build_openems_wsl.sh` | Build and install openEMS (CPU) in WSL |
| `tools/build_openems_gpu_wsl.sh` | Add the CUDA toolkit and rebuild the openEMS GPU engine |
| `tools/em/spiral_openems.py` | Build the openEMS model of LG from the chapter 0 geometry and run it |
| `tools/em/gds_lg_openems.py` | Import LG (with the surrounding metal) from the chip GDS and run it |
| `tools/em/run_em.sh`, `rung.sh` | Run the two port excitations one after the other on the Linux file system, then merge into S-parameters |
| `tools/em/fit_pi.py` | Extract L and Q from the Y-parameters, fit the π model, write it as a VACASK subcircuit |
| `tools/em/plot_em.py` | Figures of the inductor geometry and the L and Q comparison |
| `tools/em/notch_gpu_check.py` | Compare GPU and CPU results with the official example |
| `tools/b6_em_lna.py` | Replace LG with the π model; rerun the LNA S-parameters, noise and HB |
| `sim/em/ind_lg_em.inc` | LG subcircuit fitted from openEMS (VACASK) |
| `sim/hb/`, `sim/tran/`, `sim/ngspice/` | Netlists for HB, VACASK transient and ngspice transient |
| `data/` | All results (JSON) |

---

## 1. Why RF needs HB

The nonlinearity figures of an amplifier (P1dB, harmonics, IM3, IIP3) are **steady-state** spectra. A simulator without HB can only do this:

1. Run a transient and wait for the circuit to reach steady state.
2. Take a stretch of time and do an FFT.
3. Repeat for every input power.

Two problems:

- **The smaller the two-tone frequency spacing Δf, the longer the transient.** The FFT window must be at least 1/Δf: Δf = 10 MHz is 100 ns, Δf = 1 MHz is 1 µs. But the time step must follow the 3.5 GHz carrier (about 1 ps). With the settling time added, one transient takes over a million steps.
- **IM3 is very small.** At −20 dBm/tone, IM3 is 46 dB below the fundamental; at −40 dBm, it is 86 dB below. Numerical errors of a transient (truncation error, interpolation, spectral leakage) easily bury it.

HB solves the steady state directly in the frequency domain. The unknowns are the phasors of every node at each frequency (fundamental, harmonics, intermodulation), solved together with Newton's method. It does not wait for settling and has no window problem. It is equally fast for any Δf.

---

## 2. The first HB netlist

### 2.1 Definition of power

Every "input power" in this chapter is the **available power Pav of a 50 Ω source**, the same as `P_1Tone` in ADS. The source is a voltage source in series with 50 Ω:

```text
EMF amplitude (peak) = sqrt(8 × 50 × Pav)
output power = |Vout|² / (2 × 50)        (Vout is the peak phasor from HB)
conversion gain = 20·log10(2·|Vout| / EMF)
```

For example, at Pav = −50 dBm (1e-8 W), the EMF amplitude = 2 mV.

### 2.2 The netlist

The two-tone netlist generated by `tools/rf_lab.py` (`sim/hb/hb2_10.sim`, excerpt):

```text
include "lna_common.inc"

// two series sine sources, both with amplitude a (this parameter is swept)
subckt tones(p n)
  parameters a=1e-3
  vs1 (p m) v type="sine" sinedc=0 ampl=a freq=3.500000e+09
  vs2 (m n) v type="sine" sinedc=0 ampl=a freq=3.510000e+09
ends

xsrc (src 0) tones a=2.000000e-03
rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50

control
  options temp=27 reltol=1e-7 vntol=1e-12 abstol=1e-15
  save v(out)
  analysis h0 hb freq=[3.5e9, 3.51e9] nharm=1 immax=1 store="hs"
  sweep pw instance="xsrc" parameter="a" values=[2.0e-03, ...]
    analysis hb hb freq=[3.5e9, 3.51e9] nharm=5 immax=5 nodeset="hs" store="hs"
endc
```

`lna_common.inc` and `lna_body.inc` are taken directly from appendix A (the LNA of chapter 0, BSIM4 4.8).

### 2.3 Three key points

**(1) Run a first-order HB first and use it as the starting point.** If you run the 5th-order HB directly, Newton's method diverges at the first step (`xlna:d1` shows NaN). VACASK then switches to source stepping automatically (the source is ramped up slowly from 0), which takes 17 steps and 35 to 49 seconds per point. Instead:

- `h0`: an HB with `nharm=1 immax=1`, which converges easily; `store="hs"` saves the solution.
- `hb`: the full HB; `nodeset="hs"` starts from the solution of `h0`.
- In the sweep, every step uses `nodeset="hs" store="hs"`, so each power point starts from the solution of the previous one (continuation).

One point then takes 1 to 2 seconds. Note: you cannot use a solution saved by `op` as the `nodeset` (0.3.4 crashes with `std::bad_variant_access`).

**(2) Wrap the sources in a subckt so that the amplitudes of both sources can be swept.** `sweep` can only change a "device parameter" (`instance=… parameter=…`). A top-level `parameters a=…` cannot be swept (`parameter="a"` gives `instance name not given`; `variable="a"` is a variable of the control block and gives `variable not found`). Put the two sources in `subckt tones` and sweep `a` of `xsrc`, so the two sources change together.

**(3) Tighten the tolerances for IM3.** With the default tolerances, the IM3 output voltage at −40 dBm is about 3×10⁻⁷ V, which is already below the Newton convergence threshold, and the result is off by 1.4 to 1.7 dB. With `reltol=1e-7 vntol=1e-12 abstol=1e-15`, the direct solution and the continuation agree exactly.

### 2.4 Reading the results

In the HB output file, `frequency` is the frequency vector (complex type; take the real part), and each node holds the peak phasor at the corresponding frequency. In a sweep, the raw file joins all points together, so you have to split it yourself:

```python
r = rawread("hb.raw").get()
f = r["frequency"].real
n = len(f) // len(pavs)                    # number of frequencies per power point
v = r["out"].reshape(len(pavs), n)          # one row per power point
```

---

## 3. Single tone: gain compression and harmonics (B1)

```bash
cd /mnt/d/cursor/openPDK/docs/vacask_rf_tutorial
source ~/.vacask_env
python3 tools/rf_lab.py setup      # copy the LNA from appendix A, make the BSIM4 4.8 ngspice model card
python3 tools/rf_lab.py hb1        # −40 to +10 dBm, 1 dB steps, nharm=7
```

The 51 power points take **1.4 seconds** in total.

![Single-tone HB](img/b1_single_tone.png)

| Item | Result |
|---|---|
| Small-signal gain (−50 dBm) | 6.51507 dB; the S21 of appendix A is 6.51503 dB |
| Input P1dB | −6.8 dBm |
| Slopes of HD2 and HD3 (low power) | 2 and 3 (1 and 2 relative to the fundamental), as theory predicts |

### 3.1 Transient check

The `−10 dBm` point is checked with the transient + FFT of two simulators (one period at 3.5 GHz is 0.2857 ns; the last 10 ns = 35 periods are used, so sampling is coherent):

```bash
python3 tools/rf_lab.py tran vacask  1tone -10 0 160 1e-4
python3 tools/rf_lab.py tran ngspice 1tone -10 0 160 1e-4
```

| | Gain (dB) | HD2 (dBc) | HD3 (dBc) | Time |
|---|---|---|---|---|
| HB | 6.0755 | −23.692 | −40.101 | 1.4 s for 51 points |
| VACASK transient 160 ns | 6.0748 | −23.692 | −40.116 | 17.0 s |
| ngspice transient 160 ns | 6.0745 | −23.691 | −40.114 | 24.6 s |

Two traps in the transient:

- **Wait long enough.** At 40 ns the output is still changing. At 160 ns the difference between two adjacent windows is below 0.0001 dB.
- **Tighten reltol.** With `reltol=1e-3` (the default) the gain is off by 0.04 dB; `1e-4` is enough. But you cannot use the `abstol=1e-15` of HB; the transient reports `Timestep too small`.

For a single tone the transient is still fast. The advantage of HB shows mainly with two tones.

---

## 4. Two tones: IM3 and IIP3 (B2)

The two tones are placed at integer multiples of Δf: 3.500 / 3.510 GHz (Δf = 10 MHz) and 3.500 / 3.501 GHz (Δf = 1 MHz). With an FFT window of 1/Δf the sampling is then coherent and there is no leakage.

```bash
python3 tools/rf_lab.py hb2 10     # −40 to −5 dBm/tone, 36 points
python3 tools/rf_lab.py hb2 1
python3 tools/rf_plots.py          # P1dB, IIP3, figures b1, b2
```

![Two-tone HB](img/b2_two_tone.png)

How IIP3 is computed: use only the points from −40 to −25 dBm (IM3 is above the numerical floor and more than 15 dB below P1dB). For each point compute `Pin + (P_fund − P_IM3)/2`, then average. The IM3 on the two sides is listed separately:

| Δf | IIP3 (2f1−f2) | IIP3 (2f2−f1) | IM3 slope | HB time (36 points) |
|---|---|---|---|---|
| 10 MHz | 3.32 dBm | 3.39 dBm | 3.006 | 24 s |
| 1 MHz | 3.35 dBm | 3.36 dBm | 3.006 | 70 s |

The IM3 on the two sides is not exactly symmetric (0.07 dB apart at Δf = 10 MHz). The two IM3 products fall at 3.49 GHz and 3.52 GHz, where the LNA responds differently (memory effect). When Δf shrinks to 1 MHz, the two sides are almost the same.

### 4.1 Transient check and time

The −20 dBm/tone point:

| Δf | Method | IM3 lower side | IM3 upper side | Time |
|---|---|---|---|---|
| 10 MHz | HB | −59.824 | −59.977 | 24 s for 36 points |
| | VACASK transient 300 ns, reltol 1e-4 | −59.825 | −59.954 | 26.6 s |
| | ngspice transient 300 ns, reltol 1e-4 | −59.825 | −59.976 | 34.6 s |
| 1 MHz | HB | −59.893 | −59.914 | 70 s for 36 points |
| | VACASK transient 2.2 µs, reltol 1e-4 | −59.787 | −59.780 | 351 s |
| | VACASK transient 2.2 µs, reltol 1e-5 | −59.892 | −59.914 | 541 s |
| | ngspice transient 2.2 µs, reltol 1e-4 | −59.896 | −59.918 | 551 s |

(Units are dBm. For the transient, the last 1/Δf window is used and its difference from the previous window is checked.)

Key points:

- **The three methods agree** (≤ 0.004 dB), which shows that the HB IM3 is correct.
- **At Δf = 1 MHz, one power point takes 9 minutes in transient; HB takes about 2 seconds per point.** To draw a 36-point curve like figure b2, the transient needs 5.5 hours and HB a little over a minute.
- **A long transient needs a tighter reltol.** For the VACASK transient, `reltol=1e-4` is enough at 300 ns, but at 2.2 µs the error builds up to 0.1 dB and `1e-5` is needed. HB has no such accumulated error.

> **About the times:** all simulations are single-core. While the two Δf = 1 MHz transients and B3 ran, another batch job was running on the same machine (the 12-core load was about 30), so the times are on the long side and only good as orders of magnitude.

---

## 5. HB convergence: how many orders are enough (B3)

HB computes only a finite set of frequencies. With two tones, the frequencies are the combinations `k1·f1 + k2·f2`, and `truncate` decides which ones are kept:

| Method | Combinations kept |
|---|---|
| `diamond` | `|k1| + |k2| ≤ immax` |
| `box` | `|k1| ≤ nharm`, `|k2| ≤ nharm` |
| `hybrid` (default) | diamond plus the `nharm` harmonics of each tone |

```bash
python3 tools/rf_lab.py b3          # → data/hb_b3.json
```

Δf = 10 MHz, one point at low power (−30 dBm/tone) and one near compression (−10 dBm/tone):

| Order (nharm = immax) | Number of frequencies | IM3 low / high at −30 dBm | Gain at −10 dBm | IM3 low / high at −10 dBm |
|---|---|---|---|---|
| 3 | — | no convergence | no convergence | no convergence |
| 5 | 31 | −90.129 / −90.276 | 5.0765 | −29.307 / −29.450 |
| 7 | 57 | −90.129 / −90.276 | 5.0824 | −29.331 / −29.466 |
| 9 | 91 | −90.129 / −90.276 | 5.0827 | −29.267 / −29.449 |

- At low power, order 5 and order 9 are identical. Near compression, they differ by < 0.07 dB. **Order 5 is enough** (all two-tone sweeps in this chapter use order 5).
- Order 3 fails (`zero pivot @ node 'vcmrf'`), even though order 1 converges.
- **All three truncate methods give exactly the same result.** In 0.3.4, `box` is still limited by `immax` (`immax` defaults to `nharm`), so it is the same as `diamond`. The documentation does not say this. For a real box, set `immax = 2 × nharm`: `nharm=5 immax=10` has 61 frequencies, and the IM3 at −10 dBm is −29.304 / −29.418, 0.03 dB from the order-5 diamond. `nharm=3 immax=6` (25 frequencies) converges.

---

## 6. Installing openEMS (WSL Ubuntu)

openEMS is an open-source FDTD (finite-difference time-domain) electromagnetic simulator. By default it computes on multiple CPU threads; newer versions also have a GPU engine (`--engine=gpu`). Ubuntu 26.04 has no openEMS package, so first build the CPU version from source:

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_rf_tutorial/tools/build_openems_wsl.sh
source ~/.openems_env
```

What the script does:

1. `apt-get install` the libraries needed for the build (`libtinyxml-dev`, `libhdf5-dev`, `libvtk9-dev`, `libboost-all-dev`, `libcgal-dev`, `cmake`, and so on). The official `install_deps.sh` only prints the commands and does not install anything.
2. Download openEMS-Project and run `update_openEMS.sh /opt/openEMS --disable-GUI --python`.
3. Create `/opt/openEMS/venv` and install the Python bindings of CSXCAD and openEMS.
4. Write `~/.openems_env` (PATH, LD_LIBRARY_PATH, activate the venv).

Check: the official `MSL_NotchFilter` example (a microstrip line with an open stub) runs in 1 min 54 s. The S21 notch is at 3.671 GHz (−52.9 dB). A quarter-wave estimate gives about 3.8 GHz, so the position is reasonable.

### 6.1 GPU engine (NVIDIA RTX 3080)

The openEMS GPU engine is written in HIP. On an NVIDIA card, `OPENEMS_HIP_AS_CUDA` compiles the HIP source as CUDA. Only the HIP headers are needed, not the AMD compiler:

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_rf_tutorial/tools/build_openems_gpu_wsl.sh
/opt/openEMS/bin/openEMS --engine=gpu -v     # prints "enabled GPU engine"
```

What the script does:

1. Install the **CUDA 13.2 toolkit** (`cuda-toolkit-13-2`) from NVIDIA's WSL repository.
   - **Do not** install the Linux NVIDIA driver in WSL. The driver comes from Windows (`/usr/lib/wsl/lib/libcuda.so`).
   - Ubuntu's own `nvidia-cuda-toolkit` also installs a `libcuda.so.1` that overwrites the Windows one, so do not use it either.
2. Take only the HIP headers from AMD's official `ROCm/rocm-systems` and put them in `/opt/rocm/include`. CUDA 13 needs headers from ROCm 7.2 or later.
3. Reconfigure only the openEMS sub-project (CSXCAD stays as the CPU build), add `-DOPENEMS_HIP_AS_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=86` (the RTX 3080 is sm_86), build, and install to `/opt/openEMS`. The Python bindings do not need to be reinstalled.

On the Python side you only add one argument to `FDTD.Run(..., engine='gpu')`. The same `MSL_NotchFilter` example:

| Engine | Time | Notch frequency | Notch depth |
|---|---|---|---|
| CPU (4 threads) | 182.3 s | 3.6711 GHz | −52.909 dB |
| GPU (RTX 3080) | 4.2 s | 3.6711 GHz | −52.880 dB |

The results agree and the GPU is about 43 times faster. All inductor simulations below use the GPU, at about 5000 M cells/s (grid cells updated per second). The graphics memory is 10 GB, enough for the 12.65 million-cell fine mesh.

---

## 7. Simulating the LG spiral inductor with openEMS (B5)

LG is the gate inductor of the chapter 0 LNA: a square spiral with 3.5 turns, 10 µm line width, 2 µm spacing and 223.5 µm outer diameter. The analytic model (`projects/rx5g/spiral.py`) gives L = 5.02 nH and Q = 7.76 at 3.5 GHz.

### 7.1 Geometry and stack

![openEMS model of LG (top view)](img/em_lg_geometry.png)

| Item | Setting | Source |
|---|---|---|
| Metal heights (µm, from the silicon surface) | Metal3 3.53 to 4.08, Metal4 4.68 to 5.23, Via4 5.23 to 5.83, MetalTop 5.83 to 6.83 | Magic tech file of the PDK, `gf180mcuD.tech` |
| Spiral body | Metal4 + Via4 + MetalTop treated as **one solid** conductor (4.68 to 6.83 µm) | Same assumption as `spiral.py` |
| Conductivity | Chosen so that the sheet resistance equals 0.040 ∥ 0.090 Ω/sq (MetalTop in parallel with Metal4) | Sheet resistance in the PDK documentation |
| Underpass | Metal3, 0.090 Ω/sq | Same as above |
| Oxide | εr = 4.0, up to 10 µm, air above | Back-calculated from the PDK area capacitance (Metal4 to substrate 7.602 aF/µm² → 4.02) |
| Silicon substrate | εr = 11.9, σ = 10 S/m (about 10 Ω·cm), cut at 200 µm, PEC at the bottom | Estimate |
| Ground reference | PEC ground ring 15 µm outside the spiral (15 µm wide, silicon surface to 1 µm) | Assumption for the simulation |
| Ports | Two 50 Ω lumped ports, connected vertically from the ground ring to the leads at the two ends | |

The PDK readthedocs documentation has tables of sheet resistance and capacitance, but **no metal thickness**. The heights were taken from the Magic tech file in the PDK installation directory (the extract section of `libs.tech/magic/gf180mcuD.tech`).

### 7.2 Mesh, extraction and run

| Mesh | Edge cell | Max inner cell | Number of cells | GPU time (two ports) |
|---|---|---|---|---|
| coarse | 0.5 µm | 2 µm | 3.45 million | 10.6 min |
| fine | 0.25 µm | 1 µm | 12.65 million | 59 min |

Each simulation excites only one port, so it is run twice and then merged into 2-port S-parameters (`data/em/lg_*.s2p`). The extraction uses the same definition as `spiral.py` (port 2 grounded):

```text
L = −1 / (ω · Im Y11)
Q = −Im Y11 / Re Y11
```

```bash
source ~/.openems_env
bash tools/em/run_em.sh pdk_fine fine 200 pec gpu --stack pdk
```

Low-frequency check: at 0.1 GHz, Re(−1/Y12) = 7.54 Ω, and the analytic DC resistance is 7.11 Ω (6 % apart). The resistance setting of the conductors is fine.

### 7.3 Results

![LG: openEMS vs analytic model](img/em_lg_LQ.png)

At 3.5 GHz:

| Model | L (nH) | Q | SRF (GHz) |
|---|---|---|---|
| Analytic (`spiral.py`) | 5.02 | 7.76 | 8.6 |
| openEMS coarse | 4.52 | 4.44 | 9.29 |
| openEMS fine | 4.52 | 4.47 | 9.33 |

- **L is 10 % lower** and the self-resonant frequency (SRF) is 0.7 GHz higher.
- **Q is only 58 % of the analytic value.** The loss is not in the metal: the series branch of openEMS (ωLs/Rs, with Ls = 3.64 nH and Rs = 7.5 Ω) has a Q of about 10.6. The drop in Q comes mainly from the **parallel branch**, that is, the loss through the oxide capacitance into the silicon substrate and on to the ground ring.
- This branch depends on the substrate resistivity and the position of the ground ring, and both are estimates (see 7.4). So this is the **difference between two models**, not a measurement on silicon.

### 7.4 Convergence and sensitivity

| Setting changed | L (nH) | Q | SRF (GHz) | Reading |
|---|---|---|---|---|
| Baseline: pdk stack, coarse | 4.516 | 4.44 | 9.29 | |
| Mesh coarse → fine | 4.523 | 4.47 | 9.33 | L differs by 0.2 %, Q by 0.7 %: the mesh has converged |
| Substrate 200 → 100 µm (old stack) | 4.366 (vs 4.445) | 4.76 (vs 4.74) | 9.91 (vs 9.84) | L differs by 1.8 % |
| Bottom PEC → PML (old stack) | 4.457 (vs 4.445) | 4.72 | 9.83 | 0.3 % difference: the truncation method does not matter |
| Add 1 µm silicon-nitride passivation (εr 7, assumed) | 4.529 | 4.42 | 9.17 | Only the SRF is affected |
| Move the ground ring farther away (ringfar) | 5.256 | 4.19 | 9.25 | **L is 16 % higher** |
| Stack old estimate → PDK | 4.445 → 4.516 | 4.74 → 4.44 | 9.84 → 9.29 | The change in heights matters; the PDK stack is more accurate |

("Old stack" is the estimate used before switching to the PDK heights: Metal4 bottom at 5.2 µm and MetalTop 1.1 µm thick.)

**The position of the ground ring has the largest effect**: in openEMS, the "inductance" is the inductance of the whole loop between the port and the ground reference. The farther the ring, the larger the loop, and the larger L. The analytic model has no such quantity. For a real chip you need the Metal1 ground plane around LG and its connection to the substrate. The next section imports it directly from the GDS.

### 7.5 Import from GDS

`gds_lg_openems.py` reads the chip GDS (`docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds`) with the KLayout Python module:

- It takes the IND_MK box of LG plus a margin. Metal1 to MetalTop and Via1 to Via4 are all imported and extruded to the Magic heights.
- The leads connected to LG are cut 14 µm outside the box. Other metal is kept as floating metal.
- The ground reference is the real Metal1 ground plane of the layout (with an 8 µm keep-out around the inductor). It is assumed to be PEC from the silicon surface to the top.
- Via arrays are merged into blocks with a conductivity of 9e6 S/m. Coordinates are snapped to 0.5 µm.

![LG imported from GDS](img/em_lg_gds_geometry.png)

**Note**: the v3.1 GDS uses the LG optimised in chapter 5 (4.5 turns, 12 µm line width, 209 µm outer diameter), not the 3.5 turns of the chapter 0 LNA. So it is used only to compare with the analytic model of the **same geometry**, and is not put into the chapter 0 LNA.

| 4.5-turn LG, 3.5 GHz | L (nH) | Q | SRF (GHz) |
|---|---|---|---|
| Analytic (`spiral.py`) | 5.32 | 8.36 | 7.55 |
| openEMS (GDS import, 10.43 million cells, 32 min) | 4.24 | 4.41 | 9.53 |

Chapter 5 raised Q from 7.76 to 8.36 with the analytic model. openEMS does not see this improvement: 4.47 for 3.5 turns, 4.41 for 4.5 turns. The reason is the same as in 7.3. In the analytic model, Q is set mainly by the metal resistance, which is what chapter 5 changed. In openEMS, Q is limited mainly by substrate loss, and a wider line does little for it.

### 7.6 Fitting the π model

`fit_pi.py` fits a π model of the same form as in `spiral.py` to the Y-parameters from 2.5 to 4.5 GHz (series Ls, Rs, Cs; Cox, Rsi, Csi at both ends to the substrate):

```bash
/opt/openEMS/venv/bin/python tools/em/fit_pi.py --run pdk_fine --write-main   # → sim/em/ind_lg_em.inc
```

| Fit | L error (rms) | Q error (rms / max) | Fitted SRF |
|---|---|---|---|
| 3.5 turns, pdk_fine | 0.14 % | 3.6 % / 6.1 % | 10.1 GHz (EM 9.33) |
| 4.5 turns, GDS | 0.24 % | 1.8 % | 10.4 GHz (EM 9.53) |

The in-band error is small. But the fitted SRF is 0.8 to 0.9 GHz higher than the EM value, so **the model is not accurate out of band**.

---

## 8. Putting the openEMS inductor back into the LNA (B6)

Only the LG of the chapter 0 LNA is replaced with `ind_lg_em.inc` (the pdk_fine fit). The other inductors stay analytic. The same S-parameter, noise, single-tone and two-tone HB runs are repeated:

```bash
source ~/.vacask_env && python3 tools/b6_em_lna.py    # → data/b6/summary.json, img/b6_em_vs_analytic.png
```

![LNA: analytic LG vs openEMS fit](img/b6_em_vs_analytic.png)

| 3.5 GHz | LG analytic | LG openEMS | Difference |
|---|---|---|---|
| S21 (dB) | 6.52 | 5.45 | −1.07 |
| S11 (dB) | −14.51 | −12.63 | +1.88 |
| S11 minimum | −18.3 dB @ 3.73 GHz | −21.3 dB @ 3.96 GHz | up by 0.23 GHz |
| S22 (dB) | −2.18 | −2.16 | 0.03 |
| NF (dB) | 2.71 | 3.62 | **+0.90** |
| Input P1dB (dBm) | −6.79 | −5.94 | +0.85 |
| IIP3 (dBm, Δf = 10 MHz, low / high side) | 3.32 / 3.39 | 4.11 / 4.18 | +0.79 |
| HD2 @ −10 dBm (dBc) | −23.69 | −25.25 | −1.55 |
| HD3 @ −10 dBm (dBc) | −40.10 | −41.87 | −1.77 |

- **L gets smaller**, so the resonance of the input match moves up, and the S11 minimum moves from 3.73 to 3.96 GHz.
- **Q gets lower.** LG sits in front of the gate, so its loss resistance adds directly to the input noise: NF is 0.9 dB higher and the gain is 1.07 dB lower.
- The signal at the gate is smaller, so P1dB and IIP3 improve by about 0.8 dB, which almost equals the loss in gain. Referred to the output, the linearity is not better.
- HD2 and HD3 are at 7 and 10.5 GHz, close to or above the SRF, where the π model is not accurate (see 7.6). These two rows show only the trend.
- The HB time is the same in both runs (about 2.3 s for 51 single-tone points, about 11 s for 36 two-tone points). The π model adds no computation.

Conclusion: if the openEMS result is closer to the silicon than the analytic model, the chapter 0 LNA needs LG and the match redesigned, and NF differs by about 0.9 dB. But the difference between the two comes mainly from the assumptions about the substrate and the ground reference (7.4). To decide which is right, you need chip measurements or the foundry's inductor model.

---

## 9. Common pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| HB gives NaN at the first step, switches to source stepping, 30 to 50 s per point | Solving a high-order HB directly from zero | First run an HB with `nharm=1 immax=1` and `store=`, then continue with `nodeset=` (section 2.3) |
| Crash with `std::bad_variant_access` | The solution saved by `op` was used as the HB `nodeset` | Use the solution saved by HB |
| `instance name not given` / `variable not found` | `sweep` cannot sweep a top-level parameter | Wrap the source in a subckt and sweep `instance=… parameter=…` |
| IM3 at low power is off by 1 to 2 dB | The default tolerances are above the IM3 voltage | `reltol=1e-7 vntol=1e-12 abstol=1e-15` |
| Do not know how to split the raw file of a sweep | The frequencies of all points are joined together | `reshape(number of points, number of frequencies)` |
| Transient `Timestep too small` | The HB `abstol` was applied to the transient | Tighten only `reltol` for the transient |
| Transient IM3 off by 0.1 dB | Error builds up in transients longer than 2 µs | `reltol=1e-5`, and compare two adjacent windows |
| `truncate="box"` gives the same result as `diamond` | box is still limited by `immax` | `immax = 2 × nharm` |
| Order-3 HB does not converge | The spectrum is too sparse | Use order 5 or higher, or `box` with `immax = 2 × nharm` |
| Libraries still missing after openEMS `install_deps.sh` | It only prints the apt commands | Run the printed commands yourself |
| CUDA 12.8 build fails (`exception specification is incompatible`) | `math.h` of glibc 2.43 in Ubuntu 26.04 conflicts with CUDA 12.8 | Use CUDA 13.2 with HIP headers from ROCm 7.2 or later |
| GPU not found in WSL, or the driver is confused | A Linux driver or Ubuntu's `nvidia-cuda-toolkit` was installed in WSL | Install only `cuda-toolkit-*` from NVIDIA's WSL repository |
| A `-D` option added to the top-level superbuild has no effect | ExternalProject does not forward options | Reconfigure only the openEMS sub-project |
| L from openEMS changes with the model size | L is the inductance of the whole loop from the port to the ground reference | Make the ground reference match the real layout (GDS import) |
| The inductor in the GDS differs from the one in the schematic | The chip version uses the LG optimised in chapter 5 | Check turns, line width and outer diameter before importing |

---

## 10. Rerun everything

```bash
H=/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial
source ~/.vacask_env
cd $H
python3 tools/rf_lab.py setup
python3 tools/rf_lab.py hb1                                  # about 2 s
python3 tools/rf_lab.py hb2 10                               # about 30 s
python3 tools/rf_lab.py hb2 1                                # about 1 min
python3 tools/rf_lab.py b3                                   # about 3 min
python3 tools/rf_lab.py tran vacask  1tone -10 0  160 1e-4   # about 20 s
python3 tools/rf_lab.py tran ngspice 1tone -10 0  160 1e-4
python3 tools/rf_lab.py tran vacask  2tone -20 10 300 1e-4   # about 30 s
python3 tools/rf_lab.py tran ngspice 2tone -20 10 300 1e-4
python3 tools/rf_lab.py tran vacask  2tone -20 1 2200 1e-5   # about 9 min
python3 tools/rf_lab.py tran ngspice 2tone -20 1 2200 1e-4   # about 9 min
python3 tools/rf_plots.py

# openEMS (GPU): about 10 min each, fine about 1 hour
source ~/.openems_env
bash tools/em/run_em.sh pdk_coarse coarse 200 pec gpu --stack pdk
bash tools/em/run_em.sh pdk_fine   fine   200 pec gpu --stack pdk
for E in 1 2; do /opt/openEMS/venv/bin/python tools/em/gds_lg_openems.py run --name gds --exc $E; done   # GDS import, about 32 min
/opt/openEMS/venv/bin/python tools/em/gds_lg_openems.py combine --name gds
/opt/openEMS/venv/bin/python tools/em/fit_pi.py --run pdk_fine --write-main
/opt/openEMS/venv/bin/python tools/em/plot_em.py
source ~/.vacask_env
python3 tools/b6_em_lna.py                                   # about 30 s
```
