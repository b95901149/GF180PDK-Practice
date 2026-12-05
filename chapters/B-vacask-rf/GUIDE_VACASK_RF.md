# 附錄 B：VACASK 的諧波平衡（HB）與 openEMS 電感驗證

附錄 A 證明了 VACASK 的直流、S 參數、雜訊和 ngspice、ADS 一致。這個附錄只做 VACASK **擅長、而 ngspice 沒有**的分析：**諧波平衡（Harmonic Balance，HB）**。電路仍是第 0 章的 LNA。

另外，第 0～7 章的螺旋電感一直用解析公式（`projects/rx5g/spiral.py`）建模。這裡用開源的 3D 電磁模擬器 **openEMS** 算一次同一顆電感，擬合成 π 模型，再放回 LNA 用 HB 重跑，看看電感模型的差會讓 LNA 的指標差多少。

| 項目 | 結果 |
|---|---|
| HB 小訊號增益 vs 附錄 A 的 S21 | 6.51507 dB vs 6.51503 dB（差 0.00004 dB） |
| 單音功率掃描 −40～+10 dBm（51 點） | HB 1.4 秒；輸入 P1dB = −6.8 dBm |
| 雙音 IM3，HB vs 暫態 + FFT | 差 ≤ 0.004 dB（Δf = 1 MHz，−20 dBm/tone） |
| IIP3（Δf = 10 MHz／1 MHz） | 3.32／3.35 dBm（低側 IM3），IM3 斜率 3.006 |
| 雙音 Δf = 1 MHz，同精度一個功率點 | HB 約 2 秒；暫態 540～550 秒 |
| openEMS 的 LG 電感 vs 解析模型（3.5 GHz） | L 4.52 vs 5.02 nH，Q 4.47 vs 7.76，SRF 9.3 vs 8.6 GHz |
| openEMS 用 GPU（RTX 3080） | 約 5000 M cells/s；1265 萬格的細網格兩個埠共 59 分鐘 |
| 換成 openEMS 電感後的 LNA（3.5 GHz） | NF +0.90 dB、增益 −1.07 dB、S11 最低點 3.73 → 3.96 GHz |

這一章不做的事：

- **週期雜訊（PNOISE）**：VACASK 0.3.4 還沒有。混頻器、振盪器的相位雜訊仍要用商用工具。
- **和 HSPICE 比**：沒有授權，而且 HSPICE RF 也有 HB。這裡的對照組是 ngspice（沒有 HB，只能用暫態 + FFT）和 VACASK 自己的暫態。

> **本章的分工**（作者用 Claude Code 完成，作者本人只做審閱）：計畫由 Fable 5.2 審核；openEMS 安裝與電磁模擬自動化由 Sonnet 5.5；HB、比對與撰寫由 Opus 5.5。

---

## 0. 開始之前

### 0.1 環境

延續附錄 A 的 WSL Ubuntu 環境（VACASK 0.3.4、ngspice 45.2 已裝好，`~/.vacask_env` 已建立）。本附錄新增：

| 項目 | 版本 |
|---|---|
| openEMS | openEMS-Project 13a54ec（CSXCAD v0.7.0-11），從原始碼編譯到 `/opt/openEMS` |
| openEMS 的 Python | `/opt/openEMS/venv`（Python 3.14 + numpy、scipy、h5py、matplotlib） |

### 0.2 本附錄的檔案

| 路徑 | 內容 |
|---|---|
| `tools/rf_lab.py` | HB 與暫態的網表產生、執行、頻譜計算（`setup`、`hb1`、`hb2`、`b3`、`tran`） |
| `tools/rf_plots.py` | 從 HB 掃描算 P1dB、IIP3，畫圖 b1、b2，寫 `data/rf_summary.json` |
| `tools/build_openems_wsl.sh` | 在 WSL 編譯安裝 openEMS（CPU） |
| `tools/build_openems_gpu_wsl.sh` | 加裝 CUDA 工具包，重編 openEMS 的 GPU 引擎 |
| `tools/em/spiral_openems.py` | 依第 0 章的幾何建立 LG 的 openEMS 模型並執行 |
| `tools/em/gds_lg_openems.py` | 從晶片 GDS 匯入 LG（含周圍金屬）並執行 |
| `tools/em/run_em.sh`、`rung.sh` | 在 Linux 檔案系統中依序跑兩個埠的激發，再合併成 S 參數 |
| `tools/em/fit_pi.py` | 從 Y 參數萃取 L、Q，擬合 π 模型，寫成 VACASK 子電路 |
| `tools/em/plot_em.py` | 電感幾何與 L、Q 比較圖 |
| `tools/em/notch_gpu_check.py` | 用官方範例比較 GPU 和 CPU 的結果 |
| `tools/b6_em_lna.py` | 把 LG 換成 π 模型，重跑 LNA 的 S 參數、雜訊、HB |
| `sim/em/ind_lg_em.inc` | openEMS 擬合出的 LG 子電路（VACASK） |
| `sim/hb/`、`sim/tran/`、`sim/ngspice/` | HB、VACASK 暫態、ngspice 暫態的網表 |
| `data/` | 所有結果（JSON） |

---

## 1. 為什麼 RF 要用 HB

放大器的非線性指標（P1dB、諧波、IM3、IIP3）都是**穩態**的頻譜。沒有 HB 的模擬器只能這樣做：

1. 跑暫態，等電路進入穩態；
2. 取一段時間做 FFT；
3. 每個輸入功率重跑一次。

兩個問題：

- **雙音的頻率差 Δf 越小，暫態越長。** FFT 視窗至少要 1/Δf：Δf = 10 MHz 是 100 ns，Δf = 1 MHz 是 1 µs；但時間步長要跟著 3.5 GHz 的載波（約 1 ps）。視窗加上等待穩定的時間，一次暫態就要上百萬步。
- **IM3 很小。** −20 dBm/tone 時 IM3 比基頻低 46 dB；−40 dBm 時低 86 dB。暫態的數值誤差（截斷誤差、內插、頻譜洩漏）很容易蓋過它。

HB 直接在頻域解穩態：未知數是每個節點在各個頻率（基頻、諧波、交互調變）上的相量，用 Newton 法一次求出。它不需要等穩定，也沒有視窗的問題，Δf 多小都一樣快。

---

## 2. 第一份 HB 網表

### 2.1 功率的定義

全章的「輸入功率」都是 **50 Ω 源的可用功率（available power）Pav**，和 ADS 的 `P_1Tone` 相同。訊號源是電壓源串 50 Ω：

```text
EMF 振幅（峰值）= sqrt(8 × 50 × Pav)
輸出功率 = |Vout|² / (2 × 50)        （Vout 是 HB 給的峰值相量）
轉換增益 = 20·log10(2·|Vout| / EMF)
```

例如 Pav = −50 dBm（1e-8 W）時 EMF 振幅 = 2 mV。

### 2.2 網表

`tools/rf_lab.py` 產生的雙音網表（`sim/hb/hb2_10.sim`，節錄）：

```text
include "lna_common.inc"

// 兩個串聯的正弦源，振幅都是 a（掃描時改這個參數）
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

`lna_common.inc` 與 `lna_body.inc` 直接沿用附錄 A（第 0 章的 LNA，BSIM4 4.8）。

### 2.3 三個要點

**(1) 先跑一個 1 階的 HB，再用它當起點。** 直接跑 5 階的 HB，Newton 法在第一步就發散（`xlna:d1` 出現 NaN），VACASK 會自動改用 source stepping（把訊號源從 0 慢慢加大），一個點要 17 步、35～49 秒。改成：

- `h0`：`nharm=1 immax=1` 的 HB，很容易收斂，`store="hs"` 把解存起來；
- `hb`：完整的 HB，`nodeset="hs"` 從 `h0` 的解出發；
- 掃描時每一步都 `nodeset="hs" store="hs"`，下一個功率點從上一個點的解出發（continuation）。

一個點變成 1～2 秒。注意：不能用 `op` 存的解當 `nodeset`（0.3.4 會當掉：`std::bad_variant_access`）。

**(2) 用 subckt 包住訊號源，才能掃兩個源的振幅。** `sweep` 只能改「元件的參數」（`instance=… parameter=…`）。頂層的 `parameters a=…` 不能掃（`parameter="a"` 會報 `instance name not given`，`variable="a"` 是 control 區的變數，會報 `variable not found`）。把兩個源放進 `subckt tones`，掃 `xsrc` 的 `a`，兩個源就一起變。

**(3) IM3 要收緊容差。** 預設容差下，−40 dBm 的 IM3 輸出電壓約 3×10⁻⁷ V，已經低於 Newton 的收斂門檻，結果差 1.4～1.7 dB。加上 `reltol=1e-7 vntol=1e-12 abstol=1e-15` 後，直接解和 continuation 的結果完全一致。

### 2.4 讀結果

HB 的輸出檔裡，`frequency` 是頻率向量（複數型別，取實部），每個節點是對應頻率的峰值相量。掃描時 raw 檔把所有點串在一起，要自己切開：

```python
r = rawread("hb.raw").get()
f = r["frequency"].real
n = len(f) // len(pavs)                    # 每個功率點的頻率數
v = r["out"].reshape(len(pavs), n)          # 每列一個功率點
```

---

## 3. 單音：增益壓縮與諧波（B1）

```bash
cd /mnt/d/cursor/openPDK/docs/vacask_rf_tutorial
source ~/.vacask_env
python3 tools/rf_lab.py setup      # 從附錄 A 複製 LNA，產生 BSIM4 4.8 版的 ngspice 模型卡
python3 tools/rf_lab.py hb1        # −40～+10 dBm，1 dB 一點，nharm=7
```

51 個功率點共 **1.4 秒**。

![單音 HB](img/b1_single_tone.png)

| 項目 | 結果 |
|---|---|
| 小訊號增益（−50 dBm） | 6.51507 dB；附錄 A 的 S21 是 6.51503 dB |
| 輸入 P1dB | −6.8 dBm |
| HD2、HD3 的斜率（低功率） | 2、3（相對基頻為 1、2），符合理論 |

### 3.1 暫態對照

`−10 dBm` 這一點用兩個模擬器的暫態 + FFT 檢查（3.5 GHz 一個週期 0.2857 ns，取最後 10 ns = 35 個週期，同調取樣）：

```bash
python3 tools/rf_lab.py tran vacask  1tone -10 0 160 1e-4
python3 tools/rf_lab.py tran ngspice 1tone -10 0 160 1e-4
```

| | 增益 (dB) | HD2 (dBc) | HD3 (dBc) | 時間 |
|---|---|---|---|---|
| HB | 6.0755 | −23.692 | −40.101 | 51 點共 1.4 s |
| VACASK 暫態 160 ns | 6.0748 | −23.692 | −40.116 | 17.0 s |
| ngspice 暫態 160 ns | 6.0745 | −23.691 | −40.114 | 24.6 s |

暫態的兩個陷阱：

- **要等夠久。** 40 ns 時輸出還在變，160 ns 時相鄰兩個視窗的差才小於 0.0001 dB。
- **reltol 要收緊。** `reltol=1e-3`（預設）時增益差 0.04 dB；`1e-4` 才夠。但不能套用 HB 的 `abstol=1e-15`，暫態會報 `Timestep too small`。

單音時暫態還算快，HB 的優勢主要在雙音。

---

## 4. 雙音：IM3 與 IIP3（B2）

兩個音放在 Δf 的整數倍上：3.500／3.510 GHz（Δf = 10 MHz）和 3.500／3.501 GHz（Δf = 1 MHz）。這樣 FFT 視窗 = 1/Δf 時剛好同調，不會洩漏。

```bash
python3 tools/rf_lab.py hb2 10     # −40～−5 dBm/tone，36 點
python3 tools/rf_lab.py hb2 1
python3 tools/rf_plots.py          # P1dB、IIP3、圖 b1、b2
```

![雙音 HB](img/b2_two_tone.png)

IIP3 的算法：只用 −40～−25 dBm 的點（IM3 高於數值底限，而且比 P1dB 低 15 dB 以上），每一點算 `Pin + (P_fund − P_IM3)/2`，再取平均。上下兩側的 IM3 分開列：

| Δf | IIP3（2f1−f2） | IIP3（2f2−f1） | IM3 斜率 | HB 時間（36 點） |
|---|---|---|---|---|
| 10 MHz | 3.32 dBm | 3.39 dBm | 3.006 | 24 s |
| 1 MHz | 3.35 dBm | 3.36 dBm | 3.006 | 70 s |

兩側的 IM3 不完全對稱（Δf = 10 MHz 時差 0.07 dB）。兩個 IM3 落在 3.49 GHz 和 3.52 GHz，LNA 在這兩個頻率的響應不同（記憶效應）；Δf 縮小到 1 MHz，兩側就幾乎一樣。

### 4.1 暫態對照與時間

−20 dBm/tone 這一點：

| Δf | 方法 | IM3 低側 | IM3 高側 | 時間 |
|---|---|---|---|---|
| 10 MHz | HB | −59.824 | −59.977 | 36 點共 24 s |
| | VACASK 暫態 300 ns，reltol 1e-4 | −59.825 | −59.954 | 26.6 s |
| | ngspice 暫態 300 ns，reltol 1e-4 | −59.825 | −59.976 | 34.6 s |
| 1 MHz | HB | −59.893 | −59.914 | 36 點共 70 s |
| | VACASK 暫態 2.2 µs，reltol 1e-4 | −59.787 | −59.780 | 351 s |
| | VACASK 暫態 2.2 µs，reltol 1e-5 | −59.892 | −59.914 | 541 s |
| | ngspice 暫態 2.2 µs，reltol 1e-4 | −59.896 | −59.918 | 551 s |

（單位 dBm；暫態取最後一個 1/Δf 視窗，並檢查和前一個視窗的差。）

重點：

- **三種方法的結果一致**（≤ 0.004 dB），證明 HB 的 IM3 是對的。
- **Δf = 1 MHz 時，暫態一個功率點要 9 分鐘；HB 一個點約 2 秒。** 要畫出圖 b2 那樣 36 點的曲線，暫態要 5 個半小時，HB 一分多鐘。
- **長時間的暫態要更緊的 reltol。** VACASK 的暫態在 300 ns 時 `reltol=1e-4` 就夠，2.2 µs 時誤差累積到 0.1 dB，要 `1e-5` 才對。HB 沒有這種累積誤差。

> **關於時間：** 所有模擬都是單核心。Δf = 1 MHz 的兩個暫態和 B3 執行時，同一台機器上有另一個批次工作在跑（12 核的 load 約 30），時間偏長，只能當作數量級參考。

---

## 5. HB 收斂：要幾階才夠（B3）

HB 只計算有限個頻率。兩個音時，頻率是 `k1·f1 + k2·f2` 的組合，用 `truncate` 決定保留哪些：

| 方式 | 保留的組合 |
|---|---|
| `diamond` | `|k1| + |k2| ≤ immax` |
| `box` | `|k1| ≤ nharm`、`|k2| ≤ nharm` |
| `hybrid`（預設） | diamond 加上各音自己的 `nharm` 次諧波 |

```bash
python3 tools/rf_lab.py b3          # → data/hb_b3.json
```

Δf = 10 MHz，低功率（−30 dBm/tone）與接近壓縮（−10 dBm/tone）各一點：

| 階數（nharm = immax） | 頻率數 | −30 dBm 的 IM3 低／高 | −10 dBm 的增益 | −10 dBm 的 IM3 低／高 |
|---|---|---|---|---|
| 3 | — | 不收斂 | 不收斂 | 不收斂 |
| 5 | 31 | −90.129／−90.276 | 5.0765 | −29.307／−29.450 |
| 7 | 57 | −90.129／−90.276 | 5.0824 | −29.331／−29.466 |
| 9 | 91 | −90.129／−90.276 | 5.0827 | −29.267／−29.449 |

- 低功率時 5 階和 9 階完全一樣；接近壓縮時差 < 0.07 dB。**5 階就夠**（本章的雙音掃描都用 5 階）。
- 3 階會失敗（`zero pivot @ node 'vcmrf'`），即使 1 階可以收斂。
- **三種 truncate 給出完全一樣的結果**，因為 0.3.4 的 `box` 仍會被 `immax` 限制（`immax` 預設等於 `nharm`），所以和 `diamond` 相同。文件沒有寫這一點。要真正的 box，要設 `immax = 2 × nharm`：`nharm=5 immax=10` 有 61 個頻率，−10 dBm 的 IM3 是 −29.304／−29.418，和 5 階 diamond 差 0.03 dB；`nharm=3 immax=6`（25 個頻率）就能收斂。

---

## 6. 安裝 openEMS（WSL Ubuntu）

openEMS 是開源的 FDTD（時域有限差分）電磁模擬器。預設用 CPU 多執行緒計算，新版另有 GPU 引擎（`--engine=gpu`）。Ubuntu 26.04 沒有 openEMS 套件，先從原始碼編譯 CPU 版：

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_rf_tutorial/tools/build_openems_wsl.sh
source ~/.openems_env
```

腳本做的事：

1. `apt-get install` 編譯需要的函式庫（`libtinyxml-dev`、`libhdf5-dev`、`libvtk9-dev`、`libboost-all-dev`、`libcgal-dev`、`cmake` 等）。官方的 `install_deps.sh` 只會印出指令，不會真的安裝。
2. 下載 openEMS-Project，執行 `update_openEMS.sh /opt/openEMS --disable-GUI --python`。
3. 建立 `/opt/openEMS/venv`，安裝 CSXCAD 與 openEMS 的 Python 綁定。
4. 寫 `~/.openems_env`（PATH、LD_LIBRARY_PATH、啟用 venv）。

確認：官方的 `MSL_NotchFilter` 範例（微帶線加一段開路殘段）跑 1 分 54 秒，S21 的陷波在 3.671 GHz（−52.9 dB）。用四分之一波長估算約 3.8 GHz，位置合理。

### 6.1 GPU 引擎（NVIDIA RTX 3080）

openEMS 的 GPU 引擎是用 HIP 寫的。在 NVIDIA 顯示卡上，以 `OPENEMS_HIP_AS_CUDA` 把 HIP 原始碼當成 CUDA 編譯，只需要 HIP 的標頭檔，不需要 AMD 的編譯器：

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_rf_tutorial/tools/build_openems_gpu_wsl.sh
/opt/openEMS/bin/openEMS --engine=gpu -v     # 印出 "enabled GPU engine"
```

腳本做的事：

1. 從 NVIDIA 的 WSL 套件庫安裝 **CUDA 13.2 工具包**（`cuda-toolkit-13-2`）。
   - **不要**在 WSL 裡裝 Linux 的 NVIDIA 驅動。驅動由 Windows 提供（`/usr/lib/wsl/lib/libcuda.so`）。
   - Ubuntu 自己的 `nvidia-cuda-toolkit` 會順便裝一份 `libcuda.so.1`，蓋掉 Windows 那份，所以也不用。
2. 從 AMD 官方的 `ROCm/rocm-systems` 只取 HIP 標頭檔，放到 `/opt/rocm/include`。CUDA 13 需要 ROCm 7.2 以上的標頭。
3. 只重新設定 openEMS 子專案（CSXCAD 沿用 CPU 版），加上 `-DOPENEMS_HIP_AS_CUDA=ON -DCMAKE_CUDA_ARCHITECTURES=86`（RTX 3080 是 sm_86），編譯後安裝到 `/opt/openEMS`。Python 綁定不用重裝。

Python 端只要在 `FDTD.Run(..., engine='gpu')` 加一個參數。同一個 `MSL_NotchFilter` 範例：

| 引擎 | 時間 | 陷波頻率 | 陷波深度 |
|---|---|---|---|
| CPU（4 執行緒） | 182.3 s | 3.6711 GHz | −52.909 dB |
| GPU（RTX 3080） | 4.2 s | 3.6711 GHz | −52.880 dB |

結果一致，快約 43 倍。下面的電感模擬全部用 GPU，速度約 5000 M cells/s（每秒更新的格點數）。顯示卡記憶體 10 GB，1265 萬格的細網格放得下。

---

## 7. 用 openEMS 模擬 LG 螺旋電感（B5）

LG 是第 0 章 LNA 的閘極電感：3.5 圈方形螺旋，線寬 10 µm、間距 2 µm、外徑 223.5 µm。解析模型（`projects/rx5g/spiral.py`）在 3.5 GHz 給 L = 5.02 nH、Q = 7.76。

### 7.1 幾何與疊層

![LG 的 openEMS 模型（俯視）](img/em_lg_geometry.png)

| 項目 | 設定 | 來源 |
|---|---|---|
| 金屬高度（µm，從矽表面算） | Metal3 3.53～4.08、Metal4 4.68～5.23、Via4 5.23～5.83、MetalTop 5.83～6.83 | PDK 的 Magic 技術檔 `gf180mcuD.tech` |
| 螺旋本體 | Metal4 + Via4 + MetalTop 當成**一整塊**導體（4.68～6.83 µm） | 同 `spiral.py` 的假設 |
| 導電率 | 讓片電阻等於 0.040 ∥ 0.090 Ω/sq（MetalTop 與 Metal4 並聯） | PDK 文件的片電阻 |
| 跨接線 | Metal3，0.090 Ω/sq | 同上 |
| 氧化層 | εr = 4.0，到 10 µm，上面是空氣 | 用 PDK 的面積電容反推（Metal4 對基板 7.602 aF/µm² → 4.02） |
| 矽基板 | εr = 11.9，σ = 10 S/m（約 10 Ω·cm），截到 200 µm，底面 PEC | 估計值 |
| 接地參考 | 螺旋外 15 µm 的 PEC 接地環（寬 15 µm，矽表面到 1 µm） | 模擬用的假設 |
| 埠 | 兩個 50 Ω 集總埠，從接地環垂直接到兩端的引線 | |

PDK 的 readthedocs 文件有片電阻和電容表，但**沒有金屬厚度**。高度從 PDK 安裝目錄裡的 Magic 技術檔（`libs.tech/magic/gf180mcuD.tech` 的 extract 區段）取得。

### 7.2 網格、萃取與執行

| 網格 | 邊緣格 | 內部最大格 | 格點數 | GPU 時間（兩個埠） |
|---|---|---|---|---|
| coarse | 0.5 µm | 2 µm | 345 萬 | 10.6 分 |
| fine | 0.25 µm | 1 µm | 1265 萬 | 59 分 |

每次模擬只激發一個埠，所以要跑兩次，再合併成 2 埠 S 參數（`data/em/lg_*.s2p`）。萃取和 `spiral.py` 用同一個定義（埠 2 接地）：

```text
L = −1 / (ω · Im Y11)
Q = −Im Y11 / Re Y11
```

```bash
source ~/.openems_env
bash tools/em/run_em.sh pdk_fine fine 200 pec gpu --stack pdk
```

低頻檢查：0.1 GHz 的 Re(−1/Y12) = 7.54 Ω，解析的直流電阻 7.11 Ω（差 6 %），導體的電阻設定沒有問題。

### 7.3 結果

![LG：openEMS vs 解析模型](img/em_lg_LQ.png)

3.5 GHz：

| 模型 | L (nH) | Q | SRF (GHz) |
|---|---|---|---|
| 解析（`spiral.py`） | 5.02 | 7.76 | 8.6 |
| openEMS coarse | 4.52 | 4.44 | 9.29 |
| openEMS fine | 4.52 | 4.47 | 9.33 |

- **L 低 10 %**，自振頻率（SRF）高 0.7 GHz。
- **Q 只有解析值的 58 %**。損耗不在金屬：openEMS 的串聯支路（ωLs／Rs，Ls = 3.64 nH、Rs = 7.5 Ω）Q 約 10.6。Q 掉下來，主要是**並聯支路**，也就是經過氧化層電容到矽基板、再到接地環的損耗。
- 這一支路取決於基板電阻率和接地環的位置，兩者都是估計值（見 7.4）。所以這是**兩種模型之間的差**，不是矽晶片的量測。

### 7.4 收斂與敏感度

| 改變的設定 | L (nH) | Q | SRF (GHz) | 判讀 |
|---|---|---|---|---|
| 基準：pdk 疊層、coarse | 4.516 | 4.44 | 9.29 | |
| 網格 coarse → fine | 4.523 | 4.47 | 9.33 | L 差 0.2 %、Q 差 0.7 %：網格已收斂 |
| 基板 200 → 100 µm（舊疊層） | 4.366（vs 4.445） | 4.76（vs 4.74） | 9.91（vs 9.84） | L 差 1.8 % |
| 底面 PEC → PML（舊疊層） | 4.457（vs 4.445） | 4.72 | 9.83 | 差 0.3 %：截斷方式沒有影響 |
| 加 1 µm 氮化矽保護層（εr 7，假設） | 4.529 | 4.42 | 9.17 | 只影響 SRF |
| 接地環移遠（ringfar） | 5.256 | 4.19 | 9.25 | **L 多 16 %** |
| 疊層 舊估計 → PDK | 4.445 → 4.516 | 4.74 → 4.44 | 9.84 → 9.29 | 高度改變有影響，PDK 疊層較準 |

（「舊疊層」是改用 PDK 高度之前的估計：Metal4 底在 5.2 µm、MetalTop 1.1 µm 厚。）

**接地環的位置影響最大**：在 openEMS 裡，「電感」是埠和接地參考之間整個迴路的電感。環越遠，迴路越大，L 越大。解析模型沒有這個量。實際的晶片要看 LG 周圍的 Metal1 接地面和它與基板的連接，下一節用 GDS 直接匯入。

### 7.5 從 GDS 匯入

`gds_lg_openems.py` 用 KLayout 的 Python 模組讀取晶片的 GDS（`docs/rx5g_v7_tutorial/gds/rx5g_top_v31.gds`）：

- 取 LG 的 IND_MK 框外加一圈，Metal1～MetalTop、Via1～Via4 全部匯入，按 Magic 的高度拉高。
- 和 LG 相連的引線在框外 14 µm 切斷；其他金屬保留，當成浮接金屬。
- 接地參考用版圖上真的 Metal1 接地面（距離電感 8 µm 的禁區），假設它由矽表面到頂部都是 PEC。
- Via 陣列合併成塊，導電率 9e6 S/m。座標對齊 0.5 µm。

![從 GDS 匯入的 LG](img/em_lg_gds_geometry.png)

**注意**：v3.1 的 GDS 用的是第 5 章最佳化後的 LG（4.5 圈、線寬 12 µm、外徑 209 µm），不是第 0 章 LNA 的 3.5 圈。所以它只拿來和**同一幾何**的解析模型比，不放進第 0 章的 LNA。

| 4.5 圈 LG，3.5 GHz | L (nH) | Q | SRF (GHz) |
|---|---|---|---|
| 解析（`spiral.py`） | 5.32 | 8.36 | 7.55 |
| openEMS（GDS 匯入，1043 萬格，32 分） | 4.24 | 4.41 | 9.53 |

第 5 章用解析模型把 Q 從 7.76 提高到 8.36。openEMS 看不到這個改善：3.5 圈 4.47，4.5 圈 4.41。原因同 7.3：解析模型的 Q 主要由金屬電阻決定，第 5 章正是改這一項；openEMS 的 Q 主要被基板損耗限制，加寬線寬對它幫助不大。

### 7.6 擬合 π 模型

`fit_pi.py` 用 2.5～4.5 GHz 的 Y 參數擬合和 `spiral.py` 同形式的 π 模型（串聯 Ls、Rs、Cs；兩端 Cox、Rsi、Csi 到基板）：

```bash
/opt/openEMS/venv/bin/python tools/em/fit_pi.py --run pdk_fine --write-main   # → sim/em/ind_lg_em.inc
```

| 擬合 | L 誤差（rms） | Q 誤差（rms／最大） | 擬合的 SRF |
|---|---|---|---|
| 3.5 圈，pdk_fine | 0.14 % | 3.6 %／6.1 % | 10.1 GHz（EM 9.33） |
| 4.5 圈，GDS | 0.24 % | 1.8 % | 10.4 GHz（EM 9.53） |

頻帶內誤差很小；但擬合出的 SRF 比 EM 高 0.8～0.9 GHz，**頻帶外的模型不準**。

---

## 8. 把 openEMS 的電感放回 LNA（B6）

只把第 0 章 LNA 的 LG 換成 `ind_lg_em.inc`（pdk_fine 擬合），其他電感保持解析模型，跑一樣的 S 參數、雜訊、單音與雙音 HB：

```bash
source ~/.vacask_env && python3 tools/b6_em_lna.py    # → data/b6/summary.json, img/b6_em_vs_analytic.png
```

![LNA：LG 解析模型 vs openEMS 擬合](img/b6_em_vs_analytic.png)

| 3.5 GHz | LG 解析 | LG openEMS | 差 |
|---|---|---|---|
| S21 (dB) | 6.52 | 5.45 | −1.07 |
| S11 (dB) | −14.51 | −12.63 | +1.88 |
| S11 最低點 | −18.3 dB @ 3.73 GHz | −21.3 dB @ 3.96 GHz | 往上移 0.23 GHz |
| S22 (dB) | −2.18 | −2.16 | 0.03 |
| NF (dB) | 2.71 | 3.62 | **+0.90** |
| 輸入 P1dB (dBm) | −6.79 | −5.94 | +0.85 |
| IIP3 (dBm，Δf = 10 MHz，低／高側) | 3.32／3.39 | 4.11／4.18 | +0.79 |
| HD2 @ −10 dBm (dBc) | −23.69 | −25.25 | −1.55 |
| HD3 @ −10 dBm (dBc) | −40.10 | −41.87 | −1.77 |

- **L 變小**，輸入匹配的諧振往上移，S11 最低點從 3.73 移到 3.96 GHz。
- **Q 變低**，LG 位於閘極前面，它的損耗電阻直接加到輸入雜訊，NF 多 0.9 dB，增益少 1.07 dB。
- 閘極上的訊號變小，所以 P1dB、IIP3 改善約 0.8 dB，幾乎等於增益的減少；換算到輸出，線性度沒有變好。
- HD2、HD3 的頻率是 7 和 10.5 GHz，接近或高於 SRF，π 模型在那裡不準（見 7.6），這兩行只能看趨勢。
- 兩次的 HB 時間相同（單音 51 點約 2.3 s、雙音 36 點約 11 s），π 模型不增加計算量。

結論：如果 openEMS 的結果比解析模型更接近矽晶片，第 0 章的 LNA 要重新調 LG 和匹配，NF 約差 0.9 dB。但兩者的差主要來自基板和接地參考的假設（7.4），要判斷哪一個對，需要晶片量測或代工廠的電感模型。

---

## 9. 常見坑整理

| 現象 | 原因 | 解法 |
|---|---|---|
| HB 第一步就 NaN，改用 source stepping，一點 30～50 秒 | 從零直接解高階 HB | 先跑 `nharm=1 immax=1` 的 HB `store=`，再 `nodeset=` 接續（第 2.3 節） |
| `std::bad_variant_access` 後當掉 | 用 `op` 存的解當 HB 的 `nodeset` | 改用 HB 存的解 |
| `instance name not given`／`variable not found` | `sweep` 不能掃頂層參數 | 把源包成 subckt，掃 `instance=… parameter=…` |
| 低功率的 IM3 差 1～2 dB | 預設容差高於 IM3 的電壓 | `reltol=1e-7 vntol=1e-12 abstol=1e-15` |
| 掃描的 raw 檔不知道怎麼切 | 所有點的頻率串在一起 | `reshape(點數, 頻率數)` |
| 暫態 `Timestep too small` | 暫態套用了 HB 的 `abstol` | 暫態只收緊 `reltol` |
| 暫態的 IM3 差 0.1 dB | 2 µs 以上的暫態誤差累積 | `reltol=1e-5`，並比較相鄰兩個視窗 |
| `truncate="box"` 和 `diamond` 結果一樣 | box 仍受 `immax` 限制 | `immax = 2 × nharm` |
| 3 階 HB 不收斂 | 頻譜太稀疏 | 用 5 階以上，或 `box` 加 `immax = 2 × nharm` |
| openEMS 的 `install_deps.sh` 跑完還是缺函式庫 | 它只印出 apt 指令 | 照印出的指令自己安裝 |
| CUDA 12.8 編譯失敗（`exception specification is incompatible`） | Ubuntu 26.04 的 glibc 2.43 `math.h` 和 CUDA 12.8 衝突 | 用 CUDA 13.2，配 ROCm 7.2 以上的 HIP 標頭 |
| WSL 裡 GPU 找不到或驅動錯亂 | 在 WSL 裝了 Linux 驅動或 Ubuntu 的 `nvidia-cuda-toolkit` | 只裝 NVIDIA WSL 套件庫的 `cuda-toolkit-*` |
| 在頂層 superbuild 加 `-D` 選項沒效果 | ExternalProject 不轉送選項 | 只重新設定 openEMS 子專案 |
| openEMS 的 L 隨模型大小改變 | L 是埠到接地參考整個迴路的電感 | 接地參考要和實際版圖一致（GDS 匯入） |
| GDS 裡的電感和電路圖的不一樣 | 晶片版本用的是第 5 章最佳化後的 LG | 匯入前先核對圈數、線寬、外徑 |

---

## 10. 重跑全部

```bash
H=/mnt/d/cursor/openPDK/docs/vacask_rf_tutorial
source ~/.vacask_env
cd $H
python3 tools/rf_lab.py setup
python3 tools/rf_lab.py hb1                                  # 約 2 秒
python3 tools/rf_lab.py hb2 10                               # 約 30 秒
python3 tools/rf_lab.py hb2 1                                # 約 1 分鐘
python3 tools/rf_lab.py b3                                   # 約 3 分鐘
python3 tools/rf_lab.py tran vacask  1tone -10 0  160 1e-4   # 約 20 秒
python3 tools/rf_lab.py tran ngspice 1tone -10 0  160 1e-4
python3 tools/rf_lab.py tran vacask  2tone -20 10 300 1e-4   # 約 30 秒
python3 tools/rf_lab.py tran ngspice 2tone -20 10 300 1e-4
python3 tools/rf_lab.py tran vacask  2tone -20 1 2200 1e-5   # 約 9 分鐘
python3 tools/rf_lab.py tran ngspice 2tone -20 1 2200 1e-4   # 約 9 分鐘
python3 tools/rf_plots.py

# openEMS（GPU）：每個約 10 分鐘，fine 約 1 小時
source ~/.openems_env
bash tools/em/run_em.sh pdk_coarse coarse 200 pec gpu --stack pdk
bash tools/em/run_em.sh pdk_fine   fine   200 pec gpu --stack pdk
for E in 1 2; do /opt/openEMS/venv/bin/python tools/em/gds_lg_openems.py run --name gds --exc $E; done   # GDS 匯入，約 32 分鐘
/opt/openEMS/venv/bin/python tools/em/gds_lg_openems.py combine --name gds
/opt/openEMS/venv/bin/python tools/em/fit_pi.py --run pdk_fine --write-main
/opt/openEMS/venv/bin/python tools/em/plot_em.py
source ~/.vacask_env
python3 tools/b6_em_lna.py                                   # 約 30 秒
```
