# ngspice 操作教學：用 GF180 PDK 模擬 RX-5G LNA（Windows 版）

這份教學帶你在 Windows 上用 ngspice 跑一顆 3.5 GHz 低雜訊放大器（LNA）。你會依序做三件事：

1. 直流工作點（`op`）：確認電晶體偏壓是否正確。
2. S 參數（`sp`）：看輸入匹配 S11、增益 S21、輸出匹配 S22。
3. 雜訊指數（`.noise`）：算出 LNA 的 NF。

最後再學批次模式，把結果存成文字檔，讓 Python 或 Excel 畫圖。

做完之後，你在 3.5 GHz 應該得到下表的數字。和這張表對得上，就表示環境與操作都正確。

| 項目 | 預期值 |
|---|---|
| M1 汲極電流 Id | 3.563 mA |
| M1 轉導 gm | 21.51 mS |
| S11 | −14.51 dB |
| S21 | 6.51 dB |
| S22 | −2.18 dB |
| NF | 2.35 dB |

---

## 1. 準備環境

### 1.1 需要的軟體與檔案

| 項目 | 位置（以專案根目錄 `openPDK\` 為準） |
|---|---|
| ngspice-41（有視窗的版本） | `tools\Spice64\bin\ngspice.exe` |
| ngspice-41（命令列版本） | `tools\Spice64\bin\ngspice_con.exe` |
| GF180MCU 的 ngspice 模型 | `pdk\Chipathon2025\models_updated_2025.07.19\ngspice\` |
| 本教學的網表 | `docs\ngspice_tutorial\` |

ngspice 有兩個執行檔：

- `ngspice.exe`：有自己的視窗，可以打指令、畫圖，適合學習與除錯。
- `ngspice_con.exe`：在終端機（PowerShell）裡執行，適合一次跑很多網表（批次模式）。

先打開 PowerShell，確認 ngspice 可以執行。下面的指令會列出 ngspice 的檔案並印出版本：

```powershell
cd D:\clin\openPDK\openPDK
dir tools\Spice64\bin\ngspice*
tools\Spice64\bin\ngspice_con.exe -v
```

看到 `ngspice-41 : Circuit level simulation program` 就表示可以用了。

![檢查 ngspice 版本](img/s01_spice64_bin.png)

> 你的專案若放在別的磁碟或資料夾，把 `D:\clin\openPDK\openPDK` 換成你自己的路徑即可。本教學所有網表的 PDK 路徑都是「相對路徑」，只要資料夾結構不變，搬到哪裡都能跑。

### 1.2 教學資料夾內容

打開 `docs\ngspice_tutorial\`，裡面有三份網表，一份對應一個步驟：

| 檔案 | 內容 |
|---|---|
| `lna_1_op.cir` | 步驟一：直流工作點 |
| `lna_2_sp.cir` | 步驟二：S 參數 |
| `lna_3_noise.cir` | 步驟三：雜訊指數 |

![教學資料夾](img/s02_tutorial_folder.png)

三份網表的電路完全一樣，只有最後的 `.control` 區段（要做什麼分析）不同。

### 1.3 要模擬的電路

這是一顆電感源極退化（inductive source degeneration）的疊接（cascode）LNA：

- 輸入經 CIN、LG 到 M1 的閘極；LS 接在 M1 源極，和 LG、CEX 一起決定 50 Ω 輸入匹配。
- M2 疊在 M1 上面（cascode），提高增益與反向隔離。
- LD、CD、CC 組成輸出匹配；RBG 從 VB 給 M1 閘極偏壓。

![LNA 電路（xschem 繪製）](img/lna_schematic.png)

網表裡的電感不是理想電感，而是螺旋電感的等效模型（串聯 L、R，再加上對基板的電容與電阻）。電容是 PDK 的 MIM 電容 `cap_mim_2f0_m2m3_noshield`，RBG 是多晶矽電阻 `ppolyf_u_1k`，電晶體是 `nfet_03v3`（3.3 V NMOS，BSIM4 模型）。

---

## 2. 認識網表

用記事本打開 `lna_2_sp.cir`（在檔案上按右鍵 →「開啟檔案」→ 記事本）。一份 ngspice 網表由上到下分成四部分。

### 2.1 標題與 PDK 模型

![網表開頭：標題、PDK 模型](img/s03_notepad_top.png)

- 第一行一定是標題。ngspice 會把第一行當成電路名稱，不會當成元件。
- `*` 開頭的是註解。
- `.include` 讀入 `design.ngspice`，這個檔案設定 PDK 的全域參數（例如關閉 mismatch）。
- `.lib 檔名 段落名` 只讀入檔案裡的某一段：
  - `typical`：電晶體 typical corner（另有 `ff`、`ss`、`fs`、`sf`）
  - `mimcap_typical`：MIM 電容
  - `res_typical`：電阻
- 接著是螺旋電感的子電路 `.subckt ind_lg p1 p2 sub` … `.ends`。`Ls`、`Rs` 是串聯電感與電阻，`Cox`、`Rsi`、`Csi` 是對基板的寄生。

### 2.2 LNA 子電路

![LNA 子電路](img/s04_notepad_lna_subckt.png)

`.subckt lna rfin out vdd vb gnd` 定義 LNA 本體，接腳依序是輸入、輸出、電源、偏壓、地。裡面的元件名稱第一個字母決定元件種類：

| 開頭 | 元件 | 例子 |
|---|---|---|
| `R` | 電阻 | `Rm1g g1l m1_gi 4.345` |
| `C` | 電容 | `Ccinbp n1 gnd 2.5500e-14` |
| `L` | 電感 | `Ls p1 m 4.13262e-09` |
| `V` / `I` | 電壓源／電流源 | `Vdd vdd 0 1.8` |
| `X` | 子電路（PDK 元件都是子電路） | `Xm1 d1 m1_gi s1 gnd nfet_03v3 w=100u l=0.28u nf=10 m=2 ...` |

`Xm1` 這一行的意思：M1 的汲極、閘極、源極、基極分別接到 `d1`、`m1_gi`、`s1`、`gnd`；寬 100 µm、長 0.28 µm、10 根 finger、並聯 2 顆（m=2）。

後面的 `.subckt bias` 是偏壓電路，用電流鏡產生 LNA 需要的 VB。

### 2.3 電源、埠與分析指令

![網表結尾：電源、埠與 .control](img/s05_notepad_bottom.png)

- `Vdd vdd 0 1.8`：1.8 V 電源，`0` 是地。
- `Xlna rfin out vdd vb 0 lna`：把 LNA 子電路放進來。
- `V1 rfin 0 dc 0 ac 1 portnum 1 z0 50`：第 1 個 50 Ω 埠（輸入）。`portnum` 是 ngspice 做 S 參數時的埠編號，`z0` 是參考阻抗。
- `V2 out 0 ... portnum 2 z0 50`：第 2 個埠（輸出）。
- `.control` … `.endc` 之間是 ngspice 的指令稿：要跑哪種分析、要畫什麼、要印什麼。
- 最後一定要有 `.end`。

---

## 3. 啟動 ngspice

1. 到 `tools\Spice64\bin\`，雙擊 `ngspice.exe`。會出現下面的視窗：上面是輸出區，下面一行是指令輸入框，`ngspice 1 ->` 是提示符號。

   ![ngspice 剛啟動](img/s06_ngspice_start.png)

2. 在輸入框打 `cd`，切換到教學資料夾（注意：ngspice 裡路徑用斜線 `/`），按 Enter：

   ```text
   cd D:/clin/openPDK/openPDK/docs/ngspice_tutorial
   ```

   ![輸入 cd 指令](img/s07_type_cd.png)

> 為什麼要 `cd`？網表裡的 PDK 路徑是相對路徑（`../../pdk/...`），ngspice 會以「網表檔案所在的資料夾」為起點去找，所以模型本身不受目前資料夾影響。但 `source` 後面的檔名、以及 `wrdata` 存出來的檔案，都是相對於「目前資料夾」。先 `cd` 到教學資料夾，檔名可以打得短，輸出的資料也會留在教學資料夾裡。

---

## 4. 步驟一：直流工作點（op）

在輸入框打：

```text
source lna_1_op.cir
```

`source` 會讀入網表，並自動執行 `.control` 區段。這份網表的 `.control` 是：

```text
op
print v(vb) v(xlna.g1l) v(xlna.s1) v(xlna.d1) v(xlna.d2)
print @m.xlna.xm1.m0[id] @m.xlna.xm1.m0[gm]
print @m.xlna.xm2.m0[id] @m.xlna.xm2.m0[gm]
```

![工作點結果](img/s08_op_result.png)

怎麼讀這些名稱：

- `v(xlna.g1l)`：子電路 `xlna` 裡節點 `g1l` 的電壓。子電路裡的節點要用「實例名.節點名」指定。
- `@m.xlna.xm1.m0[id]`：元件內部參數。PDK 的 `nfet_03v3` 子電路裡，真正的 BSIM4 電晶體叫 `m0`，所以 M1 的完整名稱是 `m.xlna.xm1.m0`；`[id]` 是汲極電流，`[gm]` 是轉導。

| 量 | 結果 | 意義 |
|---|---|---|
| v(vb) = v(xlna.g1l) | 0.901 V | M1 閘極偏壓（RBG 上沒有直流電流，所以兩者相等） |
| v(xlna.s1) | 9.2 mV | M1 源極，經 LS 的小電阻接地 |
| v(xlna.d1) | 0.667 V | M1 汲極／M2 源極 |
| v(xlna.d2) | 1.769 V | M2 汲極，經 LD 接到 1.8 V |
| M1 Id | 3.563 mA | 整顆 LNA 的電流 |
| M1 gm | 21.51 mS | 決定增益與輸入匹配的實部 |

M1、M2 是疊接，所以電流相同。工作點先對了，後面的 S 參數和雜訊才有意義。

---

## 5. 步驟二：S 參數（sp）

```text
source lna_2_sp.cir
```

這份網表的 `.control`：

```text
sp lin 201 2.5g 4.5g
let s11db = db(S_1_1)
let s21db = db(S_2_1)
let s22db = db(S_2_2)
plot s11db s21db s22db ylabel 'dB' xlabel 'frequency (Hz)'
print frequency[100] s11db[100] s21db[100] s22db[100]
wrdata lna_sp.txt s11db s21db s22db
```

- `sp lin 201 2.5g 4.5g`：2.5～4.5 GHz 線性掃 201 點（每 10 MHz 一點）。
- `S_1_1`、`S_2_1`… 是 sp 分析產生的複數向量；`db()` 取 20·log10|S|。
- `print 向量[100]` 印出第 100 點（索引從 0 開始）。
- `wrdata` 把向量存成文字檔（第 7 節）。

執行後，ngspice 輸出區印出 3.5 GHz 的值（第 100 點 = 2.5 GHz + 100 × 10 MHz）：

![S 參數文字結果](img/s09_sp_text.png)

同時會跳出一個圖形視窗：

![S 參數曲線](img/s10_sp_plot.png)

怎麼看：

- **S11**（輸入反射）：越低越好。3.5 GHz 為 −14.5 dB，表示只有約 3.5 % 的功率被反射；最低點約在 3.7 GHz。一般 LNA 要求 S11 < −10 dB。
- **S21**（增益）：3.5 GHz 為 6.5 dB。低頻較高、隨頻率下降。
- **S22**（輸出反射）：−2.2 dB，輸出匹配較弱；這顆 LNA 的輸出接的是混頻器而不是 50 Ω，所以設計上沒有把 S22 壓低。

圖形視窗的小技巧：

- 在圖上按住滑鼠左鍵拖一個框，可以放大那一塊；
- 在圖上按一下左鍵，輸出區會印出游標位置的座標。

---

## 6. 步驟三：雜訊指數（noise）

```text
source lna_3_noise.cir
```

這份網表把兩個埠換成雜訊分析用的接法：

```text
Vs src 0 dc 0 ac 1
Rs src rfin 50
RL out 0 50 noisy=0
```

- `Vs`：輸入訊號源。
- `Rs`：50 Ω 源阻，它的熱雜訊就是 NF 定義裡的「參考雜訊」。
- `RL`：50 Ω 負載；`noisy=0` 表示負載不計雜訊（NF 只算 LNA 本身加進來的雜訊）。

`.control`：

```text
noise v(out) Vs lin 201 2.5g 4.5g
setplot noise1
let k = 1.380649e-23
let nf = 10*log10(1 + (inoise_spectrum^2 - 4*k*300.15*50) / (4*k*290*50))
plot nf ylabel 'NF (dB)' xlabel 'frequency (Hz)'
print frequency[100] nf[100]
wrdata lna_nf.txt nf
```

- `noise v(out) Vs ...`：以 `v(out)` 為輸出、`Vs` 為輸入做雜訊分析。
- ngspice 會產生兩組結果：`noise1`（隨頻率變化的雜訊頻譜）和 `noise2`（積分值）。`setplot noise1` 切到頻譜那一組。
- `inoise_spectrum` 是「等效到輸入端」的雜訊電壓（V/√Hz），裡面包含源阻 Rs 本身的熱雜訊 4kTRs。
- NF 的定義以 T0 = 290 K 的源阻為參考；電路溫度是 27 °C（300.15 K），所以公式寫成：

  NF = 10·log10( 1 + (inoise² − 4kT·Rs) / (4kT0·Rs) )

![雜訊文字結果](img/s11_noise_text.png)

![NF 曲線](img/s12_nf_plot.png)

3.5 GHz 的 NF 為 2.35 dB；NF 最低點約在 3.45 GHz，往高頻逐漸變差。

> **注意**：ngspice 的 `sp` 分析也可以加 `donoise` 參數直接算 NF，但在本專案使用的 ngspice-41 上，`sp` 算出的 NF（約 4.3 dB）和 `.noise` 不一致，經 ADS 交叉比對確認 `.noise` 才是對的（ADS 為 2.39 dB）。請用本節 `.noise` 的方法算 NF。

---

## 7. 批次模式與匯出資料

當你要改參數重跑很多次時，一直開視窗很慢。這時改用命令列版本 `ngspice_con.exe` 的批次模式（`-b`）：

```powershell
cd D:\clin\openPDK\openPDK\docs\ngspice_tutorial
chcp 65001
D:\clin\openPDK\openPDK\tools\Spice64\bin\ngspice_con.exe -b lna_2_sp.cir
```

- `chcp 65001` 把終端機切成 UTF-8，網表裡的中文註解才不會變亂碼。
- 批次模式不能畫圖，`plot` 會被略過（出現 `Warning: command 'plot' is not available during batch simulation`，這是正常的），但 `print` 和 `wrdata` 照常執行。
- 加上 `-o run.log` 可以把所有輸出存到檔案：`ngspice_con.exe -b -o run.log lna_2_sp.cir`。

![批次模式](img/s14_batch_mode.png)

`wrdata lna_sp.txt s11db s21db s22db` 會在教學資料夾產生 `lna_sp.txt`。用記事本打開：

![wrdata 匯出的資料](img/s13_wrdata_txt.png)

每一行是一個頻率點，欄位是「頻率、s11db、頻率、s21db、頻率、s22db」：每個向量前面都會重複一次頻率欄。用 Python 讀取的例子：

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

Excel 也可以直接開：「資料 → 從文字/CSV」，分隔符號選「空格」。

---

## 8. 常用互動指令

在 ngspice 視窗的輸入框可以直接打這些指令（跑完網表後最常用）：

| 指令 | 作用 |
|---|---|
| `source 檔名.cir` | 讀入並執行網表 |
| `display` | 列出目前這組結果裡有哪些向量 |
| `setplot` | 列出所有結果組（op1、sp1、noise1…），`setplot sp1` 切換 |
| `plot 向量 …` | 畫圖，例如 `plot db(S_1_1)` |
| `print 向量 …` | 印數值，例如 `print s21db[100]` |
| `let 新向量 = 運算式` | 計算新向量，例如 `let mag = mag(S_2_1)` |
| `wrdata 檔名 向量 …` | 把向量存成文字檔 |
| `show m.xlna.xm1.m0` | 列出 M1 的所有工作點參數（Vth、gds、Cgs…） |
| `listing` | 列出 ngspice 實際讀到的網表（檢查 .include 有沒有讀到） |
| `reset` | 清除上一次的分析結果 |
| `quit` | 離開 |

---

## 9. 練習

每做完一題，對照 3.5 GHz 的 S11、S21、NF，想想為什麼會這樣變化。

1. **改源極電感**：在 `.subckt ind_ls` 裡把 `Ls p1 m 5.59481e-10` 改成 `7e-10`，重跑步驟二。S11 的最低點往哪邊移？輸入阻抗的實部 ≈ gm·LS/Cgs，LS 變大會讓實部變大。
2. **改偏壓**：把 `Ib vdd33 ibias 0.0001`（100 µA）改成 `0.00008`，重跑步驟一到三。Id、gm、S21、NF 怎麼變？
3. **改 corner**：把 `.lib ... typical` 改成 `.lib ... ss`（慢速電晶體），看 S21 與 NF 的變化。
4. **改溫度**：在 `.control` 第一行加 `option temp=85`（並把 NF 公式裡的 300.15 改成 358.15），看 Id 與 NF 變多少。85 °C 時 M1 的 Id 約 3.62 mA。

---

## 10. 常見錯誤

| 訊息 | 原因與解法 |
|---|---|
| 找不到 `design.ngspice` 或 `sm141064.ngspice` | 網表被搬離 `docs\ngspice_tutorial\`，`../../pdk/...` 對不上。把網表放回原處，或把 `.include`／`.lib` 改成 PDK 的完整路徑。 |
| `lna_1_op.cir: No such file or directory` | 目前資料夾不對，或檔名打錯。用 `cd` 確認。 |
| `cd: too many args` | 路徑裡有空白。把路徑改成沒有空白的資料夾，或用引號包起來。 |
| 終端機中文變成亂碼 | 先執行 `chcp 65001`。 |
| `Warning: command 'plot' is not available during batch simulation` | 批次模式不能畫圖，正常現象；改看 `wrdata` 的輸出。 |
| 用 `meas sp ...` 時 ngspice 直接關閉 | 這版 Windows ngspice-41 在 sp 結果上做 `meas` 會當掉。改用 `print 向量[索引]` 取單點值。 |
| `unknown subckt: nfet_03v3` | `.lib ... typical` 那一行沒讀到。檢查路徑與段落名稱。 |

---

## 附錄 A：Xschem（Windows）安裝

> 狀態：**整理中**。Xschem 官方沒有提供 Windows 安裝檔，只提供 Linux 原始碼。Windows 上的做法是先安裝 MSYS2，再用 MSYS2 的 MinGW 編譯器與 Tcl/Tk 編譯 Xschem。下面的 A.1 已確認；A.2 之後要在本機實際編譯成功後才會補齊。

### A.1 安裝 MSYS2

1. 下載安裝檔 `msys2-x86_64-20261120.exe`（約 81 MB），來源：<https://www.msys2.org/>（GitHub `msys2/msys2-installer` 的 2026-11-20 release）。
2. 雙擊執行，安裝路徑使用預設的 `C:\msys64`（路徑不要有空白或中文）。
3. 安裝完成後會開啟 **MSYS2 UCRT64** 終端機。先更新套件：

   ```bash
   pacman -Suy
   ```

   若提示要關閉終端機，關掉後從開始功能表重新開啟「MSYS2 UCRT64」，再執行一次 `pacman -Suy`。

### A.2 編譯 Xschem（待補）

待本機編譯驗證後補上：需要的套件（gcc、make、tcl、tk、cairo 等）、取得原始碼、`./configure`、`make`、`make install`，以及在 Xschem 裡設定 ngspice 路徑（Simulation → Configure simulators and tools）。
