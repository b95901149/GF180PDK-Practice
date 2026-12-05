# 安裝與環境交接

本 repo **不包含** `tools/` 安裝檔（ngspice、KLayout、Python venv、tectonic、OpenEMS 等）。請在本機 `D:\cursor\openPDK\tools\` 自行備妥後再跑模擬。

## 必要軟體（本機路徑）

| 用途 | 路徑 |
|---|---|
| Python／畫圖／報表 | `C:\ProgramData\anaconda3\python.exe`（本機為 Miniconda junction） |
| 產 GDS、LVS、KLayout 截圖（需 `klayout.db`） | `D:\cursor\openPDK\tools\glayout-venv\Scripts\python.exe` |
| ngspice | `D:\cursor\openPDK\tools\Spice64\bin\ngspice_con.exe` |
| KLayout | `D:\cursor\openPDK\tools\klayout\klayout_app.exe` |
| 編譯 LaTeX（tectonic） | `D:\cursor\openPDK\tools\tectonic\tectonic.exe` |
| PDK 模型（ngspice） | `D:\cursor\openPDK\pdk\Chipathon2025\models_updated_2025.07.19\ngspice` |

可選：

| 用途 | 路徑 |
|---|---|
| OpenEMS／CSXCAD | `D:\cursor\openPDK\tools\openEMS`（見根目錄 `env.ps1`） |

**不要**使用 Windows Store 的 `python`（`WindowsApps`）。

## 環境變數

在 PowerShell：

```powershell
. D:\cursor\openPDK\env.ps1
```

會把 ngspice／KLayout／tectonic 等加入 `PATH`，並設定 `PDK_ROOT`、`OPENPDK_PYTHON`。

## WSL Ubuntu（開源互動流程）

已可在 WSL `Ubuntu` 使用：

| 工具 | 指令 |
|---|---|
| ngspice | `ngspice` |
| KLayout | `klayout` |
| Xschem | `xschem` |
| Magic | `magic` |
| Netgen LVS | `netgen-lvs`（或 `/usr/lib/netgen/bin/netgen`） |

工作區掛載路徑：`/mnt/d/cursor/openPDK`。

`ciel` 已啟用 build `7b70722e33c03fcb5dabcf4d479fb0822d9251c9`；`PDK_ROOT=/root/.ciel`，`PDK=gf180mcuD`（見 `/root/.bashrc.openpdk`）。

## 主操作流程（學生包）

工作目錄：`D:\cursor\openPDK\projects\rx5g_student`。細部指令見該目錄 [`README.md`](projects/rx5g_student/README.md)。

1. **確認環境**：Anaconda Python、ngspice、PDK 模型路徑與 `sim.py` 一致。
2. **區塊模擬**：`tb_lna.py`、`tb_mixer.py`、`tb_vco.py`、製程角／雜訊等腳本；結果對 `reference/data/`。
3. **系統模擬**：`system.py`／`sys_meas.py`／`nf_sys.py` 等（耗時較長；波形寫入本機 `run/`，不進 Git）。
4. **出圖**：`figs.py`、`schem.py`、`klayout_shot.py` → `fig/`。
5. **產報**：用 tectonic 編譯 `report/*.tex` → PDF。

作者端全晶片流程在 `projects/rx5g/`，交接細節見該目錄 `HANDOFF.md`。

## PDK 說明

製程模型與製程檔差異見 [`docs/GF180-ngspice模型與製程檔.md`](docs/GF180-ngspice模型與製程檔.md)。
