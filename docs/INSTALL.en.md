# Installation and environment handoff

> English translation of the Chinese original (INSTALL.md), made with Claude. If anything differs, the Chinese version is authoritative.

This repo **does not include** the `tools/` installers (ngspice, KLayout, Python venv, tectonic, OpenEMS, etc.). Prepare them yourself in `D:\cursor\openPDK\tools\` on your machine before running simulations.

## Required software (local paths)

| Purpose | Path |
|---|---|
| Python / plotting / reports | `C:\ProgramData\anaconda3\python.exe` (a Miniconda junction on the author's machine) |
| Generate GDS, LVS, KLayout screenshots (needs `klayout.db`) | `D:\cursor\openPDK\tools\glayout-venv\Scripts\python.exe` |
| ngspice | `D:\cursor\openPDK\tools\Spice64\bin\ngspice_con.exe` |
| KLayout | `D:\cursor\openPDK\tools\klayout\klayout_app.exe` |
| Compile LaTeX (tectonic) | `D:\cursor\openPDK\tools\tectonic\tectonic.exe` |
| PDK models (ngspice) | `D:\cursor\openPDK\pdk\Chipathon2025\models_updated_2025.07.19\ngspice` |

Optional:

| Purpose | Path |
|---|---|
| OpenEMS / CSXCAD | `D:\cursor\openPDK\tools\openEMS` (see `env.ps1` in the root folder) |

Do **not** use the Windows Store `python` (`WindowsApps`).

## Environment variables

In PowerShell:

```powershell
. D:\cursor\openPDK\env.ps1
```

This adds ngspice, KLayout, tectonic, etc. to `PATH`, and sets `PDK_ROOT` and `OPENPDK_PYTHON`.

## WSL Ubuntu (open-source interactive flow)

These are already usable in WSL `Ubuntu`:

| Tool | Command |
|---|---|
| ngspice | `ngspice` |
| KLayout | `klayout` |
| Xschem | `xschem` |
| Magic | `magic` |
| Netgen LVS | `netgen-lvs` (or `/usr/lib/netgen/bin/netgen`) |

Workspace mount path: `/mnt/d/cursor/openPDK`.

`ciel` has build `7b70722e33c03fcb5dabcf4d479fb0822d9251c9` enabled; `PDK_ROOT=/root/.ciel`, `PDK=gf180mcuD` (see `/root/.bashrc.openpdk`).

## Main workflow (student package)

Working directory: `D:\cursor\openPDK\projects\rx5g_student`. See that folder's [`README.md`](projects/rx5g_student/README.md) for detailed commands.

1. **Check the environment**: Anaconda Python, ngspice, and the PDK model path match `sim.py`.
2. **Block simulation**: `tb_lna.py`, `tb_mixer.py`, `tb_vco.py`, and the process corner / noise scripts; compare results against `reference/data/`.
3. **System simulation**: `system.py` / `sys_meas.py` / `nf_sys.py`, etc. (takes a long time; waveforms are written to the local `run/` and are not committed to Git).
4. **Figures**: `figs.py`, `schem.py`, `klayout_shot.py` → `fig/`.
5. **Reports**: compile `report/*.tex` with tectonic → PDF.

The author's full-chip flow is in `projects/rx5g/`; see `HANDOFF.md` in that folder for handoff details.

## About the PDK

For the differences between the process models and the process files, see [`docs/GF180-ngspice模型與製程檔.md`](docs/GF180-ngspice模型與製程檔.md).
