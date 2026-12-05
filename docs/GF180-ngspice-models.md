# GF180MCU：從 PDK 到 ngspice 模型與製程檔

這份說明對照 [Gilbert Cell Mixer Design](https://www.landflier.com/projects/chip-design/gilbert-cell/) 的做法，說明 GlobalFoundries 180 nm MCU 開源 PDK 裡，哪些檔案負責電晶體模擬、哪些檔案負責版圖與寄生，以及製程檔能不能拿來代替電晶體模型。

本機已放好的模型在：

`D:\openPDK\pdk\Chipathon2025\models_updated_2025.07.19\ngspice\`

Gilbert cell 暫態就是用這組檔跑的（ngspice 47，typical corner）。

## 1. 網站實際在做的事

那份教學沒有從量測數據重新擬合一套 BSIM。它做的是：

1. 採用 GF180MCU 開源 PDK 裡原廠釋出的元件模型（文件編號 YI-141-SM064，檔名 `sm141064`）。
2. 換成 Boris Murmann Chipathon 2025 倉庫裡的更新版。更新來源是 Mabrains 的 `gf180mcu_fd_pr`，目的是讓指狀數 `nf` 可以當參數傳進去。
3. 用 Xschem 畫圖、ngspice 模擬、pygmid 做 gm/ID 尺寸。
4. 版圖另外用 gLayout / Magic。那一邊讀的是設計規則與層對應，不是這份 SPICE 模型。

原廠模型與更新版的差別，寫在模型目錄的 `README.md`：Mabrains 改過模型，讓 `nf` 可以參數化。網站也提醒，Magic 與 Xschem 對 `W` 和 `nf` 的定義曾經不一致；電氣結果以 SPICE 子電路怎麼把 `W`、`nf` 送進 BSIM 為準。

## 2. PDK 裡其實是兩套檔

| 類別 | 典型檔案 | 誰來讀 | 算出什麼 |
| --- | --- | --- | --- |
| 電晶體緊湊模型 | `sm141064.ngspice`、`design.ngspice`、`sm141064_mim.ngspice` | ngspice、Xschem | 電流、gm、電容、雜訊、corner |
| 製程與版圖規則 | Magic `.tech`、KLayout DRC/LVS、gLayout 的 `gf180` 規則 | Magic、KLayout、gLayout | 最小間距、層號、方塊電阻、單位電容、DRC |
| 既有單元版圖 | `libs.ref` 裡的標準元件、IO、SRAM | 數位流程、LVS | 多邊形，不是 I–V 曲線 |

開源安裝完成後，這兩套通常一起放在 `$PDK_ROOT/gf180mcuD/` 底下，例如 `libs.tech/ngspice` 與 `libs.tech/magic`。目錄放在一起，不代表可以互換。

網站的 `.envrc` 只設定：

```sh
export PDK_ROOT="/usr/local/share/pdk"
export PDK="gf180mcuD"
```

這是告訴工具「製程根目錄」與「要用五層金屬、頂金屬 1.1 µm 的 D 變體」。它不會把 `.tech` 轉成電晶體模型。

## 3. 一步一步接到 ngspice

### 步驟 1：拿到 PDK 裡的模型原文

Google / GlobalFoundries 的 `gf180mcu-pdk` 在原始元件庫 `gf180mcu_fd_pr` 提供 ngspice 模型。檔頭寫明製程是 0.18 µm、3.3 V / 6 V MCU，模型名稱包含：

- `nfet_03v3`、`pfet_03v3`：3.3 V MOS
- `nfet_06v0`、`pfet_06v0`：6 V MOS
- 二極體、電阻、MIM 電容、MOS 電容、efuse、BJT

3.3 V NMOS 的通道模型是 BSIM4（`level = 54`）。typical 區段裡這顆管子的閘氧化層電性厚度是：

```spice
+toxe    = 8e-009
+toxp    = 8e-009
+toxm    = 8e-009
```

也就是 8 nm。這是模型卡上的數字，給 BSIM 的電容與電流公式用。

### 步驟 2：換成網站指定的更新版

網站寫明不要直接用 PDK 內建那一份，而要用：

[bmurmann/Chipathon2025 的 `models_updated_2025.07.19/ngspice`](https://github.com/bmurmann/Chipathon2025/tree/main/models_updated_2025.07.19/ngspice)

這個目錄有四個模擬會讀的檔：

| 檔案 | 作用 |
| --- | --- |
| `design.ngspice` | 全域開關：蒙地卡羅、失配、閃爍雜訊 corner |
| `sm141064.ngspice` | 元件模型本體，約 1.3 MB，內含 typical / ff / ss / fs / sf |
| `sm141064_mim.ngspice` | MIM 電容 |
| `smbb000149.ngspice` | 另一組配套模型（BJT 等，視區段引用） |

`design.ngspice` 裡網站這類類比模擬常用的預設是「把統計關掉」，這樣工作點才重現得了：

```spice
.param
+  sw_stat_global = 0
+  sw_stat_mismatch = 0
+  mc_skew = 3
+  fnoicor = 0
```

`fnoicor = 0` 是抽取當時的閃爍雜訊；設成 1 才是最壞情況。失配項仍寫在子電路裡，但乘上 `sw_stat_mismatch` 之後是 0。

### 步驟 3：選 corner，把子電路掛上元件名

`sm141064.ngspice` 不是一個扁平的 `.model` 清單。`typical` 區段會再把別的區段拉進來：

```spice
.LIB typical
 .lib 'sm141064.ngspice' nfet_03v3_t
 .lib 'sm141064.ngspice' pfet_03v3_t
 .param rsh_nplus_u_m=60
 .param rsh_pplus_u_m=185
 .lib 'sm141064.ngspice' nfet_06v0_t
 .lib 'sm141064.ngspice' pfet_06v0_t
 .lib 'sm141064.ngspice' nfet_06v0_nvt_t
 .lib 'sm141064.ngspice' noise_corner
 .lib 'sm141064.ngspice' fets_mm
.ENDL
```

這裡有兩層：

- `nfet_03v3_t` 裡是 `.model nfet_03v3.x nmos level=54`，依 W、L 分 bin，加上擴散電阻用的方塊電阻 `rsh_nplus_u_m = 60` Ω/□。
- `fets_mm` 裡是給原理圖呼叫的子電路。更新版的 3.3 V NMOS 是：

```spice
.subckt nfet_03v3 d g s b w=1e-5 l=2.8e-7 nf=1 m=1
...
m0 d g s b nfet_03v3 w=w l=l ... nf=nf ... m=m
+delvto='mis_vth*sw_stat_mismatch' mulu0='1-mis_k*sw_stat_mismatch'
.ends nfet_03v3
```

Xschem 的符號用 `spiceprefix=X`，所以網表裡是 `X... nfet_03v3`，接腳順序是汲極、閘極、源極、基體。`W`、`L`、`nf` 由符號參數傳入，再原樣送進那顆 `m0`。

ff / ss / fs / sf 是另一組 `.LIB`，換的是模型卡與方塊電阻，不是另一套製程幾何。

### 步驟 4：測試電路只 include 這兩個檔

本機 Gilbert cell 網表的開頭就是網站這套接法：

```spice
.include D:/openPDK/pdk/Chipathon2025/models_updated_2025.07.19/ngspice/design.ngspice
.lib D:/openPDK/pdk/Chipathon2025/models_updated_2025.07.19/ngspice/sm141064.ngspice typical
```

元件實例只寫尺寸，不寫 Vth：

```spice
Xrf1 n1 rf_p tail 0 nfet_03v3 w=10u l=0.28u nf=5
Xlo1 if_p lo_p n1 0 nfet_03v3 w=20u l=0.28u nf=5
```

`L = 0.28 µm` 是這顆 3.3 V 元件的最小通道長度（模型卡 `lmin = 2.8e-7`）。網站的模擬欄沒有另外公布 L，RF 的 ft 約 7.7 GHz，對應的就是用最短通道。

### 步驟 5：gm/ID 筆記本用的是同一組模型掃出來的表

網站的尺寸是在 Jupyter 裡用 pygmid 查的，筆記本在他們的倉庫：

`src/jupyter_notebooks/gmId/sizing_Gilbert_cell.ipynb`

查表用的 `.mat` 不是製程檔，是先用上述 ngspice 模型把單管的 VGS、VDS、W、L、nf 掃過一遍之後存下來的。網站也寫了：查表結果會跟著產生 `.mat` 時用的 `nf` 變。所以 gm/ID 表、Xschem、ngspice 必須指向同一份 `sm141064.ngspice`。換回 PDK 原檔或改 corner，表上的 W 就對不到電晶體。

網站模擬欄（他們用這組模型跑出的工作點）是：

| 元件 | W | nf | Id | gm | gm/ID | VGS | VDS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RF | 10 µm | 5 | 50 µA | 0.55 mS | 11 | 0.83 V | 0.39 V |
| LO | 20 µm | 5 | 25 µA | 0.42 mS | 16 | 0.82 V | 2.23 V |

本機用同一份 typical 模型、尾電流 100 µA、RF 閘極共模 1.2 V，ngspice 直流解是：

| 元件 | Id | gm | gm/ID | VGS | VDS |
| --- | --- | --- | --- | --- | --- |
| RF | 50.0 µA | 0.549 mS | 11.0 | 0.823 V | 0.406 V |
| LO | 25.0 µA | （該次 log 未印） |  | 0.717 V | 2.12 V |

RF 的電流與 gm 和網站差在 0.2% 以內。LO 的 VGS 較低，是因為本機把 LO 共模設在 1.5 V，讓開關對切得動；模型檔沒有換。

另外做過一次單管檢查：VGS = 0.83 V、VDS = 0.39 V、W = 10 µm、L = 0.28 µm 時，`nf = 1` 與 `nf = 5` 的汲極電流都約 106 µA。在這份子電路裡，`W` 是總寬，`nf` 沒有再把電流乘上五倍。這和網站後來採用的 BSIM 約定一致，也是版圖產生器必須跟著走的約定。

## 4. 製程檔在哪一步出現

網站產生版圖的腳本是：

`src/python/Gilbert_mixer/Gilbert_mixer.py`

它做的是：

```python
from glayout import gf180
pdk_choice = gf180
sep_met1 = pdk_choice.get_grule("met1", "met1")["min_separation"]
```

`gf180` 這個物件是 gLayout 內建的對應 PDK：層名、最小線寬、最小間距、via 規則。腳本用這些數字決定金屬要隔多開、via 要多大，然後寫出 GDS。它沒有 `import` `sm141064.ngspice`，也不會解 BSIM。

Magic 的製程檔則負責另外三件事：

1. DRC：多邊形是否違反最小寬度與間距。
2. 元件辨識：哪一塊擴散加多晶矽要對上 `nfet_03v3`。
3. 寄生抽取：金屬方塊電阻、單位面積電容，變成網表裡的 R 與 C。

抽完之後的網表仍然要回到 ngspice，並再次 `.lib sm141064.ngspice typical`。寄生是製程檔給的，通道電流仍是模型卡給的。網站寫的 “PEX extracted Gilbert mixer” 就是這兩段接在一起。

## 5. 製程檔能不能直接拿來模擬、並對上電晶體模型

不能。製程檔裡沒有 BSIM 的電流公式，ngspice 也讀不懂 Magic `.tech` 或 gLayout 規則。

同一顆 RF 管，兩邊各自負責的量是：

| 想得到的結果 | 該讀的檔 | 製程檔能否單獨給出 |
| --- | --- | --- |
| Id、gm、gm/ID、VGS、VDS | `sm141064.ngspice` 的 `nfet_03v3` | 不能。本機 50 µA 與 0.549 mS 只在 include 模型之後出現 |
| 閃爍雜訊、失配 | `design.ngspice` 的 `fnoicor`、`sw_stat_mismatch`，以及模型裡的 `agauss` | 不能 |
| typical / ff / ss | `sm141064.ngspice` 的 `.LIB` 區段 | 不能。corner 是模型卡參數，不是 DRC 規則 |
| 金屬最小間距、via 疊法 | gLayout `gf180` 或 Magic `.tech` | 這才是製程檔的工作 |
| 連線寄生 R、C | Magic extract 用的方塊電阻與單位電容 | 可以抽出寄生，但抽完仍要接回電晶體模型才有增益 |
| 8 nm 氧化層 | 模型卡裡的 `toxe = 8e-9` | 製程說明裡也會出現氧化層厚度，那是同一製程的物理數。把它抄進 `.tech` 不會讓 Magic 算出 gm |

有一個容易混在一起的數：`typical` 區段裡的 `rsh_nplus_u_m = 60`。它是模型檔內部、給源汲擴散電阻子電路用的方塊電阻，單位 Ω/□。Magic tech 裡另有金屬與擴散的方塊電阻，給版圖抽取用。兩邊都來自這條製程線，但是兩個檔、兩套公式。改了 `.tech` 的方塊電阻，ngspice 的 `nfet_03v3` 電流不會跟著變；改了 `toxe` 或 Vth 的 bin，版圖 DRC 也不會變。

因此對電晶體模型的方式只有一種：用同一份 `design.ngspice` 與 `sm141064.ngspice typical`，下同樣的 W、L、nf 與偏壓，比對 Id 與 gm。製程檔只能用來檢查「版圖幾何和抽取寄生是否屬於同一個 gf180mcuD」。它不能重跑出網站那欄 0.55 mS。

## 6. 本機目前缺的製程檔

現在磁碟上有的是 Murmann 那份 ngspice 模型，以及用它跑出的 Gilbert cell 網表與頻譜。還沒有安裝完整的 `$PDK_ROOT/gf180mcuD/libs.tech/magic` 與 KLayout 規則檔。所以：

- 電晶體模擬已經能對上網站的 RF 工作點。
- 版圖 DRC、LVS、PEX 還沒有本機的製程檔可跑。
- OpenEMS 的平行板範例用的是真空，沒有讀 GF180 的金屬厚度與介電層。

若要讓抽取寄生和這顆電晶體模型屬於同一個製程，需要再裝 gf180mcuD 的 Magic / KLayout tech，抽取之後的網表仍 `.include` 現在這個 `models_updated_2025.07.19/ngspice` 目錄，而不是改回 PDK 壓縮包裡較舊、`nf` 不能參數化的那一份。
