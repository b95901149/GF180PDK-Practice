# GF180 PDK 元件導覽與 Xschem 繪圖教學（WSL／Linux 版）

這份教學給**修過「微波系統導論」、但還沒有太多量測與晶片設計經驗**的同學。你會在 Windows 的 WSL Ubuntu 裡，用一整套開源軟體（ciel PDK、Xschem、ngspice、Python）完成下面四件事：

1. 認識 GF180MCU PDK 裡有哪些現成元件，以及元件名稱怎麼讀。
2. 用一行指令從元件列表裡**快速找到**你要的元件。
3. 不畫電路圖，用一行指令**快速查電晶體的小訊號參數**（gm、gds、Cgs、fT…）。
4. 用 Xschem 從空白頁開始畫一張電晶體測試電路、產生網表、跑 ngspice、看波形。

做完之後，你應該得到下表的數字。對得上，就表示環境與操作都正確。

| 項目（nfet_03v3，W=10 µm、L=0.28 µm，VGS=0.9 V、VDS=1.65 V） | 預期值 |
|---|---|
| PDK 元件總數（Xschem 符號） | 60 個 |
| 汲極電流 Id | 233.4 µA |
| 臨界電壓 Vth | 0.623 V |
| 轉導 gm | 1.232 mS |
| 輸出電導 gds | 43.97 µS |
| fT（AC 模擬，電流增益 h21 降到 1 的頻率） | 16.9 GHz |

> 前一份教學《ngspice 操作教學：用 GF180 PDK 模擬 RX-5G LNA》（`docs/ngspice_tutorial/`）教的是「拿到網表後怎麼模擬」。這一份往前一步：**網表裡的元件從哪裡來、怎麼挑、怎麼畫出來**。兩份可以分開讀。

---

## 1. 準備環境

### 1.1 需要的軟體

全部都在 WSL 的 Ubuntu 裡（本機已安裝好）：

| 軟體 | 用途 | 本機版本 |
|---|---|---|
| ciel + GF180MCU PDK | 製程資料：元件符號、SPICE 模型、佈局規則 | `gf180mcuD`（`PDK_ROOT=/root/.ciel`） |
| Xschem | 畫電路圖、產生網表 | 3.4.4 |
| ngspice | 電路模擬 | 45.2 |
| Python 3 | 本教學的兩支小工具 | 3.x（另需 numpy、matplotlib） |

本教學的檔案都在 `docs/xschem_pdk_tutorial/`：

| 檔案 | 內容 |
|---|---|
| `tools/pdk_catalog.py` | PDK 元件目錄與搜尋工具（第 3 節） |
| `tools/mos_quick.py` | 電晶體參數快速查詢工具（第 4 節） |
| `xschem/xschemrc` | Xschem 設定檔：載入 PDK 符號庫與模型路徑 |
| `xschem/tb_nfet_char.sch` | 第 5 節畫好的測試電路（可直接開來對照） |
| `pdk_catalog.csv`、`pdk_catalog.md` | 元件目錄的輸出（Excel 可以直接開 CSV） |

### 1.2 打開 WSL 終端機

在 Windows 開始功能表打「Ubuntu」，或在 PowerShell 輸入 `wsl -d Ubuntu`，就會進到 Linux 的終端機。Windows 的 D 槽在 WSL 裡叫做 `/mnt/d`，所以專案路徑是：

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
```

接著設定 PDK 的位置。這兩個環境變數告訴所有工具「PDK 裝在哪、用哪一版」：

```bash
export PDK_ROOT=/root/.ciel
export PDK=gf180mcuD
```

> 每次開新的終端機都要重設一次。懶得打的話，把這兩行加到 `~/.bashrc` 的最後面（本機已經有 `/root/.bashrc.openpdk`，可以用 `source /root/.bashrc.openpdk` 一次載入）。

確認工具都找得到：

```bash
echo $PDK_ROOT $PDK
which xschem ngspice klayout magic
ngspice -v | grep ngspice-
xschem --version | head -1
```

![確認環境](img/t01_env_check.png)

看到四個程式的路徑、ngspice-45.2 與 XSCHEM V3.4.4，就可以往下做。

> **WSL 的視窗怎麼出現？** Windows 11 內建 WSLg，Linux 的圖形程式（Xschem、ngspice 的 plot 視窗）會直接以一般 Windows 視窗的樣子跳出來，不需要另外裝 X server。如果打 `xschem` 出現 `cannot open display`，請看第 9 節。

---

## 2. PDK 裡有什麼

### 2.1 PDK 是什麼？

PDK（Process Design Kit，製程設計套件）是晶圓廠提供給設計者的「說明書＋零件庫」。對我們來說最重要的是三樣東西：

| 內容 | 在哪裡 | 用途 |
|---|---|---|
| **符號**（symbol） | `libs.tech/xschem/symbols/*.sym` | 在 Xschem 畫電路圖時放的圖示 |
| **SPICE 模型** | `libs.tech/ngspice/sm141064.ngspice` 等 | 告訴 ngspice 每個元件的電氣行為 |
| 佈局規則與圖層 | `libs.tech/klayout`、`magic` 等 | 畫佈局（layout）、跑 DRC／LVS 時用 |

可以直接用 `ls` 看：

```bash
ls $PDK_ROOT/$PDK/libs.tech
ls $PDK_ROOT/$PDK/libs.tech/xschem/symbols | column -c 150
ls $PDK_ROOT/$PDK/libs.tech/ngspice
```

![PDK 資料夾與符號列表](img/t02_pdk_tree.png)

微波課學過的被動元件（電阻、電容、傳輸線）和主動元件（電晶體、二極體），在晶片上都要用 PDK 提供的元件來做。

### 2.2 元件名稱怎麼讀

PDK 的元件名稱看起來像亂碼，其實有規則。以 `nfet_03v3` 為例：`n` = N 型、`fet` = 場效電晶體、`03v3` = 額定 3.3 V。

| 名稱片段 | 意思 | 例子 |
|---|---|---|
| `nfet_` / `pfet_` | NMOS／PMOS 電晶體 | `nfet_03v3`、`pfet_06v0` |
| `03v3`、`05v0`、`06v0`、`10v0` | 額定電壓 3.3／5／6／10 V（`v` 當小數點） | `nfet_05v0` = 5 V NMOS |
| `_dss` | 汲／源極加 salicide block，比較耐靜電，I/O 用 | `nfet_03v3_dss` |
| `_nvt` | native（原生）電晶體，臨界電壓接近 0 V | `nfet_06v0_nvt` |
| `cap_mim_1f5fF` | MIM 電容，每平方微米 1.5 fF（`f` 當小數點） | `cap_mim_2f0fF` = 2.0 fF/µm² |
| `cap_nmos_`、`cap_pmos_` | MOS 電容（閘極電容），可以當可變電容 varactor | `cap_nmos_03v3` |
| `ppolyf_u_1k` | P+ 多晶矽電阻、無 salicide（`_u`）、約 1 kΩ/□ | `ppolyf_u_3k` = 約 3 kΩ/□ |
| `_s` / `_u` | 有／無 salicide；`_s` 阻值很低、`_u` 阻值較高較準 | `npolyf_s`、`npolyf_u` |
| `diode_nd2ps` | 二極體：N+ 擴散 → P 基板（nd2ps = n-diffusion to p-substrate） | `diode_pd2nw_03v3` = P+ → N 井 |
| `npn_00p54x02p00` | 寄生 NPN，射極 0.54 µm × 2.00 µm（`p` 當小數點） | `pnp_10p00x10p00` |
| `rm1`、`rm2`、`rm3` | 第 1／2／3 層金屬的線電阻 | |

> **電壓等級要先選對。**`nfet_03v3` 的閘極氧化層只能承受約 3.3 V，超過就可能永久擊穿。模擬軟體**不會**因為你加了 5 V 就報錯，它會照樣算出一個數字，但真的晶片會壞掉。這和量測時要先設定電源供應器的限流（compliance）一樣，是保護元件的第一步。

### 2.3 全部 60 個元件分成五大類

用第 3 節的工具整理後，GF180 PDK 的 Xschem 符號庫共有 60 個元件：

| 大類 | 數量 | 代表元件 | 射頻電路常見用途 |
|---|---|---|---|
| MOSFET | 13 | `nfet_03v3`、`pfet_03v3`、`nfet_06v0` | LNA、混頻器、VCO 的主動元件；開關 |
| 電容 | 13 | `cap_mim_2f0fF`、`cap_nmos_03v3` | MIM：隔直流、匹配網路、旁路；MOS 電容：VCO 的 varactor |
| 電阻 | 15 | `ppolyf_u_1k`、`ppolyf_u_3k`、`nplus_u` | 偏壓電阻（高阻 poly，阻擋 RF 漏到偏壓端）、回授電阻 |
| 二極體 | 9 | `diode_nd2ps_03v3`、`diode_pd2nw_03v3` | ESD 保護、接面電容 |
| BJT | 10 | `npn_00p54x02p00`、`pnp_10p00x10p00` | 能隙參考電壓、溫度感測（不是高頻用的 HBT） |

> **PDK 裡沒有電感！**微波電路常用的螺旋電感（spiral inductor）和傳輸線，這個 PDK 沒有現成的元件，要自己用金屬層畫，再用電磁模擬（EM）萃取等效電路。前一份 LNA 教學網表裡的 `ind_lg`、`ind_ls`、`ind_ld` 子電路，就是這樣得到的等效模型（串聯 L、R，加上對基板的 C、R）。

完整的 60 個元件、L／W 範圍與說明在 `pdk_catalog.md`；用 Excel 開 `pdk_catalog.csv` 可以排序、篩選。

---

## 3. 快速找到你要的元件

元件有 60 個，一個一個開來看太慢。這裡介紹三種找法：

| 方法 | 適合什麼時候 |
|---|---|
| 3.1 `pdk_catalog.py` 關鍵字搜尋 | 知道大概要什麼（例如「3.3 V 的 NMOS」「poly 電阻」），要馬上知道名稱和參數範圍 |
| 3.2 PDK 內建的測試電路總表 | 想「看看」每個元件長什麼樣子、怎麼接 |
| 3.3 Xschem 插入元件的對話框 | 已經在畫圖，直接挑 |

### 3.1 用 `pdk_catalog.py` 搜尋

`pdk_catalog.py` 直接讀本機 PDK 的符號檔和 SPICE 模型檔，整理成一張表。第一次執行時不加參數，會列出全部元件，並寫出 `pdk_catalog.csv` 與 `pdk_catalog.md`：

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
python3 tools/pdk_catalog.py | tail -3
```

![產生元件目錄](img/t03_catalog_summary.png)

接著用 `find` 加關鍵字搜尋。關鍵字可以是英文或中文，**全部都要符合**才會列出，不分大小寫：

```bash
python3 tools/pdk_catalog.py find nmos 3.3v
python3 tools/pdk_catalog.py find 電阻 poly
```

![關鍵字搜尋](img/t04_catalog_find.png)

各欄位的意思：

| 欄位 | 意思 |
|---|---|
| 元件 | 名稱。Xschem 插入元件、網表裡的 `X...` 那一行，都用這個名字 |
| 電壓 | 額定電壓，從名稱判斷 |
| Lmin、Wmin | 模型檔裡寫的最小閘極長度、最小寬度（µm），從 BSIM4 模型的 bin 範圍讀出來 |
| .lib 段落 | 模擬時要載入模型檔的哪一段。電晶體用 `typical`、電阻用 `res_typical`、MIM 用 `mimcap_typical`… |
| 說明 | 中文用途說明 |

> **模型範圍 ≠ 設計規則。**表中的 Lmin 是「模型在這個範圍內有校正過」，不代表晶圓廠允許你畫到這麼小。例如 `nfet_05v0` 和 `nfet_06v0` 共用同一組模型，所以表中兩者都從 0.6 µm 起，但 6 V NMOS 的設計規則最小長度比 5 V 大（約 0.7 µm）。真正能不能做，要以 PDK 文件裡的 DRC（設計規則檢查）為準。

想看單一元件的完整資料（接腳順序、Xschem 符號的預設參數），用 `show`：

```bash
python3 tools/pdk_catalog.py show nfet_03v3
```

![單一元件的詳細資料](img/t05_catalog_show.png)

重點看兩處：

- `pins D G S B`：接腳順序是**汲極、閘極、源極、基極（body）**。網表裡 `XM1 d g GND GND nfet_03v3 ...` 的四個節點就是照這個順序。
- `model=nfet_03v3`、`spiceprefix=X`：PDK 的電晶體在 ngspice 裡是**子電路**，所以網表行開頭是 `X` 而不是 `M`。

> 工具還會幫你抓出「有符號、但 ngspice 模型檔裡沒有」的元件。本機這一版 PDK 裡，`nfet_10v0_asym`、`pfet_10v0_asym`（10 V LDMOS）和 `cap_mim_analog` 就是這種情況，用 ngspice 模擬會出現 `unknown subckt`。挑元件時避開它們。

### 3.2 PDK 內建的測試電路總表

PDK 作者幫每個元件都畫了一張測試電路，放在 `libs.tech/xschem/tests/`，總表是 `0_top.sch`。在 Xschem 裡用 **File → Open** 打開它（或在終端機輸入下面這行）：

```bash
xschem $PDK_ROOT/$PDK/libs.tech/xschem/tests/0_top.sch &
```

![PDK 測試電路總表：五大類元件一次看完](img/x01_pdk_tests_index.png)

畫面分成 MOSFETS、CAPACITORS、BJTs、DIODES、RESISTORS 五欄，每個綠框是一個元件的測試電路。點一下綠框選取，按 **e**（descend，進入下一層）就能看到裡面；按 **Ctrl+e** 回上一層。例如進入 `test_nfet_03v3`：

![nfet_03v3 的測試電路](img/x02_pdk_test_nfet.png)

這張圖告訴你三件事：符號怎麼接（D、G、S、B 四支腳）、要載入哪些模型（左下 MODELS 方塊）、用什麼分析（NGSPICE 方塊裡的 `dc` 掃描）。自己畫新電路時，直接照抄這兩個方塊最不會出錯。

> 右上的圖會顯示 i(vd) 是負的：SPICE 規定電流「從電壓源的 + 端流進去」為正，汲極電流是從電壓源流出來、流進電晶體，所以是負號。這和用電源電錶（SMU）量測時要注意電流方向是同一件事。第 5 節的電路會把它轉成正的。

### 3.3 Xschem 的插入元件對話框

畫圖時按 **Insert** 鍵，會跳出「Choose symbol」對話框。左邊是符號庫的資料夾，點 `.../libs.tech/xschem/symbols` 就是 PDK 的元件；右邊是檔案列表，下面的 **File/Search** 欄位可以打關鍵字篩選，例如打 `nfet`。

![按 Insert 插入元件](img/x04_insert_symbol.png)

左邊紅色的 `devices` 是 Xschem 內建的通用元件（電壓源、接地、標籤…），也會常用到。

---

## 4. 快速查電晶體參數

設計 LNA 之前，你最想知道的是：「這顆電晶體在這個偏壓下，gm 多大？Cgs 多大？能放大到幾 GHz？」傳統做法是畫一張測試電路、跑模擬、再一個一個參數印出來。`mos_quick.py` 把這些步驟包成一行指令。

### 4.1 單一工作點

```bash
python3 tools/mos_quick.py nfet_03v3 --w 10u --l 0.28u --vgs 0.9 --vds 1.65
```

參數說明：

| 參數 | 意思 | 預設 |
|---|---|---|
| 第一個參數 | 元件名稱（用第 3 節查到的名字） | — |
| `--w`、`--l` | 閘極寬度、長度。可以用 `10u`（微米）、`280n`（奈米）這種寫法 | 10u、0.28u |
| `--nf` | finger 數（把寬度切成幾根並排的閘極） | 1 |
| `--m` | 並聯幾顆 | 1 |
| `--vgs`、`--vds` | 閘源、汲源電壓（V）。PMOS 也輸入正數，程式會自動反向 | 0.9、1.65 |
| `--corner` | 製程角落 `typical`、`ff`、`ss`、`fs`、`sf` | typical |

![工作點參數](img/t06_mos_quick_op.png)

每個參數和你學過的東西的關係：

| 參數 | 本例 | 射頻設計上的意義 |
|---|---|---|
| Id | 233.4 µA | 直流偏壓電流，決定功耗（P = VDD × Id） |
| Vth | 0.623 V | 開始導通的閘極電壓 |
| VGS − Vth | 0.277 V | 過驅電壓。太小會進入弱反轉、速度變慢；太大會浪費電流 |
| Vdsat | 0.254 V | VDS 要大於它才在飽和區，電晶體才「像電流源」、能放大 |
| gm | 1.232 mS | 轉導：輸入電壓變化轉成輸出電流的能力。共源放大器增益 ≈ gm × 負載阻抗 |
| gds（ro = 1/gds） | 43.97 µS（22.7 kΩ） | 輸出電阻，越大越接近理想電流源 |
| gm/Id | 5.28 V⁻¹ | 「每 1 mA 電流換到多少 gm」，衡量省電程度 |
| gm/gds | 28（28.9 dB） | 本質增益：單顆電晶體最多放大幾倍 |
| Cgs、Cgd | 8.73 fF、2.82 fF | 輸入電容與米勒電容。LNA 的輸入匹配主要就是在跟 Cgs 打交道 |
| fT | 16.9 GHz | 電流增益降到 1 的頻率，粗略代表「這顆電晶體能用到多高頻」 |

> **怎麼看 fT？**一般經驗是工作頻率最好在 fT 的 1/5 到 1/10 以下，增益才夠。本例 fT ≈ 17 GHz，拿來做 3.5 GHz 的 LNA 剛好在可以用的範圍；要做更高頻，就要提高 VGS（增加電流）或縮短 L。

> **兩個 fT 為什麼不一樣？**「估算 gm/2πCgg」是課本公式；「AC 模擬 |h21| = 1」是真的把電晶體的汲極交流短路，掃頻率看電流增益 h21 = id/ig 何時降到 1，這和用網路分析儀（VNA）量 fT 的定義相同。兩者差 10 % 左右是正常的。**真的晶片量到的 fT 會更低**，因為模擬沒有包含佈局寄生（金屬連線電容、閘極電阻）和量測用的 pad，量測時還要先做去嵌入（de-embedding）把 pad 的影響扣掉。

### 4.2 掃描偏壓：Id、gm/Id、fT 一次看

加上 `--sweep`，程式會把 VGS 從 0 掃到額定電壓，畫出三張圖：

```bash
python3 tools/mos_quick.py nfet_03v3 --w 10u --l 0.28u --vds 1.65 --sweep --png img/mos_sweep_nfet_03v3.png
```

![掃描指令](img/t07_mos_quick_sweep.png)

![Id–VGS、gm/Id、fT 曲線](img/mos_sweep_nfet_03v3.png)

怎麼讀：

- **左圖 Id–VGS（對數座標）**：VGS 小於約 0.5 V 時是直線（弱反轉，電流隨 VGS 指數增加）；之後彎下來變成強反轉。
- **中圖 gm/Id**：弱反轉時最高（約 28 V⁻¹，最省電但最慢），VGS 越大越低。類比電路常選在 8–15 V⁻¹ 之間。
- **右圖 fT 對 Id**：電流越大 fT 越高，到約 2.6 mA 達到峰值約 23.6 GHz 後又下降（速度飽和）。**LNA 偏壓點的選擇，就是在這張圖上拿「電流（功耗）」換「速度（增益）」**。

### 4.3 試試看

用這個工具很快就能回答下面的問題，每一題只要改一個參數：

1. 把 `--l` 從 0.28u 改成 0.5u，gm、Cgs、fT 怎麼變？為什麼射頻電路幾乎都用最短的 L？
2. 把 `--w` 加倍成 20u，Id、gm、Cgs 是不是都剛好加倍？gm/Id 和 fT 呢？
3. 改用 `pfet_03v3`（`--vgs 0.9`），和 NMOS 比，同樣尺寸下 gm 和 fT 差多少？這就是 LNA 多半用 NMOS 的原因。
4. 加上 `--corner ss`，看最慢的製程角落 Id 掉多少。設計時要保證在所有角落都能工作。

---

## 5. 用 Xschem 畫電路圖

這一節從空白頁開始，畫一張 `nfet_03v3` 的 I–V 特性測試電路：閘極接 VG、汲極接 VD，掃描 VD 與 VG，畫出 Id–VDS 曲線族。這就是用半導體參數分析儀量電晶體特性曲線的「模擬版」。

### 5.1 啟動 Xschem

Xschem 啟動時會讀**目前資料夾**的 `xschemrc`，所以一定要先 `cd` 到 `xschem/` 資料夾再啟動：

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial/xschem
xschem &
```

![xschemrc 的內容](img/t08_xschem_launch.png)

`xschemrc` 做三件事：載入 PDK 自己的設定（符號庫路徑、模型資料夾 `$180MCU_MODELS`）、把本資料夾加進符號搜尋路徑、把網表和模擬結果放到 `simulations/` 子資料夾。最後的 `&` 讓 Xschem 在背景執行，終端機還能繼續打指令。

### 5.2 常用快捷鍵

Xschem 幾乎所有操作都有快捷鍵。**按鍵時滑鼠游標要在 Xschem 的畫布上**，否則按鍵不會送到 Xschem。

| 按鍵 | 動作 |
|---|---|
| **Insert** | 插入元件（跳出 Choose symbol 對話框） |
| **w** | 畫導線：按一下 w，移動滑鼠，在終點按左鍵 |
| **q** | 編輯選取元件的屬性（也可以直接雙擊元件） |
| **m** / **c** | 移動／複製選取的東西 |
| **Shift+R** / **Shift+F** | 旋轉／左右翻轉（放置元件時也能用） |
| **Delete** | 刪除選取的東西 |
| **u** / **Shift+U** | 復原／重做 |
| **f** | 全圖顯示（畫面找不到東西時按它） |
| **Esc** | 取消目前的動作 |
| **Ctrl+S** | 存檔 |
| **e** / **Ctrl+e** | 進入／離開下一層電路 |

完整列表在選單 **Help → Keys**。

### 5.3 一步一步畫

**步驟 1：開新圖。**選 **File → New Schematic**，畫面是空白的黑色畫布，上方是選單和工具列，右上角有 **Netlist**、**Simulate**、**Waves** 三個按鈕。

![空白的新電路圖](img/x03_new_empty.png)

**步驟 2：放電晶體。**按 **Insert**，在左邊點 PDK 的 `symbols` 資料夾，右邊選 `nfet_03v3.sym`，按 **OK**，再到畫布上按左鍵放下。

![放好 nfet_03v3](img/x05_place_nfet.png)

符號上的紅色小方塊是接腳：D（汲極，上）、G（閘極，左）、S（源極，下）、B（基極，右）。旁邊的黃字 `nf=1`、`1 x 10u / 0.28u` 是目前的參數。

**步驟 3：設定尺寸。**雙擊電晶體（或選取後按 **q**），跳出 Edit Properties 對話框：

![編輯電晶體屬性](img/x06_edit_props.png)

把 `W=0.22u` 改成 `W=10u`，`L` 保持 `0.28u`，按 **OK**。其他參數的意思：

| 屬性 | 意思 |
|---|---|
| `name=M1` | 元件名稱。網表裡會變成 `XM1`（前面加上 spiceprefix 的 X） |
| `W`、`L` | 總寬度、長度。**單位一定要寫**：`10u` 是 10 µm；只寫 `10` 會變成 10 公尺 |
| `nf` | finger 數。W 會平分給每根 finger；射頻電路常用多根 finger 降低閘極電阻 |
| `m` | 並聯顆數 |
| `ad`、`as`、`pd`、`ps` | 汲／源極的面積和周長，用來算接面電容。已經用公式自動算好，不要改 |
| `model=nfet_03v3` | 對應到模型檔裡的哪個元件 |

> **SPICE 單位字尾要特別小心：**`f`=10⁻¹⁵、`p`=10⁻¹²、`n`=10⁻⁹、`u`=10⁻⁶、`m`=10⁻³、`k`=10³、`meg`=10⁶、`g`=10⁹。**`M` 和 `m` 一樣都是「毫」**（SPICE 不分大小寫），要寫百萬一定要用 `meg`。把 1 MΩ 寫成 `1M`，模擬出來會是 1 mΩ，這是初學者最常犯的錯。

**步驟 4：放電壓源和接地。**按 **Insert**，這次點左邊紅色的 `devices` 資料夾，選 `vsource.sym` 放兩個（VG、VD），再選 `gnd.sym` 放四個接地。雙擊電壓源，把 `name` 改成 VG、`value=0.9`；另一個改成 VD、`value=1.65`。

![放好電壓源與接地](img/x07_sources_gnd.png)

**步驟 5：連線與標籤。**按 **w**，從一個接腳的紅色方塊拉到另一個接腳，按左鍵結束。依下表連好：

| 從 | 到 |
|---|---|
| VG 的 + 端 | M1 的 G |
| VD 的 + 端 | M1 的 D |
| M1 的 S、B | 接地 |
| VG、VD 的 − 端 | 接地 |

再用 Insert 放兩個 `devices/lab_pin.sym`（網路標籤），屬性 `lab` 分別設成 `g` 和 `d`，放在閘極和汲極的導線上。標籤的名字就是網表裡的節點名稱，之後看波形或除錯時比 `net1`、`net2` 好認得多。

![連好線、加上標籤](img/x08_wires_labels.png)

> **導線一定要接在接腳的端點上。**兩條線只是「交叉」不會連在一起；接上的地方會出現一個藍色圓點。不確定有沒有接上，可以選取一條導線，按 **k** 會把整個相連的網路標亮。

**步驟 6：加入模型與分析指令。**用 Insert 放兩個 `devices/code_shown.sym`（會顯示在圖上的文字方塊）：

- `MODELS`：載入 PDK 模型（照抄第 3.2 節 PDK 測試電路的內容）

  ```text
  .include $::180MCU_MODELS/design.ngspice
  .lib $::180MCU_MODELS/sm141064.ngspice typical
  ```

  另外加一行屬性 `format="tcleval( @value )"`，Xschem 才會把 `$::180MCU_MODELS` 換成真正的模型路徑。

- `NGSPICE`：分析指令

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

  - `op`：先算一次工作點，印出 M1 的 Id、Vth、gm、gds。PDK 的 `nfet_03v3` 是子電路，裡面真正的電晶體叫 `m0`，所以完整名稱是 `m.xm1.m0`。
  - `dc VD 0 3.3 0.02 VG 0.6 1.8 0.3`：**巢狀掃描**。外圈 VG 從 0.6 V 到 1.8 V、每 0.3 V 一條；內圈 VD 從 0 掃到 3.3 V、每 0.02 V 一點。
  - `let id = -i(VD)`：把電壓源電流加負號，變成「流進汲極」的正電流（第 3.2 節的符號問題）。
  - `write`：把結果存成 raw 檔，給 Xschem 畫圖。

最後放一個波形圖（**Simulation → Add waveform graph**）和一個載入波形的箭頭（`devices/launcher.sym`）。這兩樣設定比較繁瑣，可以直接打開畫好的 `tb_nfet_char.sch` 對照，或把它的圖框複製（**c**）到自己的圖裡。

![完成的測試電路](img/x09_tb_complete.png)

按 **Ctrl+S** 存檔，檔名用英文、不要有空白，例如 `my_nfet.sch`。

### 5.4 產生網表

按右上角的 **Netlist**。Xschem 會把電路圖轉成 ngspice 看得懂的文字網表，存在 `simulations/tb_nfet_char.spice`：

```bash
cat simulations/tb_nfet_char.spice
```

![Xschem 產生的網表](img/t09_netlist.png)

對照電路圖讀一次：

- `XM1 d g GND GND nfet_03v3 L=0.28u W=10u nf=1 ...`：接腳順序 D、G、S、B，接到 `d`、`g`、`GND`、`GND`。
- `VG g GND 0.9`、`VD d GND 1.65`：兩個電壓源，節點名稱就是你放的標籤。
- `$::180MCU_MODELS` 已經被換成 `/root/.ciel/gf180mcuD/libs.tech/ngspice`。

> 如果網表裡出現 `net1`、`net2`，表示那條線沒有接上標籤；如果出現 `?` 或缺少某個元件，表示有接腳沒接好。先修好網表，再模擬。

### 5.5 模擬

按右上角的 **Simulate**。Xschem 會開一個終端機視窗執行 ngspice：

![按 Simulate：ngspice 在終端機視窗裡執行](img/x11_simulate_xterm.png)

`op` 的結果印在中間：`@m.xm1.m0[id] = 2.333125e-04`，也就是 233.3 µA，和第 4 節 `mos_quick.py` 算的 233.4 µA 一樣。**用兩種方法交叉驗證同一個數字**，是做模擬（和量測）最好的習慣。看完後在 `ngspice 1 ->` 打 `quit` 關掉視窗。

### 5.6 看波形

按住 **Ctrl**，用滑鼠左鍵點圖上的綠色箭頭（Load waves），Xschem 會讀入 `simulations/tb_nfet_char.raw`，畫出 Id–VDS 曲線族：

![Id–VDS 特性曲線](img/x12_waves.png)

- 五條線由下到上是 VGS = 0.6、0.9、1.2、1.5、1.8 V。橫軸 `v(v-sweep)` 就是 VD 的掃描值。
- 左邊斜線區是**線性區**（VDS < Vdsat），電晶體像一個電阻；右邊平坦區是**飽和區**，電晶體像電流源，放大器要偏壓在這裡。
- 飽和區的線不是完全水平，斜率就是 gds（通道長度調變）。

波形圖的操作：滑鼠移到圖上，滾輪縮放、按住中鍵拖曳平移，按 **f** 回到全圖。

---

## 6. 延伸：打開 RX-5G LNA 的電路圖

前一份 ngspice 教學模擬的 LNA，Xschem 電路圖在 `projects/rx5g_student/xschem/lna.sch`，用它自己的 `xschemrc` 開：

```bash
cd /mnt/d/cursor/openPDK/projects/rx5g_student/xschem
xschem lna.sch &
```

![RX-5G LNA 電路圖](img/x13_lna_sch.png)

現在你看得懂上面每個元件了：M1、M2 是 `nfet_03v3`（W = 100 µm、L = 0.28 µm、nf = 10）；CIN、CEX、CD、CC 是 `cap_mim_2f0fF`；RBG 是 `ppolyf_u_1k`；LG、LS、LD 是自己做的螺旋電感等效模型。可以用 `mos_quick.py` 查 M1 在 LNA 偏壓下的參數：

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
python3 tools/mos_quick.py nfet_03v3 --w 100u --l 0.28u --nf 10 --m 2 --vgs 0.892 --vds 0.658
```

VGS、VDS 取自 LNA 教學第 4 節的工作點（閘極 0.901 V、源極 9.2 mV、汲極 0.667 V，相減得到）。結果 Id ≈ 3.61 mA、gm ≈ 21.6 mS，和 LNA 教學的 3.563 mA、21.5 mS 差約 1 %：那份教學用的是 repo 裡 `pdk/Chipathon2025/` 的模型檔，這裡用的是 ciel 安裝的 PDK 模型，兩版有小差異。**比對數字時要先確認大家用的是同一版模型**，這和量測時要確認校正件、線材是同一組是一樣的道理。

---

## 7. 給初學者的模擬與量測提醒

1. **先 DC，後 AC／RF。**每次改電路，先確認直流工作點（Id、各節點電壓、電晶體在飽和區）。工作點錯了，後面的 S 參數和雜訊都沒有意義。量測時也一樣：先上直流偏壓、看電流對不對，再接網路分析儀。
2. **單位與字尾。**`u` 是微、`m` 是毫、`meg` 才是百萬（見 5.3 節）。看到不合理的數字，第一個懷疑單位。
3. **電流方向。**SPICE 的電壓源電流以「流進 + 端」為正，所以供電的電流常常是負的。量測儀器（SMU）也有自己的符號規定，記錄數據時要寫清楚方向。
4. **不要超過額定電壓。**模擬軟體不會阻止你，真實元件會壞。量測時務必先設好電源的限流，再慢慢升壓。
5. **模型不是實物。**模擬沒有佈局寄生、pad、探針、焊線。真實晶片的 fT、增益通常比模擬低，頻率越高差越多。所以晶片設計流程後面還有「佈局後萃取模擬（post-layout simulation）」，量測時要做校正（SOLT 等）和去嵌入。
6. **考慮製程角落和溫度。**`typical` 只是平均值。至少要再跑 `ss`（慢）和 `ff`（快），以及高溫（例如 85 °C），確認電路在最差情況下還能工作。
7. **模型範圍不等於設計規則。**`pdk_catalog.py` 列出的 L、W 範圍是模型的有效範圍；能不能做出來，以 DRC 為準。
8. **記錄你的設定。**每次模擬記下：元件尺寸、偏壓、corner、溫度、ngspice 版本。之後和量測數據比對時才找得到差異的原因。

---

## 8. 常用指令速查

| 想做什麼 | 指令 |
|---|---|
| 設定 PDK 路徑 | `export PDK_ROOT=/root/.ciel PDK=gf180mcuD` |
| 列出全部元件、產生 CSV | `python3 tools/pdk_catalog.py` |
| 關鍵字找元件 | `python3 tools/pdk_catalog.py find 關鍵字 …` |
| 看單一元件資料 | `python3 tools/pdk_catalog.py show 元件名稱` |
| 查電晶體工作點參數 | `python3 tools/mos_quick.py 元件 --w … --l … --vgs … --vds …` |
| 掃描並畫 Id、gm/Id、fT | 上一行再加 `--sweep --png 檔名.png` |
| 開 PDK 測試電路總表 | `xschem $PDK_ROOT/$PDK/libs.tech/xschem/tests/0_top.sch &` |
| 開本教學的 Xschem | `cd xschem && xschem &` |
| 不開視窗直接跑網表 | `ngspice -b simulations/tb_nfet_char.spice` |

---

## 9. 常見錯誤

| 狀況 | 原因與解法 |
|---|---|
| `cannot open display` 或 Xschem 視窗沒出現 | WSLg 沒啟動。在 PowerShell 執行 `wsl --shutdown` 後重開 Ubuntu；或確認 `echo $DISPLAY` 有值（通常是 `:0`）。 |
| Xschem 開出來是空的，或符號變成紅色方框、寫著 `symbol not found` | 沒有在 `xschem/` 資料夾啟動，`xschemrc` 沒讀到；或 `PDK_ROOT`、`PDK` 沒設定。先 `cd` 到 `xschem/`、設好環境變數再開。 |
| `pdk_catalog.py` 顯示「找不到符號庫」 | 同上，`PDK_ROOT`／`PDK` 沒設定。 |
| ngspice：`unknown subckt: nfet_03v3` | 網表沒載入 `.lib ... typical`，或路徑錯。檢查 MODELS 方塊和網表裡的路徑。 |
| ngspice：`unknown subckt: nfet_10v0_asym` | 這一版 PDK 的 ngspice 模型沒有這個元件（見 3.1 節），換別的元件。 |
| 網表出現 `net1`、`net2`，或模擬結果全是 0 | 導線沒接到接腳端點，或標籤沒放在導線上。選取導線按 **k** 檢查。 |
| 參數看起來大了一百萬倍 | 單位字尾寫錯（`M` 是毫、不是百萬；忘了寫 `u`）。 |
| Ctrl+點箭頭後波形圖還是空的 | 還沒按 Simulate，或模擬失敗沒產生 raw 檔。確認 `simulations/tb_nfet_char.raw` 存在。 |
| 圖上中文變成方框 | Xschem 的圖上只用英文；中文說明寫在文件裡就好。 |

---

## 附錄 A：重拍截圖、重做 PDF 與影片

所有截圖、PDF、影片都可以在 WSL 裡用腳本重新產生，不必手動截圖：

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
bash tools/shoot.sh                       # 在虛擬螢幕（Xvfb）裡重拍 img/ 下所有截圖
python3 tools/md2pdf.py GUIDE_PDK_Xschem_WSL.md   # 產生 .html 與 .pdf（呼叫 Windows 的 Edge）
python3 tools/make_video.py               # 產生 video/ 下的配音教學影片與字幕
```

- `shoot.sh` 需要 `xvfb openbox xterm xdotool imagemagick x11-xserver-utils`（`apt install` 安裝）。Xschem 的操作步驟寫在 `tools/shots.tcl`，終端機畫面寫在 `shoot.sh` 的 `term_shot`。
- `make_video.py` 預設用微軟的神經語音 `zh-TW-HsiaoChenNeural` 配音（透過 `edge-tts`，需要連網；安裝：`python3 -m venv /root/.venvs/tts && /root/.venvs/tts/bin/pip install edge-tts`），再用 ffmpeg 合成 1920×1080 影片，字幕燒在畫面上並另附 `.srt`。沒有網路時，加上 `TTS_ENGINE=windows` 改用 Windows 內建的 Microsoft Yating 語音（離線，但聽起來比較機械）。
