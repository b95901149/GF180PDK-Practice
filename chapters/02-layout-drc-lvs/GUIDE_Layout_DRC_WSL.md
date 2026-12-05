# 從電路圖到送廠 GDS：GF180 佈局、DRC 與 LVS 教學（WSL 版）

前兩份教學教了「怎麼模擬」和「怎麼挑元件、畫電路圖」。這一份往下走到晶片製作的最後一步：**把電路畫成佈局（layout）、通過所有設計規則檢查，輸出一個可以交給晶圓廠製作的 GDS 檔**。對象一樣是修過「微波系統導論」、還沒有太多量測經驗的同學，所以會多講一些「為什麼要這樣做」，以及這些步驟和之後上探針台量測的關係。

我們要做的晶片很小，但流程和真正的下線（tape-out）一樣：

```text
rfin ──||── vg ──[ M1 ]── vd ──||── rfout        M1：nfet_03v3，W = 10 µm（4 根 finger），L = 0.28 µm
         C1     閘極        汲極    C2           C1、C2：MIM 電容 200 fF（隔直流）
                 源極、基極 = gnd                  vg、vd：直流偏壓（從探針送進來）
```

這是 LNA 核心少了電感的樣子：一顆共源極電晶體，輸入、輸出各一顆隔直流電容。晶片上再加兩組 GSG 射頻探針 pad、兩個直流 pad，就可以上探針台用網路分析儀量 S 參數。

做完之後，你應該得到下表的結果：

| 檢查項目 | 對象 | 預期結果 |
|---|---|---|
| DRC 主規則（660 條） | 電路方塊 `rf_cs_stage` | 0 違規 |
| LVS（佈局 vs. Xschem 電路圖） | 電路方塊 `rf_cs_stage` | 相符（Netlists match） |
| 密度（填充前） | 整顆晶片 | 6 項違規（預期中，用來學填充） |
| DRC 主規則 | 整顆晶片（含 pad、seal ring、填充） | 0 違規 |
| 密度（填充後） | 整顆晶片 | 0 違規，各金屬層 33～45 % |
| 天線規則 | 整顆晶片 | 0 違規 |
| 送廠檔案 | `layout/chip_top.gds` | 600 µm × 440 µm，約 6 MB |

---

## 1. 從電路圖到晶片：整體流程

| 步驟 | 做什麼 | 工具 | 本教學的檔案 |
|---|---|---|---|
| 0 | 畫電路圖、模擬 | Xschem、ngspice | `xschem/rf_cs_stage.sch` |
| 1 | 產生電晶體佈局 | gLayout（Python） | `tools/gen_fet.py` |
| 2 | 擺放電容、繞線、加接腳 | KLayout（Python 腳本） | `tools/assemble.py` |
| 3 | **DRC**：檢查是否違反製程規則 | KLayout + PDK 規則檔 | `tools/run_drc.sh` |
| 4 | **LVS**：檢查佈局是否等於電路圖 | KLayout + PDK 規則檔 | `tools/run_lvs.sh` |
| 5 | 晶片頂層：探針 pad、地線、偏壓線 | KLayout | `tools/chip_top.py` |
| 6 | 加 seal ring | PDK 產生器 | `tools/add_sealring.py` |
| 7 | 金屬填充（fill） | PDK 填充腳本 | `fill_all.rb` |
| 8 | 最終簽核（sign-off）：DRC、密度、天線 | KLayout + PDK 規則檔 | `tools/run_drc.sh` |
| 9 | 交出 GDS | — | `layout/chip_top.gds` |

整個流程可以用一行指令跑完（第 12 節），但第一次請一步一步做，看懂每一步的輸出。

> **DRC 和 LVS 是什麼？**
> - **DRC**（Design Rule Check，設計規則檢查）：晶圓廠的製程有極限，例如金屬線不能細於 0.23 µm、兩條金屬不能靠得比 0.28 µm 近，否則做出來會斷線或短路。DRC 把幾百條這種規則逐一檢查。**沒通過 DRC 的 GDS，晶圓廠不會收。**
> - **LVS**（Layout Versus Schematic，佈局與電路圖比對）：從佈局「反推」出電路（哪些電晶體、電容，怎麼連），再和你的電路圖比對。DRC 只管「做不做得出來」，LVS 才管「做出來的是不是你要的電路」。

---

## 2. 準備環境

### 2.1 需要的軟體

| 軟體 | 在哪裡 | 用途 |
|---|---|---|
| ciel GF180MCU PDK | WSL：`/root/.ciel/gf180mcuD` | 圖層定義、DRC／LVS 規則、填充腳本、seal ring |
| KLayout 0.30.0 | WSL：`klayout` | 看佈局、組裝、DRC、LVS |
| Xschem 3.4.4 | WSL：`xschem` | LVS 用的參考電路圖 |
| gLayout 0.2.0（含 gdsfactory 7.7） | Windows：`D:\cursor\openPDK\tools\glayout-venv\` | 產生電晶體佈局（Chipathon 2025 用的工具） |
| KLayout 0.30.13 | Windows：`D:\cursor\openPDK\tools\klayout\` | 只用來跑天線規則（見 9.3 節） |

本教學的檔案在 `docs/layout_drc_tutorial/`。打開 WSL 的 Ubuntu 終端機：

```bash
cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial
export PDK_ROOT=/root/.ciel PDK=gf180mcuD
```

> **為什麼有兩個 Windows 程式？**WSL 可以直接執行 Windows 的 `.exe`（叫做 WSL interop），所以流程還是在 WSL 的終端機裡一路打指令，只是其中兩步借用 Windows 上已經裝好的版本：gLayout 需要較舊的 Python 套件組合，裝在 Windows 的 conda 環境裡；Ubuntu 套件的 KLayout 0.30.0 少了天線規則需要的一個函式，Windows 版 0.30.13 有。

### 2.2 製程選項：先決定「要做在哪一種晶圓上」

GF180MCU 不是只有一種，晶圓廠提供幾種**金屬層組合**，PDK 稱為 variant：

| variant | 金屬層數 | 頂層金屬厚度 | MIM 電容位置 |
|---|---|---|---|
| A | 3 層 | 30 kÅ | Metal2 與 Metal3 之間（option A） |
| B | 4 層 | 11 kÅ | 最上面兩層之間（option B） |
| C | 5 層 | 9 kÅ | option B |
| **D** | **5 層** | **11 kÅ** | **option B：Metal4 與 Metal5 之間** |

本機 ciel 裝的 `gf180mcuD` 就是 **variant D**，本教學全部用它：DRC、LVS 都要指定 `metal_level=5LM metal_top=11K mim_option=B`。**variant 一定要和你實際下單（或共乘的 MPW 晶圓）一致**，因為不同 variant 的 MIM 電容畫在不同層，規則也不同。

> 前一份 LNA 教學的網表用的是 `cap_mim_2f0_m2m3_noshield`（option A，Metal2/Metal3）。只做模擬時沒關係，但要下線就必須和 variant 一致，所以本教學改用 `cap_mim_2f0_m4m5_noshield`。

---

## 3. 認識佈局：GDS 和圖層

晶片是一層一層做出來的。佈局檔（GDS）就是**每一層光罩的圖形**：每個圖形屬於一個「圖層（layer）/資料型態（datatype）」編號，例如 Metal1 是 34/0。本教學用到的圖層：

| 圖層 | GDS 編號 | 意義 |
|---|---|---|
| COMP | 22/0 | 主動區（擴散區），電晶體和二極體做在這裡 |
| Nplus / Pplus | 32/0、31/0 | N+／P+ 佈植，決定擴散區是 N 型還是 P 型 |
| Poly2 | 30/0 | 多晶矽，電晶體的閘極 |
| Contact | 33/0 | 從擴散區、多晶矽接到 Metal1 的接觸窗 |
| Metal1～Metal5 | 34、36、42、46、81 /0 | 五層金屬導線，Metal5 是 11 kÅ 厚的頂層金屬 |
| Via1～Via4 | 35、38、40、41 /0 | 上下兩層金屬之間的連接孔 |
| FuseTop | 75/0 | MIM 電容的上極板 |
| CAP_MK、MIM_L_MK | 117/5、117/10 | MIM 電容的標記層：告訴 DRC／LVS「這裡是電容」 |
| DIODE_MK、LVPWELL | 115/5、204/0 | 二極體標記與 P 井 |
| Pad | 37/0 | 保護層開窗：探針要在這裡接觸金屬 |
| 文字標籤 | 34/10、36/10、42/10、81/10… | 接腳／網路名稱（datatype 10 是文字層） |

想像從晶片側面切開：矽基板 → 擴散區與閘極 → Contact → Metal1 → Via1 → Metal2 → … → Metal5 → 保護層（只在 Pad 開窗）。MIM 電容是夾在 Metal4 與 Metal5 之間的一片薄介電層，上極板是 FuseTop。

---

## 4. 步驟 1：用 gLayout 產生電晶體

電晶體是佈局裡規則最多、最容易出錯的部分，所以交給 gLayout 產生。它會依照 PDK 規則畫出閘極、擴散區、接觸窗、金屬，還有外圍的基板接觸環。

```bash
cd tools
PYTHONWARNINGS=ignore /mnt/d/cursor/openPDK/tools/glayout-venv/python.exe gen_fet.py 2>/dev/null
cd ..
```

![gLayout 產生電晶體並列出端點位置](img/t01_gen_fet.png)

輸出 `layout/m1_nfet.gds`（13.06 µm × 7.59 µm），以及 `layout/m1_ports.json`：每個端點（閘極、汲極、源極、基板環）的中心座標，下一步繞線要用。

![M1：4 根 finger 的 nfet_03v3](img/l01_m1_nfet.png)

圖上看得到：

- **中間 4 根直條是閘極**（Poly2），每根寬 2.5 µm，總寬 W = 4 × 2.5 = 10 µm。電晶體切成多根 finger，閘極電阻和汲極面積都會變小，對射頻增益和 fT 有幫助。
- **左右各一根 dummy（假的）閘極**：讓真正的 finger 兩側環境一樣，蝕刻和應力比較均勻，匹配比較好。它們的閘極、源極、汲極都接地。
- **外圍一圈是基板接觸環（tie ring）**：P+ 擴散接到地，讓基板電位穩定、防止閂鎖（latch-up）。
- 上方的金屬條是汲極匯流排、源極匯流排；下方是閘極匯流排，都在 Metal2。

---

## 5. 步驟 2：組裝電路方塊

`tools/assemble.py` 在 KLayout 裡把電晶體、電容、繞線、接腳組成 `rf_cs_stage`：

```bash
klayout -b -r tools/assemble.py
```

`-b` 是批次模式（不開視窗），`-r` 是執行腳本。打開腳本可以看到每一個圖形畫在哪一層、為什麼，建議對照下面的圖一起讀。

![rf_cs_stage：左右是 MIM 電容，中間是 M1，左下是天線二極體](img/l02_rf_cs_stage.png)

### 5.1 MIM 電容

![MIM 電容的圖層（只顯示 MIM 相關圖層）](img/l03_mim_layers.png)

依照 PDK 參考佈局，一顆 option B 的 MIM 電容是：

- **FuseTop**（上極板）10 µm × 10 µm，2 fF/µm² × 100 µm² = **200 fF**；
- **Metal5** 蓋在上極板上，用一整片 **Via4** 陣列接起來，這就是電容的上端點（`rfin` 或 `rfout`）；
- **Metal4** 是下極板，每邊比上極板大 0.6 µm，並在靠近電晶體那一側延伸 3 µm，用 **Via3** 接到 Metal3，再接到電晶體；
- **CAP_MK** 標出電容範圍，**MIM_L_MK** 是上極板底邊一條 0.1 µm 的細條，告訴 LVS 哪一邊是「長度」。

> 200 fF 在 3.5 GHz 的阻抗是 1/(2π·3.5G·200f) ≈ 227 Ω，當隔直流電容其實偏大；真正設計時要依匹配網路決定。這裡的重點是流程。

### 5.2 繞線：為什麼都先爬到 Metal3？

電晶體外圍的基板接觸環是 Metal1 + Metal2 做的，閘極、汲極的線如果用 Metal2 直接往外拉，就會撞到接地環而**短路**。所以腳本在閘極、汲極匯流排上先放一個 Via2 爬到 **Metal3**，從環的上方跨出去。源極則用一條 Metal3 跳線（兩端各一個 Via2）接到接地環，讓源極和基板同電位。

### 5.3 天線保護二極體

![閘極網路上的天線二極體（N+／P 基板）](img/l04_antenna_diode.png)

左下角的小方塊是一顆 1 µm × 2 µm 的 `diode_nd2ps_03v3`（N+ 擴散在 P 基板上），接在閘極網路 vg 上。它平常是反向偏壓，不影響電路；它的用途要到第 9.3 節的天線規則才看得出來。這裡先知道：**佈局裡的每一個元件，電路圖裡也要有**，所以 Xschem 電路圖裡也畫了 D1。

### 5.4 接腳（pin）

在金屬上放一個文字標籤（datatype 10 的文字層），就是告訴 LVS「這塊金屬叫做 rfin」。本例的五個接腳：`rfin`、`rfout`（Metal5，電容上極板）、`vg`、`vd`（Metal3 繞線）、`gnd`（Metal2 接地環）。

### 5.5 在 KLayout 裡看佈局

```bash
GDS=layout/rf_cs_stage.gds klayout -e -rm tools/gui_view.py
```

`gui_view.py` 會打開檔案、載入 PDK 的圖層顏色（`gf180mcu.lyp`）並全圖顯示。直接用 `klayout layout/rf_cs_stage.gds` 也可以，但顏色會是預設的；之後可以用 **File → Load Layer Properties** 載入 `$PDK_ROOT/$PDK/libs.tech/klayout/tech/gf180mcu.lyp`。

![KLayout 主視窗：左邊是 cell 階層，右邊是圖層列表](img/g01_klayout_main.png)

常用操作：滑鼠滾輪縮放、按住中鍵拖曳平移、**F2** 全圖顯示；右邊 Layers 面板對圖層按右鍵可以隱藏／顯示；工具列的 **Ruler** 可以量距離。

---

## 6. 步驟 3：DRC

```bash
bash tools/run_drc.sh layout/rf_cs_stage.gds main
```

![電路方塊 DRC：660 條規則、0 違規](img/t02_assemble_drc.png)

`run_drc.sh` 呼叫 PDK 的官方規則檔 `gf180mcu.drc`，指定 variant D，結果存在 `drc/rf_cs_stage_main.lyrdb`，最後用 `drc_summary.py` 列出每條規則的違規次數。

### 6.1 故意做錯一次：看 DRC 怎麼抓錯

`tools/make_bad.py` 會複製佈局，故意加兩個錯誤：一條只有 0.10 µm 寬的 Metal1，和兩塊只隔 0.15 µm 的 Metal2：

```bash
klayout -b -r tools/make_bad.py -rd src=layout/rf_cs_stage.gds -rd dst=layout/rf_cs_stage_bad.gds
bash tools/run_drc.sh layout/rf_cs_stage_bad.gds main
```

![DRC 抓到兩個錯誤](img/t03_drc_bad.png)

規則名稱怎麼讀：**M1.1**＝Metal1 第 1 條規則（最小線寬 0.23 µm）；**M2.2a**＝Metal2 第 2a 條（最小間距 0.28 µm）。每條規則的完整說明在 GF180MCU 的設計規則手冊裡，規則檔的說明文字也會直接寫出數值。

![違規位置（黃框）](img/l05_drc_markers.png)

在 KLayout 裡打開報告，可以一個一個跳到違規的位置：

```bash
GDS=layout/rf_cs_stage_bad.gds RDB=drc/rf_cs_stage_bad_main.lyrdb klayout -e -rm tools/gui_view.py
```

![Marker Browser：By Category 展開後點選違規，畫面會跳到那個位置](img/g02_marker_browser.png)

在 Marker Browser 左邊展開 **By Category**，點一條規則，右邊會列出每一處違規；點下去，主視窗就會放大到那個位置並標示出來。手動畫佈局時，就是這樣「跑 DRC → 看違規 → 修正 → 再跑」反覆幾次，直到 0 違規。

> **DRC 小提醒**：DRC 通過只代表「做得出來」，不代表電路對、也不代表效能好。例如電容畫成 100 fF 而不是 200 fF，DRC 完全不會發現；那是 LVS 和模擬的工作。

---

## 7. 步驟 4：LVS

### 7.1 參考電路圖

LVS 需要一份「正確答案」，就是 Xschem 電路圖 `xschem/rf_cs_stage.sch`：

![LVS 用的參考電路圖](img/x01_rf_cs_stage_sch.png)

和模擬用的電路圖有三點不同：

1. 左下用 **iopin** 標出這個方塊的五個接腳；
2. 佈局裡有的東西都要畫進來：**dummy 電晶體**（Mdum，兩顆、全部接地）和**天線二極體**（D1）；
3. MIM 電容的 model 要和 variant 一致：`cap_mim_2f0_m4m5_noshield`。

### 7.2 跑 LVS

```bash
bash tools/run_lvs.sh
```

![LVS：電路圖網表與佈局抽取網表](img/t04_lvs.png)

`run_lvs.sh` 做三件事：

1. 用 Xschem 的「LVS 網表模式」（等同選單 Simulation → LVS netlist: Top level is a .subckt）輸出電路圖網表 `lvs/rf_cs_stage.spice`。這個模式會用元件的 `lvs_format`，輸出 `M1`、`C1`、`D1` 這種元件行，而不是模擬用的子電路呼叫；
2. 把 Xschem 寫出的 MIM 參數名稱 `c_width`／`c_length` 改成 LVS 規則讀得懂的 `W`／`L`，並把二極體面積的算式（`area='1u * 2u'`）算成數字；
3. 執行 PDK 的 LVS 規則檔：從佈局抽取出電路（`lvs/rf_cs_stage_extracted.cir`），再和電路圖比對。

看圖上兩份網表：電路圖寫「M1：W = 10 µm、nf = 4」，佈局抽出來是「一顆 W = 10 µm」（4 根 finger 並聯後合併），dummy 合併成 W = 5 µm，兩顆電容 A = 100 µm²，二極體 A = 2 µm²。全部對上，就是 **LVS CLEAN**。

想看每一個元件、每一條網路的比對結果：

```bash
klayout -b -r tools/lvs_report.py -rd db=lvs/rf_cs_stage.lvsdb
```

![逐項比對結果](img/t05_lvs_report.png)

也可以在 KLayout 的 **Netlist Browser** 裡互動查看（點一條網路，佈局上會標亮整條網路）：

```bash
GDS=layout/rf_cs_stage.gds LVSDB=lvs/rf_cs_stage.lvsdb klayout -e -rm tools/gui_view.py
```

![Netlist Browser：綠色代表相符](img/g03_netlist_browser.png)

### 7.3 我們實際踩過的 LVS 錯誤

做這份教學時，LVS 並不是一次就通過。下面是真的遇到的問題，每一個都是很典型的錯誤：

| LVS 的症狀 | 原因 | 修法 |
|---|---|---|
| 抽出來的電路沒有電容，`rfin` 和 `vg` 合成同一條網路 | 電容沒有畫上極板層（FuseTop），Via 直接把上下兩層金屬接在一起，**電容被短路** | 照 PDK 參考佈局畫 FuseTop、CAP_MK、MIM_L_MK |
| 源極變成一條叫 `$I5` 的獨立網路 | 源極到接地環的繞線沒有真的接上 | 改用 Metal3 跳線＋兩端 Via2 |
| 佈局多出兩顆全接地的電晶體 | gLayout 自動加的 dummy，電路圖裡沒有 | 電路圖補上 Mdum |
| 電路圖那邊一顆元件都沒有 | 網表用了子電路呼叫 `XM1 …`，LVS 讀不懂 | 改用 Xschem 的 LVS 網表模式 |
| 電容「不符」，電路圖那邊面積是 0 | 參數名稱是 `c_width`／`c_length`，LVS 讀的是 `W`／`L` | 在網表裡改名 |
| 二極體的陽極是獨立網路 `$3` | 二極體的 P 井（LVPWELL）沒接地 | 用 Metal1 把 P+ 接觸接到接地環 |

> 第一個錯誤特別值得記住：**DRC 完全沒有抓到它**（短路的電容在規則上是合法的金屬和 Via），只有 LVS 抓得到。如果沒跑 LVS 就送廠，晶片回來量到的會是一條直通的線，而不是放大器。

---

## 8. 步驟 5：晶片頂層——探針 pad

電路方塊只有 49 µm × 11 µm，探針根本點不到。要量測，必須在外面加上 pad：

```bash
klayout -b -r tools/chip_top.py
```

![晶片頂層：左右是 GSG 射頻 pad，上下是直流 pad，外圈是 Metal5 地線環](img/l06_chip_nofill.png)

`chip_top.py` 把電路方塊放在 600 µm × 440 µm 的晶片正中間，加上：

| 項目 | 規格 | 量測時接什麼 |
|---|---|---|
| 左側 GSG pad（G-S-G 由上到下） | 60 µm × 60 µm，間距 100 µm | GSG 探針 → 網路分析儀 port 1（`rfin`） |
| 右側 GSG pad | 同上 | GSG 探針 → port 2（`rfout`） |
| `vg` pad（上） | 60 µm × 60 µm | 直流探針，經 bias tee 或直接給閘極偏壓 |
| `vd` pad（下） | 60 µm × 60 µm | 直流探針，給汲極偏壓 |
| 地線環 | Metal5，10 µm 寬 | 所有 G pad 與電路的地接在一起 |
| 射頻線 | Metal5，10 µm 寬 | 從 S pad 接到電容上極板 |
| 直流偏壓線 | Metal5，3 µm 寬；在電路端用 Via 疊到 Metal3 | — |

pad 由 Metal5 加上 **Pad 層**（保護層開窗，比金屬每邊內縮 4 µm）組成；沒有 Pad 層的地方，晶片表面蓋著絕緣保護層，探針接觸不到金屬。

> **給要上探針台的同學：**
> - GSG pad 的**間距（pitch）一定要和你們實驗室的探針一致**（常見 100 µm 或 150 µm），下線前先確認。
> - 這裡的 10 µm 射頻線沒有設計成 50 Ω 傳輸線，只是一段短連線。正式設計要把 pad 和連線一起做電磁模擬。
> - pad 本身有寄生電容。正式下線時通常會在同一顆晶片上多放 **open／short 去嵌入（de-embedding）結構**（同樣的 pad、只是中間開路或短路），量測後把 pad 的影響扣掉，才看得到電路本身的 S 參數。
> - 量測時先上直流：確認 vd 的電流和模擬的工作點相符，再接網路分析儀。電源記得設限流。

---

## 9. 步驟 6～8：seal ring、填充與最終簽核

### 9.1 Seal ring

```bash
klayout -b -r tools/add_sealring.py -rd input=layout/chip_top_nofill.gds \
        -rd output=layout/chip_top_seal.gds -rd w=600 -rd h=440
```

**Seal ring** 是沿著晶片邊緣、由每一層金屬和 Via 疊成的一道「牆」，切割晶圓時可以擋住裂痕，也防止濕氣從側面滲入。每一顆要下線的晶片都要有。這個腳本呼叫 PDK 自己的 seal ring 產生器（`libs.tech/klayout/tech/pymacros/sealring_cells`）。

![Seal ring（晶片左下角）](img/l07_sealring_corner.png)

### 9.2 密度與填充（fill）

先對還沒填充的晶片跑密度規則：

```bash
klayout -b -r tools/chip_top.py
klayout -b -r tools/add_sealring.py -rd input=layout/chip_top_nofill.gds -rd output=layout/chip_top_seal.gds -rd w=600 -rd h=440
bash tools/run_drc.sh layout/chip_top_seal.gds density
```

![填充前：Metal1～4 只有約 12 %，6 項違規](img/t06_chip_density.png)

晶圓廠要求每一層在整顆晶片上的**覆蓋率**在一定範圍內（例如金屬要大於 30 %、Poly2 大於 14 %）。因為化學機械研磨（CMP）會把晶圓磨平，如果某區域圖形太少，那裡會被磨得比較凹，影響上面每一層。我們的晶片大部分是空白，自然不合格。

解法是**填充（fill）**：在空白的地方自動放上不接任何電路的小方塊（dummy fill），把密度補上來：

```bash
klayout -b -r $PDK_ROOT/$PDK/libs.tech/klayout/tech/drc/filler_generation/fill_all.rb \
        -rd input=layout/chip_top_seal.gds -rd output=layout/chip_top.gds
```

![填充後的整顆晶片](img/l08_chip_filled.png)

![放大看：填充方塊會自動避開電路和繞線](img/l09_fill_zoom.png)

> **射頻電路要注意填充**：金屬填充方塊離電感、傳輸線、MIM 電容太近時，會增加寄生電容、改變電感值和 Q 值。正式的射頻設計會在這些元件上畫「禁止填充（fill block）」的區域，並把填充一起放進電磁模擬。這個範例的填充沒有特別處理，只用來示範流程。

### 9.3 最終簽核：主規則、密度、天線

送廠前對**最後要交出去的那個 GDS** 跑全部檢查：

```bash
bash tools/run_drc.sh layout/chip_top.gds main
bash tools/run_drc.sh layout/chip_top.gds density
bash tools/run_drc.sh layout/chip_top.gds antenna
sha256sum layout/chip_top.gds
```

![最終簽核：三項都 0 違規](img/t07_fill_signoff.png)

**天線規則（antenna rule）**是什麼？製程中蝕刻金屬時，電漿會讓金屬導線累積電荷。如果一條很長的金屬只接到電晶體的閘極（閘極氧化層很薄，本例只有 2.8 µm²），電荷沒地方去，就可能把氧化層打穿，晶片還沒出廠就壞了。規則 ANT.16_i_ANT.7 要求：

> Metal5 的側面積 ÷（閘極面積 + 2 × 二極體面積）＜ 400

本例的 vg 接了 60 µm 的 pad 和約 200 µm 長的 Metal5 偏壓線，第一次跑天線規則時比值是 **494，違規**。解法就是第 5.3 節那顆天線二極體：它給電荷一條流到基板的路，比值降到約 1383 ÷（2.8 + 2 × 2）≈ **203**，通過。汲極（vd）不需要，因為它本身就接在擴散區上。

最後的 `sha256sum` 是這個 GDS 的「指紋」：送廠時一併提供，對方可以確認收到的檔案和你檢查過的是同一個。（每次重新寫出 GDS，檔頭的時間戳記不同，指紋也會變。）

---

## 10. 送廠前檢查表

實際送廠（或送 MPW 共乘晶圓）時，主辦單位會有自己的規格，**一定要先讀他們的文件**。一般都會檢查下面這些：

| 項目 | 本教學的狀態 |
|---|---|
| 格式：GDSII，單一頂層 cell，名稱符合要求 | `chip_top.gds`，頂層 cell `chip_top` |
| 製程選項（variant／金屬層數／MIM 選項）和訂單一致 | variant D（5LM、11 kÅ、MIM B） |
| 晶片尺寸符合分配到的面積 | 600 µm × 440 µm |
| Seal ring（有些共乘服務會幫你加，要確認是否該自己加） | 已加（PDK 產生器） |
| 填充（有些服務會統一幫你填，要確認） | 已填（PDK 填充腳本） |
| DRC：主規則、密度、天線全部 0 違規 | ✔ |
| LVS 相符 | 電路方塊 ✔（頂層只多了 pad 與連線） |
| pad 清單與探針配置圖 | 第 8 節的表 |
| 檔案指紋（SHA-256） | `layout/chip_top.gds.sha256` |

---

## 11. 常見錯誤

| 狀況 | 原因與解法 |
|---|---|
| DRC 一大堆違規，而且都在 MIM 附近 | variant 選錯（例如畫的是 option B，卻用 `mim_option=A` 跑）。DRC、LVS、電路圖的 MIM model 三者要一致。 |
| LVS 抽不出電容 | 少了 FuseTop、CAP_MK 或 MIM_L_MK；或 variant 不對。 |
| LVS 抽不出二極體 | 少了 DIODE_MK 或 LVPWELL（這版 PDK 的 LVS 規則以 LVPWELL 作為 `diode_nd2ps` 的陽極）。 |
| LVS 的電路圖端沒有任何元件 | 網表不是用 LVS 模式產生（元件行是 `X…` 而不是 `M…`／`C…`）。用 `tools/run_lvs.sh`。 |
| 天線規則出現 `undefined method 'evaluate_nets'` | KLayout 太舊（0.30.0）。`run_drc.sh` 會自動改用 Windows 版 0.30.13；也可以把 WSL 的 KLayout 升級到 0.30.1 以上。 |
| 密度規則全部違規 | 還沒填充；或對錯檔案跑（要對 `chip_top.gds`，不是 `chip_top_seal.gds`）。 |
| `gen_fet.py` 執行失敗、找不到模組 | 要用 `tools/glayout-venv/python.exe`（Windows 的 conda 環境），不是 WSL 的 `python3`。 |
| 在 Magic 裡開 PDK 當掉（segmentation fault） | Ubuntu 套件的 Magic 8.3.105 太舊，跟這版 PDK 的技術檔不相容。本教學改用 KLayout 流程；要用 Magic 需另外安裝新版。 |

---

## 12. 一鍵跑完整個流程

熟悉每一步之後，可以用 `tools/flow.sh` 從頭到尾跑一次（約 1 分鐘）：

```bash
cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial
bash tools/flow.sh
```

它依序執行第 4～9 節的所有步驟，最後印出 `chip_top.gds` 的大小和 SHA-256。步驟 1（gLayout）只有在 `layout/m1_nfet.gds` 不存在時才會執行。

---

## 13. 練習

1. **改電容大小**：把 `assemble.py` 的 `SIDE = 10.0` 改成 7.0（約 100 fF），重跑 `flow.sh`。DRC 會過嗎？LVS 呢？要讓 LVS 通過，電路圖要改哪裡？
2. **故意不接源極**：把 `assemble.py` 第 3 段的源極跳線註解掉，跑 LVS，看報告怎麼描述這個錯誤。
3. **拿掉天線二極體**：註解掉二極體那一段（電路圖的 D1 也刪掉），重跑整個流程，看 ANT.16_i_ANT.7 的比值變成多少。
4. **改 pad 間距**：如果實驗室的探針是 150 µm pitch，`chip_top.py` 要改哪個參數？晶片高度還夠嗎？
5. **思考題**：為什麼汲極的偏壓線也接了 pad 和長金屬線，卻沒有天線問題？

---

## 附錄 A：重拍截圖、重做 PDF 與影片

```bash
cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial
klayout -z -r tools/render.py                     # 佈局圖片 img/l*.png（PDK 配色）
bash tools/shoot_layout.sh                         # 終端機、KLayout、Xschem 畫面（Xvfb 虛擬螢幕）
python3 tools/md2pdf.py GUIDE_Layout_DRC_WSL.md    # → .html / .pdf
python3 tools/make_video.py                        # → video/（微軟神經語音配音，需連網）
```

## 附錄 B：本教學的檔案

| 檔案 | 用途 |
|---|---|
| `tools/gen_fet.py` | 步驟 1：gLayout 產生 M1 |
| `tools/assemble.py` | 步驟 2：MIM、繞線、天線二極體、接腳 |
| `tools/run_drc.sh`、`tools/drc_summary.py` | DRC（main／density／antenna）與摘要 |
| `tools/make_bad.py` | 產生故意違規的佈局（DRC 練習） |
| `tools/run_lvs.sh`、`tools/lvs_netlist.tcl`、`tools/eval_params.py`、`tools/lvs_report.py` | LVS 與比對報告 |
| `tools/chip_top.py` | 晶片頂層：pad、地線環、繞線 |
| `tools/add_sealring.py` | 加 seal ring |
| `tools/flow.sh` | 一鍵跑完整流程 |
| `tools/gui_view.py` | 在 KLayout 開檔並套用 PDK 顏色、DRC／LVS 結果 |
| `xschem/rf_cs_stage.sch` | LVS 參考電路圖 |
| `layout/chip_top.gds` | 最終送廠檔 |
