# 附錄 A：VACASK 與 Xyce——用第 0 章的數據驗證另外兩個開源模擬器

第 0 章用 ngspice 模擬 RX-5G 的 LNA，再和商用的 ADS 對照，證明開源工具的結果可信。這個附錄再加入兩個開源模擬器：

- **VACASK**：斯洛維尼亞盧比安納大學開發的新模擬器，元件模型全部是 Verilog-A，內建諧波平衡（HB）、HBAC 與 PSS（含振盪器）；0.3.4 版還沒有週期雜訊分析（PNOISE）。
- **Xyce**：美國 Sandia 國家實驗室開發的平行化 SPICE 模擬器。

兩者都用第 0 章的同一顆電晶體和同一顆 LNA，和 ngspice、ADS 的數值逐項比對，最後再比較速度。

這一章的重點是**怎麼把模擬環境建對**。電晶體和 LNA 的設計參數在第 0 章已經說明過，這裡不重複。

| 比對項目 | ngspice（PDK 原樣） | ADS | VACASK | Xyce |
|---|---|---|---|---|
| M1 汲極電流 | 3.562777 mA | 3.562779 mA | 3.565500 mA（+0.076 %） | 3.565501 mA（+0.076 %） |
| LNA S21（3.5 GHz） | 6.5134 dB | 6.5134 dB | 6.5150 dB | 6.5032 dB |
| LNA NF（3.5 GHz） | 2.345 dB | 2.391 dB | 2.713 dB | 2.715 dB |
| 和「BSIM4 4.8 版 ngspice」比 | — | — | Id 差 < 10⁻⁵ %、S 參數差 < 10⁻⁶ dB | Id 差 4×10⁻⁵ %、S 參數全頻段差 ≤ 0.022 dB |

表中 VACASK 偏差的來源，**不是 VACASK 算錯**：

- GF180 的模型卡寫的是 `version = 4.5`。ngspice 和 ADS 會照這個版本，執行 BSIM4 4.5 的程式碼。
- VACASK 只有 BSIM4 4.8。
- 把 ngspice 也強制改成 4.8 之後，兩者一致到小數點後六位。

這是本附錄最重要的一課：**比對模擬器之前，先確認兩邊用的是同一個版本的元件模型。**

> **本章的分工**（作者用 Claude Code 完成，作者本人只做審閱）：Opus 5.5 負責安裝、除錯、比對與撰寫。

---

## 0. 開始之前

### 0.1 環境

全部在 WSL 的 Ubuntu 裡完成，和第 1～7 章相同。本附錄實測的環境：

| 項目 | 版本 |
|---|---|
| Ubuntu（WSL2） | 26.04 LTS，12 核 |
| ngspice | 45.2（apt） |
| VACASK | 0.3.4（官方 Linux 預編譯版） |
| Xyce | 7.10（從 Sandia 原始碼編譯，序列版） |
| ADS | 2025（第 0 章存下的結果，本機沒有重跑） |

為什麼不裝在 Windows：VACASK 也有 Windows 版，但它的 Verilog-A 編譯器在 Windows 上需要 Visual Studio 的連結器，而且會碰到 VC++ runtime 版本問題（第 11 節有紀錄）。在 Ubuntu 上這些問題都不存在。

### 0.2 本附錄的檔案

| 路徑 | 內容 |
|---|---|
| `tools/setup_vacask_wsl.sh` | 安裝 VACASK、轉換 GF180 模型、建立環境檔 |
| `tools/build_xyce_wsl.sh` | 從原始碼編譯 Trilinos 與 Xyce |
| `tools/make_sims.py` | 從第 0 章的資料產生 VACASK 與 ngspice 網表 |
| `tools/make_xyce.py` | 產生 Xyce 網表，並修補 PDK 的 Xyce 模型卡（`nf`、`fox_sub`） |
| `tools/run_all.sh` | 跑全部模擬並比對 |
| `tools/compare.py` | 讀四個模擬器的輸出，產生 `data/results.json` 與圖 |
| `tools/make_bench.py`、`tools/bench.sh`、`tools/bench_plot.py` | 速度比較 |
| `sim/device/`、`sim/lna/`、`sim/ngspice/`、`sim/xyce/` | 網表與模擬結果 |

---

## 1. 兩個模擬器各有什麼特色

| | VACASK | Xyce |
|---|---|---|
| 開發者 | 盧比安納大學 EDA Lab（Árpád Bűrmen） | Sandia 國家實驗室 |
| 授權 | AGPL-3.0 | GPL-3.0 |
| 元件模型 | 全部是 Verilog-A，用 OpenVAF 編譯成 OSDI 動態庫 | 內建 C++ 模型，也可以接 Verilog-A |
| 網表語法 | 類似 Spectre 的自有格式 | SPICE（接近 PSpice／HSPICE） |
| RF 分析 | `acsp`（S 參數）、`noise`、**HB**、**HBAC**、**PSS**（含振盪器）；0.3.4 版沒有 PNOISE | `.LIN`（S 參數）、`.NOISE`、**HB** |
| 參數掃描 | 任何分析都能多層巢狀掃描，不必重新讀網表 | `.STEP`、`.SAMPLING` |
| 平行化 | OpenMP（元件計算） | MPI（大電路） |
| 成熟度 | 新（0.3 版），文件還在補 | 成熟，文件完整 |

和第 0 章一樣，本附錄只用小訊號分析（工作點、S 參數、雜訊）比對精度，因為這三種分析每個模擬器都有，可以逐項對照。

---

## 2. 安裝 VACASK（WSL）

### 2.1 一行完成

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_tutorial/tools/setup_vacask_wsl.sh
source ~/.vacask_env
```

腳本做了五件事，下面逐一說明。如果你想自己一步一步做，照 2.2～2.5 節打指令即可。

### 2.2 系統函式庫

VACASK 的 Linux 版是在 Debian 上編譯的，執行時需要 KLU（稀疏矩陣解算器）和 OpenBLAS：

```bash
apt-get install -y libklu2 libopenblas0 python3-numpy python3-matplotlib
```

沒裝的話，執行 `vacask` 會出現：

```text
vacask: error while loading shared libraries: libklu.so.2: cannot open shared object file
```

用 `ldd` 可以一次看出還缺哪些函式庫：

```bash
ldd /opt/vacask/vacask_0.3.4_linux-x86_64/bin/vacask | grep "not found"
```

### 2.3 下載與解壓

官方發佈頁是 <https://codeberg.org/arpadbuermen/VACASK/releases>。本附錄用 0.3.4 版：

```bash
cd /root/dl
curl -LO https://codeberg.org/arpadbuermen/VACASK/releases/download/_0.3.4/vacask_0.3.4_linux-x86_64.tar.gz
sha256sum vacask_0.3.4_linux-x86_64.tar.gz      # 780949fc...c44027
mkdir -p /opt/vacask && tar -xzf vacask_0.3.4_linux-x86_64.tar.gz -C /opt/vacask
```

解壓後的結構：

| 路徑 | 內容 |
|---|---|
| `bin/vacask` | 模擬器 |
| `bin/openvaf-r` | Verilog-A 編譯器（OpenVAF-Reloaded） |
| `lib/vacask/mod/` | 預先編好的元件（`resistor.osdi`、`spice/bsim4v8.osdi` 等） |
| `lib/vacask/python/` | Python 工具：`rawfile.py`（讀結果）、`ng2vc.py`（ngspice 網表轉換）、`gf180tovc.py`（PDK 轉換） |
| `share/doc/` | 說明文件與範例（`demo/gf180mcu`、`demo/sp` 等） |

在 Linux 上，OpenVAF 直接使用系統的 `ld` 連結，不需要另外安裝編譯器。

### 2.4 環境檔

腳本會建立兩個檔案：

`~/.vacask_env`：每次開新的終端機，先 `source` 它。

```bash
export PATH=/opt/vacask/vacask_0.3.4_linux-x86_64/bin:$PATH
export PDK_ROOT=/root/vacask_pdk
export PDK=gf180mcuD
export PYTHONPATH=/opt/vacask/vacask_0.3.4_linux-x86_64/lib/vacask/python:$PYTHONPATH
```

`~/.vacaskrc.toml`：告訴 VACASK 到哪裡找轉換後的 PDK 模型。

```toml
[Paths]
include_path_prefix = [ "$(PDK_ROOT)/$(PDK)/libs.tech/vacask/models" ]
```

VACASK 會依序讀取家目錄和目前資料夾的 `.vacaskrc.toml`。放在家目錄，任何資料夾的網表都能直接 `include "mos_tt.lib"`。

### 2.5 確認

```bash
vacask -dp
```

應該看到模擬器、OpenVAF 和 Python 路徑，例如：

```text
Simulator binary:   /opt/vacask/vacask_0.3.4_linux-x86_64/bin/vacask
OpenVAF-Reloaded compiler: /opt/vacask/vacask_0.3.4_linux-x86_64/bin/openvaf-r
Python path addition: /opt/vacask/vacask_0.3.4_linux-x86_64/lib/vacask/python
```

---

## 3. 把 GF180 的 ngspice 模型轉給 VACASK

VACASK 不能直接讀 ngspice 的模型卡，要先用它附的 `gf180tovc` 轉換。為了和第 0 章完全一致，轉換的來源用第 0 章同一份模型卡（`pdk/Chipathon2025/models_updated_2025.07.19/ngspice/`）。

### 3.1 轉換

轉換器預期的資料夾結構是 `$PDK_ROOT/$PDK/libs.tech/ngspice/`，所以先把模型卡複製過去：

```bash
mkdir -p $PDK_ROOT/$PDK/libs.tech/ngspice
cp /mnt/d/cursor/openPDK/pdk/Chipathon2025/models_updated_2025.07.19/ngspice/*.ngspice $PDK_ROOT/$PDK/libs.tech/ngspice/
cd $PDK_ROOT/$PDK/libs.tech/ngspice
python3 -m gf180tovc
```

大約 10 秒。結果在 `$PDK_ROOT/$PDK/libs.tech/vacask/models/`，一個製程角一個檔：

| 檔案 | 內容 |
|---|---|
| `gf180_vacask_common.lib` | 載入 OSDI 元件（BSIM4、電阻、電容、二極體）與預設 model |
| `design.lib` | 全域參數（統計開關、MIM 角落等） |
| `mos_tt.lib`、`mos_ff.lib` … | MOSFET，含 16 個尺寸 bin |
| `mimcap_tt.lib`、`res_tt.lib` … | MIM 電容、電阻 |

轉換器把 ngspice 的 `level = 54`（BSIM4）一律對應到 VACASK 的 `sp_bsim4v8`，也就是 **BSIM4 4.8**。第 6 節會說明這件事的影響。

### 3.2 兩個必須手動修的地方

轉換後直接用 PDK 的電阻（例如 `ppolyf_u_1k`），會出現：

```text
Parameter 'r_length' not found.
  xrbg (vb g1l gnd) ppolyf_u_1k  r_length=9.830u r_width=1.000u
```

**原因一：預設值引用了不存在的變數。**

ngspice 的子電路寫成 `.subckt ppolyf_u_1k 1 2 3 r_length=l r_width=w`。實例有給 `r_length` 時，ngspice 不會去算預設值 `l`。VACASK 則會計算每一個預設值；`l` 不存在，這個參數就沒有被建立，結果實例給的 `r_length` 反而變成「找不到」。

修法：把這類預設值改成具體數字。

```bash
sed -i -E 's/^parameters ([rc]_(length|width))=[lw]$/parameters \1=1e-6/' $PDK_ROOT/$PDK/libs.tech/vacask/models/*.lib
```

**原因二：溫度變數的名稱不同。**

修完第一個問題後，接著會看到：

```text
Variable or constant 'temper' not defined.
```

ngspice 的電路溫度變數叫 `temper`，VACASK 叫 `$temp`，轉換器沒有替換。

```bash
sed -i -E 's/\btemper\b/$temp/g' $PDK_ROOT/$PDK/libs.tech/vacask/models/*.lib
```

`setup_vacask_wsl.sh` 已經包含這兩行修補。MOSFET 不受影響，只有電阻和 MIM 電容需要。

---

## 4. 第一份 VACASK 網表：單顆電晶體

第 0 章的測試 T10 是把 LNA 裡的 M1 單獨拿出來，用理想 bias tee（1 H／1 F）偏壓在 LNA 的工作點，量 3-port S 參數。`tools/make_sims.py` 產生的 VACASK 版本（`sim/device/dev_M1.sim`）如下：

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

和 ngspice 不一樣的地方：

| 項目 | ngspice | VACASK |
|---|---|---|
| 元件寫法 | `Xm d g s 0 nfet_03v3 w=...` | `xm (d g s 0) nfet_03v3 w=...`（節點加括號） |
| 元件類型 | 第一個字母決定（R、C、L、M、X） | `model` 敘述決定；第一個字母沒有意義 |
| 模型載入 | `.lib file section` | `load "xxx.osdi"`、`include "xxx.lib"` |
| 控制區 | `.control … .endc` | `control … endc` |
| S 參數的埠 | `V1 pg 0 dc 0 ac 1 portnum 1 z0 50` | 電壓源 + 串聯電阻，在 `acsp` 的 `ports` 列出 |
| 掃描 | `.dc` 或 `alter` 迴圈 | `sweep` 包住任何一個 `analysis` |
| 輸出 | `wrdata` 文字檔 | 每個 analysis 一個 SPICE raw 檔（`op1.raw`、`sp1.raw`） |

執行與讀取結果：

```bash
cd /mnt/d/cursor/openPDK/docs/vacask_tutorial/sim/device
vacask dev_M1.sim
python3 -c "from rawfile import rawread; p=rawread('sp1.raw').get(); print(p['s(2,1)'][340])"
```

第一次執行時，VACASK 會用 OpenVAF 把 PDK 裡的行為式電阻編譯成 `dev_M1.sim__behavioral.osdi`，約 0.6 秒；之後重跑會直接使用快取。

> **坑：opvar 的 `gm` 不能直接比。** VACASK 的 BSIM4 輸出變數 `id` 是**每一個 m 單位**的電流（M1 的 m=2，所以要乘 2）；`gm` 的定義也和 ngspice 不同，M1 讀到 4.69 mS，實際應該是 21.5 mS。本附錄的 gm、gds 一律用 ±0.5 mV 的中央差分計算（上面網表的兩個 `sweep`），不使用 opvar。

---

## 5. 單顆電晶體的比對（第 0 章 T10）

「ng 4.5」是 PDK 原樣的 ngspice，「ng 4.8」是把模型卡改成 BSIM4 4.8 的 ngspice（第 6 節）。gm、gds 都是 ±0.5 mV 中央差分。

**M1**（m=2）

| 模擬器 | Id（mA） | gm（mS） | gds（mS） | Id 差 vs ng 4.5 | Id 差 vs ng 4.8 | S3P 差 vs ng 4.5（dB／°） |
|---|---|---|---|---|---|---|
| ngspice（4.5） | 3.562777 | 21.5112 | 0.93757 | — | −0.0764 % | — |
| ADS | 3.562779 | 21.5113 | 0.93757 | +0.0001 % | −0.0763 % | 0.00005／0.0003 |
| ngspice（4.8） | 3.565499 | 21.5219 | 0.93829 | +0.0764 % | — | 0.017／0.10 |
| VACASK | 3.565500 | 21.5152 | 0.93835 | +0.0764 % | **+2×10⁻⁶ %** | 0.017／0.14 |
| Xyce | 3.565501 | 21.5219 | 0.93835 | +0.0765 % | **+4×10⁻⁵ %** | 0.018／0.30 |

**M2**（m=1）

| 模擬器 | Id（mA） | gm（mS） | gds（mS） | Id 差 vs ng 4.5 | Id 差 vs ng 4.8 | S3P 差 vs ng 4.5（dB／°） |
|---|---|---|---|---|---|---|
| ngspice（4.5） | 3.562776 | 14.0168 | 0.65251 | — | −0.0596 % | — |
| ADS | 3.562780 | 14.0168 | 0.65251 | +0.0001 % | −0.0595 % | 0.00005／0.0009 |
| ngspice（4.8） | 3.564902 | 14.0212 | 0.65290 | +0.0597 % | — | 0.014／0.02 |
| VACASK | 3.564902 | 14.0190 | 0.65291 | +0.0597 % | **< 10⁻⁶ %** | 0.021／0.07 |
| Xyce | 3.564904 | 14.0212 | 0.65291 | +0.0597 % | **+4×10⁻⁵ %** | 0.025／0.28 |

![M1 的 S21 差異](img/a3_device_s21_delta.png)

VACASK 的 Id 和 ngspice（4.8）一致到 10⁻⁶ %，但 gm 差了 0.03 %。原因是**收斂容差**：差分的三個點只差 ±0.5 mV，0.03 % 的 gm 差只相當於約 7 nA（2 ppm）的電流差，落在 VACASK 預設的 Newton 收斂容差裡。在網表加上 `options reltol=1e-9 abstol=1e-15 vntol=1e-12` 重跑，VACASK 的 gm 變成 21.52184 mS、gds 0.938287 mS，和 ngspice（4.8）一致到六位數。用差分算小訊號參數時，記得收緊容差。

S3P 欄位是 0.1～10 GHz、九個 S 參數中最大的 |Δ dB|。

VACASK 和 ngspice 差了 0.076 %，ADS 卻只差 0.0001 %。下一節說明原因。

---

## 6. 關鍵發現：BSIM4 的版本

GF180 的模型卡在每一個 bin 都寫著 `version = 4.5`：

```bash
grep -o -iE "version *= *[0-9.]+" sm141064.ngspice | sort | uniq -c
#    194 version = 4.5
#      4 version = 4.6
```

這三個模擬器處理這個參數的方式不同：

| 模擬器 | `version = 4.5` 的效果 |
|---|---|
| ngspice | 依版本選程式碼：4.5 → BSIM4v5，4.8 → BSIM4（目前版） |
| ADS | 也依 `version` 選擇，所以和 ngspice 一致 |
| VACASK | 只有 Verilog-A 的 BSIM4 4.8，轉換器把所有版本都對應到它 |

驗證方法：複製一份模型卡，把 `version = 4.5` 改成 `4.8`，讓 ngspice 重跑（`make_sims.py` 產生的 `sim/ngspice/v48/`）。結果：

| | M1 Id | 和 VACASK 差 |
|---|---|---|
| ngspice，PDK 原樣（4.5） | 3.562777 mA | −0.076 % |
| ngspice，改成 4.8 | 3.565499 mA | **< 10⁻⁵ %** |
| VACASK（4.8） | 3.565500 mA | — |

改成 4.8 後，VACASK 和 ngspice 的差距從 0.076 % 降到 10⁻⁵ % 以下。所以 VACASK 的計算本身是對的，差異完全來自模型版本。

> **坑：ngspice-45 的 BSIM4 4.8 不接受 `mulu0`。** PDK 的 `nfet_03v3` 子電路傳了 `mulu0='1-mis_k*sw_stat_mismatch'` 給電晶體。ngspice-41 可以接受，ngspice-45.2 的 4.8 版會報 `unknown parameter (mulu0)`。關掉 mismatch 時這個值就是 1，所以 4.8 版的模型卡複本直接把它拿掉。

---

## 7. 整顆 LNA

### 7.1 用 ng2vc 轉換網表

LNA 的電路（螺旋電感模型、LNA、偏壓電路）來自第 0 章的 `t4_lna.cir`。`make_sims.py` 只取出電路部分，存成 `sim/lna/lna_body.cir`，不含模型和信號源，再用 VACASK 附的轉換器轉換：

```bash
cd sim/lna
python3 -m ng2vc -dr 0 lna_body.cir lna_body.inc
```

`-dr 0` 表示不要展開 `.include`，因為 PDK 模型已經在第 3 節轉換好了。

> **坑：ng2vc 0.3.4 會把沒有 model 的 C、L 轉錯。** ngspice 的 `Ccinbp n1 gnd 2.55e-14` 被轉成 `ccinbp (n1 gnd) defmod_c 2.5500e-14=1`，VACASK 讀不懂。用一行 sed 改成 `c=`、`l=`：
>
> ```bash
> sed -i -E 's/(defmod_c) +([0-9.eE+-]+)=1/\1 c=\2/; s/(defmod_l) +([0-9.eE+-]+)=1/\1 l=\2/' lna_body.inc
> ```

轉換器不會產生 `defmod_r`、`defmod_c`、`defmod_l` 的定義，要在測試平台裡補上。`sim/lna/lna_common.inc`：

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

S 參數（`lna_sp.sim`）和雜訊（`lna_noise.sim`）各只多幾行：

```text
// lna_sp.sim
vp1 (a1 0) v dc=0
rp1 (a1 rfin) defmod_r r=50
vp2 (a2 0) v dc=0
rp2 (a2 out) defmod_r r=50
  analysis sp1 acsp ports=["vp1","rp1","vp2","rp2"] from=2.5e9 to=4.5e9 mode="lin" points=200

// lna_noise.sim：負載用 noisy=0 排除，和第 0 章相同
vs (src 0) v dc=0 mag=1
rs (src rfin) defmod_r r=50
rl (out 0) defmod_r r=50 noisy=0
  analysis noise1 noise out="out" in="vs" from=2.5e9 to=4.5e9 mode="lin" points=200
```

VACASK 的 `noise` 分析會輸出 `onoise`（輸出雜訊 PSD）和 `gain`（從輸入源到輸出的功率增益）。輸入等效雜訊是 `onoise / gain`，NF 的算法和第 0 章 `ng_noise.py` 相同：

```text
F = 1 + (vin² − 4kT·Rs) / (4kT0·Rs),   T = 300.15 K, T0 = 290 K   (vin² = onoise / gain)
```

### 7.2 S 參數

![LNA S 參數](img/a1_lna_sparam.png)

3.5 GHz 的值（dB），以及 2.5～4.5 GHz 全頻段和 ngspice（4.8）的最大差距：

| 模擬器 | S11 | S21 | S12 | S22 | 全頻段最大差 vs ng 4.8 |
|---|---|---|---|---|---|
| ngspice（4.5） | −14.5057 | 6.5134 | −44.9490 | −2.1811 | 0.0028 dB |
| ADS | −14.5057 | 6.5134 | −44.9489 | −2.1811 | 0.0026 dB |
| ngspice（4.8） | −14.5061 | 6.5150 | −44.9471 | −2.1811 | — |
| VACASK | −14.5061 | 6.5150 | −44.9471 | −2.1811 | **2×10⁻⁷ dB** |
| Xyce | −14.5065 | 6.5032 | −44.9590 | −2.1771 | 0.022 dB |

VACASK 和 ngspice（4.8）的 S 參數一致到 10⁻⁷ dB，等於數值上完全相同。

LNA 裡的電流是由偏壓電流鏡決定的，所以模型版本對工作點的影響，比單顆電晶體（固定電壓偏壓）小很多：M1 電流只差 0.004 %，S 參數全頻段差距不超過 0.003 dB。

### 7.3 雜訊指數

![LNA NF](img/a2_lna_nf.png)

| 模擬器 | NF（3.5 GHz） | 全頻段最大差 vs ng 4.5 | 全頻段最大差 vs ng 4.8 |
|---|---|---|---|
| ngspice（4.5） | 2.345 dB | — | 0.55 dB |
| ADS | 2.391 dB | 0.063 dB | 0.49 dB |
| ngspice（4.8） | 2.671 dB | 0.55 dB | — |
| VACASK | 2.713 dB | 0.61 dB | 0.055 dB |
| Xyce | 2.715 dB | 0.61 dB | 0.059 dB |

ADS 和 ngspice 的 0.05 dB 差距在第 0 章的比對（T12）就存在，當時的判定基準是 ≤ 0.063 dB，這裡不再追究。VACASK 和 Xyce 的 NF 彼此只差 0.002 dB，但都比 ngspice（4.8）高約 0.04 dB，原因見下面的雜訊分解。

VACASK 的 NF 比 ngspice 高 0.37 dB。為了找出原因，`lna_nzc.sim` 在 3.5 GHz 輸出每一個元件對輸出雜訊的貢獻（`save full`），ngspice 則用 `.noise ... 1`（`pts_per_summary`）輸出同樣的資料：

![雜訊分解](img/a4_noise_breakdown.png)

逐項對照的結果：

- **源阻 Rs、電感串聯電阻、閘極電阻**：三者完全相同。這表示電路、增益、溫度都一致。
- **M1、M2 的通道熱雜訊**：VACASK 比 ngspice（4.5）高 38～54 %，但和 ngspice（4.8）**完全相同**。PDK 的 `tnoimod = 0`，這個熱雜訊模型在 BSIM4 4.5 和 4.8 的算法不同。
- **ppolyf 電阻本體（RBG）**：VACASK 多了 1.6×10⁻²⁰ V²/Hz。ngspice 的 ppolyf 本體是 B-source 行為式電阻，**不產生雜訊**；VACASK 把它轉成會產生熱雜訊的 Verilog-A 電阻。物理上 VACASK 的做法比較合理。

所以 NF 的 0.37 dB 裡：

| 來源 | NF 差 |
|---|---|
| BSIM4 4.5 → 4.8 的通道熱雜訊 | +0.33 dB |
| ppolyf 本體雜訊 | +0.04 dB |

> 這個結果也提醒：第 0 章用 ngspice 算出的 NF 2.35 dB，**是 BSIM4 4.5 熱雜訊模型下的值**。哪一個版本比較接近矽晶片，要靠量測才能判斷，模擬器之間的比對回答不了這個問題。

---

## 8. Xyce

### 8.1 從原始碼編譯

Sandia 沒有提供 Ubuntu 的預編譯版，要自己編譯。Xyce 依賴 Trilinos（Sandia 的數值函式庫），兩個都從 GitHub 下載原始碼：

```bash
bash /mnt/d/cursor/openPDK/docs/vacask_tutorial/tools/build_xyce_wsl.sh
/opt/xyce/bin/Xyce -v        # Xyce Release 7.10.0-opensource
```

腳本的步驟：

1. `apt-get install` 編譯工具與 SuiteSparse、FFTW、BLAS／LAPACK。
2. 下載 Xyce 7.10.0 與 Trilinos 14.4.0。
3. 用 Xyce 附的設定檔 `cmake/trilinos/trilinos-base.cmake` 編譯 Trilinos，裝到 `/opt/xyce/trilinos`。
4. 編譯 Xyce，裝到 `/opt/xyce`。

本附錄編的是**序列版**（不用 MPI），12 核約一小時，大部分時間花在 Trilinos。

> **坑：GCC 15 編不過 Trilinos 14.4。** Ubuntu 26.04 的 GCC 15 把 `-Wtemplate-body` 當成錯誤，Trilinos 裡的 kokkos-kernels 有一個沒用到的樣板會觸發它。在 Trilinos 的 cmake 加上 `-D CMAKE_CXX_FLAGS="-Wno-template-body"` 即可（腳本已包含）。

### 8.2 模型卡：用 PDK 官方的 Xyce 版

Xyce 的語法接近 PSpice，不能直接讀 ngspice 的模型卡。open_pdks 的 GF180 有附 Xyce 版模型卡（`libs.tech/xyce/`），用 ciel（open_pdks 的版本管理工具）取得：

```bash
pip install ciel
ciel enable --pdk-family gf180mcu 7b70722e33c03fcb5dabcf4d479fb0822d9251c9
ls ~/.ciel/gf180mcuD/libs.tech/xyce/      # design.xyce、sm141064.xyce …
```

這個版本的 ngspice 模型卡和第 0 章用的 Chipathon 模型卡逐行相同（只差換行字元），所以 Xyce 和其他模擬器用的是同一套參數。

### 8.3 官方 Xyce 模型卡的兩個問題

**問題一：`nf` 沒有傳給電晶體。** `nfet_03v3` 子電路宣告了 `NF=1` 參數，但內部的 `M0` 只傳了 `M={m}`，沒有傳 `NF={nf}`：

```text
.SUBCKT nfet_03v3 d g s b
+ PARAMS: W=1e-5 L=2.8e-7 AS=0 AD=0 ... NF=1
M0 d g s b nfet_03v3
+ AD={ad} AS={as} L={l} NRD={nrd} NRS={nrs} PD={pd} PS={ps} W={w} M={m}
```

M1、M2 都是 nf=10，少了 NF，BSIM4 會把它當成一根 100 µm 寬的手指，閘極電阻與擴散區的寄生都算錯。用原樣模型卡跑 T10，M1 的 S 參數和 ngspice 差 0.12 dB，M2 差 0.14 dB。`make_xyce.py` 把模型卡複製到 `sim/xyce/pdk_nf/`，在 6 個 MOSFET 的 `M={m}` 後面補上 ` NF={nf}`。

**問題二：多晶矽電阻沒有基板電容。** ngspice 版的 `ppolyf_u_1k` 兩端各接一個 `fox_sub` 電容到基板，模型是 `.model fox_sub c cox=8.85e-05`。Xyce 版只寫了 `.MODEL fox_sub C LEVEL=1`，沒有給面積電容，所以電容是 0。單獨模擬 RBG（9.83 µm）就看得出來：3.5 GHz 時 ngspice 的 S21 有 −j8.9×10⁻⁶ 的虛部，Xyce 是純實數。

RBG 接在 LNA 輸入匹配的諧振節點上（第 0 章和 ADS 比對時的殘差分析 T5-b 發現，它 0.43 fF 的氧化層電容就會讓 S11 差 0.05 dB），所以這個差異會出現在 S11。`make_xyce.py` 同樣把它補成 `.MODEL fox_sub C LEVEL=1 CJ=8.85e-5`，LNA 的 S11 全頻段最大差從 0.065 dB 降到 0.013 dB。

> 這兩個都是模型卡的轉換問題，不是 Xyce 本身的問題。用 PDK 附的「其他模擬器版本」模型卡之前，先挑一兩個元件和 ngspice 單獨比對。

### 8.4 網表寫法

`make_xyce.py` 從第 0 章的 LNA 網表產生 Xyce 版。和 ngspice 不同的地方：

| 項目 | ngspice | Xyce |
|---|---|---|
| 子電路參數 | `Xm d g s 0 nfet_03v3 w=100u ...` | `Xm d g s 0 nfet_03v3 PARAMS: w=100u ...` |
| S 參數的埠 | `V1 rfin 0 dc 0 ac 1 portnum 1 z0 50` | `P1 rfin 0 port=1 z0=50` |
| S 參數分析 | `sp lin 201 2.5e9 4.5e9 0` | `.AC LIN 201 2.5e9 4.5e9` + `.LIN sparcalc=1 format=touchstone2` |
| S 參數輸出 | 記憶體向量 | `<網表名>.s2p`（Touchstone 2.0） |
| 雜訊 | `.noise v(out) vs lin 201 ...` | `.NOISE V(out) Vs LIN 201 ...` + `.PRINT NOISE INOISE ONOISE` |
| 無雜訊負載 | `RL out 0 50 noisy=0` | `GRL out 0 out 0 0.02`（壓控電流源，不產生雜訊） |
| 掃描 | `alter` 迴圈 | `.STEP Vdd 1.5 2.1 0.01` |

讀 Xyce 輸出要注意兩件事：

- Touchstone 2.0 檔有 `[Version]`、`[Number of Ports]` 等關鍵字行，要先跳過；`[Two-Port Data Order] 12_21` 表示資料是 S11、S12、S21、S22 的順序（列優先），和 Touchstone 1.0 的 2-port 慣例（S11、S21、S12、S22）不同。
- `.NOISE.prn` 的 `INOISE` 已經是 V²/Hz（功率譜密度），不要再平方。

### 8.5 結果

Xyce 的 BSIM4（`level=14`）也是 4.8 版，所以要和 ngspice（4.8）比：

| 項目 | Xyce vs ngspice（4.8） |
|---|---|
| M1、M2 的 Id | 4×10⁻⁵ % |
| M1、M2 的 gm | < 10⁻⁴ % |
| M1 的 gds | 0.007 %；加 `.OPTIONS NONLIN DELTAXTOL=1e-12 RHSTOL=1e-15` 後 0.0003 %（和第 5 節 VACASK 的情況相同） |
| 單顆電晶體 S3P（0.1～10 GHz） | 0.015 dB／0.30° |
| LNA S 參數（2.5～4.5 GHz） | ≤ 0.022 dB |
| LNA NF | 0.059 dB（和 VACASK 只差 0.002 dB） |

直流完全一致；高頻還有一點差距，在單顆電晶體的圖上可以看到，Xyce 的 S21 差距隨頻率增加，10 GHz 時約 0.01 dB。直流一致、只有高頻有差，表示差異在電容（電荷）的部分，但本附錄沒有再追下去。在 LNA 的頻段（3.5 GHz）它小於 0.002 dB，不影響任何結論。

---

## 9. 速度比較

### 9.1 測法

`tools/make_bench.py` 和 `make_xyce.py bench` 用第 0 章的 LNA 產生五個工作，三個模擬器各一份：

| 工作 | 內容 |
|---|---|
| S 參數 | 2.5～4.5 GHz，201 點 |
| 雜訊 | 2.5～4.5 GHz，201 點 |
| VDD 掃描 | VDD 1.5～2.1 V，每 10 mV 一點（61 點），每點做 201 點 S 參數 |
| 暫態 20 ns | 3.5 GHz、10 mV 正弦輸入，最大步長 1 ps（約 2 萬步） |
| 暫態 200 ns | 同上，跑 10 倍長（約 20 萬步） |

公平性的設定：

- **一律單核心。** ngspice 在 `~/.spiceinit` 設 `set num_threads=1`；VACASK 的 OpenBLAS 自動使用 1 核；Xyce 是序列版。
- **檔案放在 Linux 檔案系統。** 從 `/mnt/d` 讀 4 萬行的模型卡，要經過 WSL 的 9p 檔案系統，很慢。VACASK 轉換後的模型在 `/root`，ngspice 和 Xyce 的卻在 `/mnt/d`，這樣比不公平。`bench.sh` 先把網表和模型卡複製到 `/root/bench_work` 再計時。
- **每個工作跑 5 次取中位數**，計的是整個程式的執行時間（含讀網表、模型）。
- **暫態的結果先確認一致。** 三者都輸出約 2 萬個時間點，18～20 ns 的輸出振幅差在 0.012 dB 以內，所以速度差不是因為某一方少算了時間點。

環境：Intel Xeon W-2135（3.7 GHz），WSL2 Ubuntu 26.04。

```bash
N=5 bash /mnt/d/cursor/openPDK/docs/vacask_tutorial/tools/bench.sh   # 約 4 分鐘
```

### 9.2 結果

![速度比較](img/a5_benchmark.png)

| 工作 | ngspice 45 | VACASK 0.3.4 | Xyce 7.10 | VACASK 對 ngspice | VACASK 對 Xyce |
|---|---|---|---|---|---|
| S 參數 | 0.054 s | 0.101 s | 0.556 s | 0.54×（較慢） | 5.5× |
| 雜訊 | 0.052 s | 0.141 s | 0.537 s | 0.37×（較慢） | 3.8× |
| VDD 掃描 | 0.183 s | 0.185 s | 1.74 s | 1.0× | 9.4× |
| 暫態 20 ns | 1.35 s | 0.87 s | 2.94 s | **1.55×** | 3.4× |
| 暫態 200 ns | 12.9 s | 7.45 s | 19.4 s | **1.74×** | 2.6× |

另外，VACASK 遇到新的網表時，第一次要用 OpenVAF 把 PDK 裡的行為式電阻編譯成 `<網表名>__behavioral.osdi`，約多 0.6 秒；同一個網表之後就直接用快取。

### 9.3 怎麼解讀

- **小訊號分析（< 0.2 秒）比的其實是啟動時間。** ngspice 啟動最快；VACASK 要載入 BSIM4 等 OSDI 動態庫，多約 0.05 秒；Xyce 啟動要初始化 Trilinos，約 0.5 秒。這些時間對人來說都感覺不到。
- **計算量大的暫態，VACASK 比 ngspice 快約 1.7 倍、比 Xyce 快約 2.6 倍**，而且模擬越長，啟動時間的比重越小，倍數越接近真正的計算速度。200 ns 的暫態，VACASK 省下 5.5 秒（對 ngspice）和 12 秒（對 Xyce）。
- **以第 0 章這種規模（約 15 顆元件的 LNA），速度不是換模擬器的理由。** 全部工作都在 20 秒內完成。VACASK 的速度優勢要在長時間暫態、大量掃描或更大的電路才看得出來；它真正的特色是 HB、HBAC、PSS 這些 ngspice 沒有的 RF 穩態分析（0.3.4 版還沒有週期雜訊）。
- Xyce 的優勢是 MPI 平行化，適合上萬顆元件的電路；這裡用序列版跑小電路，看不出它的強項。

---

## 10. 常見坑整理

| 現象 | 原因 | 解法 |
|---|---|---|
| `libklu.so.2: cannot open shared object file` | 缺 KLU、OpenBLAS | `apt-get install libklu2 libopenblas0` |
| `File not found. include "gf180_vacask_common.lib"` | VACASK 找不到 PDK 模型路徑 | 建立 `~/.vacaskrc.toml`，並 `source ~/.vacask_env` |
| `Parameter 'r_length' not found` | 預設值 `r_length=l` 引用不存在的 `l` | 第 3.2 節 sed 修補 |
| `Variable or constant 'temper' not defined` | ngspice 的 `temper` 在 VACASK 是 `$temp` | 第 3.2 節 sed 修補 |
| ng2vc 產生 `defmod_c 2.55e-14=1` | ng2vc 0.3.4 轉換錯誤 | 第 7.1 節 sed 修補 |
| `p(xm:m0,ids)` 語法錯誤 | 階層名稱要加引號，BSIM4 的電流叫 `id` | `p("xm:m0","id")` |
| `gm` opvar 和 ngspice 差一倍以上 | opvar 定義不同、且是每一個 m 單位的值 | 用中央差分計算 |
| VACASK 與 ngspice 的電流差 0.08 % | BSIM4 4.8 vs 4.5 | 第 6 節 |
| ngspice 4.8 報 `unknown parameter (mulu0)` | ngspice-45 的 BSIM4 4.8 沒有 `mulu0` | 4.8 版模型卡拿掉 `mulu0` |
| 差分算出的 gm、gds 差 0.01～0.03 %，Id 卻一致 | 預設的 Newton 收斂容差 | VACASK：`options reltol=1e-9 abstol=1e-15 vntol=1e-12`；Xyce：`.OPTIONS NONLIN DELTAXTOL=1e-12 RHSTOL=1e-15` |
| `wsl.exe -- bash -lc "...$R..."` 變數是空的 | 從 Git Bash 呼叫 wsl 時，`$` 會被提前展開 | 把指令寫成腳本檔再執行 |
| Trilinos 編譯出現 `-Werror=template-body` | GCC 15 的新檢查 | `-D CMAKE_CXX_FLAGS="-Wno-template-body"` |
| Xyce 的電晶體 S 參數差 0.1 dB 以上 | PDK 的 Xyce 模型卡沒有把 `nf` 傳給 BSIM4 | 第 8.3 節，補 `NF={nf}` |
| Xyce 的 LNA S11 差 0.06 dB | Xyce 模型卡的 `fox_sub` 沒有電容值 | 第 8.3 節，補 `CJ=8.85e-5` |
| 讀 Xyce `.s2p` 失敗或 S12／S21 對調 | Touchstone 2.0 的關鍵字行與 `12_21` 資料順序 | 第 8.4 節 |
| benchmark 裡 ngspice、Xyce 特別慢 | 從 `/mnt/d` 讀模型卡經過 9p | 複製到 Linux 檔案系統再跑（`bench.sh` 已處理） |

---

## 11. 補充：在 Windows 上直接跑 VACASK

不建議，但如果一定要在 Windows 上用，會依序遇到三個問題（本附錄的實測紀錄）：

1. **OpenVAF 一執行就當掉**（`openvaf-r.exe --help` 結束碼 −1073741819）。事件檢視器顯示錯誤模組是 `MSVCP140.dll` 14.29 版：程式用 VS2022 17.10 以後編譯，系統的 VC++ runtime 太舊。解法：安裝最新的 VC++ Redistributable，或把新版的 `msvcp140*.dll`、`vcruntime140*.dll` 複製到 `vacask\bin`。
2. **連結失敗**：OpenVAF 在 Windows 上要用 MSVC 的 `link.exe`（會用 `vswhere` 尋找 Visual Studio）。沒有 Visual Studio 時，可以用 LLVM 的 `lld-link.exe` 改名成 `link.exe` 放進 PATH。
3. **缺 `msvcrt.lib`**：lld 找不到 C runtime 的 import library。OSDI 動態庫只需要 `_DllMainCRTStartup` 和 `_fltused` 兩個符號，`tools/make_crt_stub.py` 會產生一個只含這兩個符號的物件檔，再用 `link.exe /lib /out:msvcrt.lib crt_stub.obj` 包成 `msvcrt.lib`，並設定 `LIB` 環境變數指向它。

三步都做完後，Windows 版的結果和 Linux 版相同。正規做法是安裝 Visual Studio Build Tools（C++ 桌面開發），但它要好幾 GB。

---

## 12. 重跑全部

```bash
T=/mnt/d/cursor/openPDK/docs/vacask_tutorial/tools
bash $T/setup_vacask_wsl.sh        # VACASK + GF180 模型（約 1 分鐘）
bash $T/build_xyce_wsl.sh          # Xyce（序列版，12 核約 1 小時）
bash $T/run_all.sh                 # 全部模擬 + data/results.json + img/a1–a4
N=5 bash $T/bench.sh               # 速度比較 → data/bench.json、img/a5
```
