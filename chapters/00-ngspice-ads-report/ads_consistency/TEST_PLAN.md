# ngspice ↔ ADS 一致性測試計畫（RX-5G LNA，佈局前，GF180MCU typical / 27 °C）

## 目標

同一張 LNA 在 ngspice（GF180 BSIM4 + PDK 被動模型）與 ADS 2025（hpeesofsim）模擬時，曲線要能疊合；有差距時必須能指出是哪一個環節造成、差多少。

允收標準（2.5–4.5 GHz 全頻段，10 MHz 步階）：

| 量 | 允收 |
|---|---|
| \|S11\|、\|S21\|、\|S12\|、\|S22\| | \|ADS − ngspice\| ≤ 0.05 dB |
| ∠S11、∠S21 | ≤ 0.5° |
| NF | ≤ 0.1 dB（需 ADS 端有電晶體雜訊模型 → BSIM4，見 T8–T12） |

## 原則

1. **由下往上**：先確認工作點，再確認每顆元件，再確認網表拓樸，最後才比整體曲線。不在整體曲線上調參數去「湊」。
2. **單一事實來源**：`lna_pre.sp` 經 `lna_model.py` 攤平成一份元件清單，ADS 網表、ADS schematic、第三方節點解算器都由它產生，避免手抄。
3. **第三個參考**：用 Python 節點分析（MNA）解同一份線性電路。ADS 和 MNA 一致、但與 ngspice 不一致 → 問題在元件等效；ADS 和 MNA 不一致 → 問題在 ADS 端。
4. **歸因**：從舊設定出發一次只修一個因素（ablation），量出每個因素佔多少 dB。

## 測試項目

| 編號 | 名稱 | 方法 | 允收 / 判定 | 腳本 | 結果 |
|---|---|---|---|---|---|
| T0 | 環境基準 | ngspice-41（`tools/conda-ngspice`）重跑 `lna_pre.sp`，對 `compare_summary.json` | S 參數差 < 0.001 dB | `ng_extract.py` | PASS |
| T1 | 工作點 | ngspice `op`，記錄 M1/M2 Vg/Vd/Vs/Id/gm | 作為後續萃取的目標偏壓 | `ng_extract.py` | Id = 3.563 mA |
| T2 | 被動元件等效 | 每顆 PDK MIM / ppolyf 在 ngspice 單獨做 2-port，算 3.5 GHz 的等效 C、R、對地電容 | 與 ADS 使用值差 < 0.1 % | `ng_extract.py` | 舊值 CEX −5.1 %、CD −4.0 %、CC −2.0 %、RBG −2.8 %，RBG 漏了 0.42 fF×2 → 改用等效值 |
| T3 | 電晶體 S3P 萃取 | 理想 bias tee（1 H / 1 F）萃取 M1/M2 3-port；檢查萃取時的 `op` 等於 T1 | Id、Vd、Vs 與 T1 完全相同 | `ng_extract.py` | PASS（舊 S3P：port 50 Ω 吃 DC，M1 只有 1.63 mA，gm −32 %） |
| T4 | 網表拓樸 LVS | ADS schematic 產生的 netlist 與 `lna_model` 逐顆比對元件名、節點名、數值 | 0 差異 | `build_ads_schematic.py`（`NETLIST_DIFF.txt`） | PASS（舊網表 CEX、RBG 接在 Rm1g 的 FET 側） |
| T5 | 整體 S 參數 | ngspice vs MNA vs ADS（文字網表）vs ADS（schematic 網表） | 見允收標準 | `run_consistency.py` | PASS：S11 0.022 dB/0.19°，S21 0.006 dB/0.07° |
| T5-b | 殘差定位 | ngspice 逐步把 bias 網路、ppolyf、MIM 換成理想元件，看殘差落在哪 | 找出 > 0.01 dB 的來源 | `residual_check.py` | RBG 的 0.43 fF 氧化層電容在 g1l 諧振節點造成 0.05 dB；bias 網路 < 0.001 dB |
| T6 | 差距歸因 | 舊設定（V0）→ 修偏壓 → 修拓樸 → 修元件值 | V0 須重現舊 ADS 數字（±0.01 dB） | `ablation.py` | V0 與舊 ADS 一致到 0.001 dB |
| T7 | Schematic 可讀性 | 以 net label + 局部短線重繪，接線全部經自動衝突檢查 | 無長繞線；T4 PASS | `build_ads_schematic.py` | PASS |
| T8 | 雜訊 NF（ADS） | 讀 `nf[2]`（port 2 為輸出）；S3P 沒有電晶體雜訊，需 BSIM4 | — | `run_ads.py` | BSIM4：2.39 dB @3.5 GHz |
| T9 | NF（ngspice） | `.noise`（50 Ω 源阻、`noisy=0` 負載、T0 = 290 K）交叉驗證 `.sp` | `.sp` 與 `.noise` 一致 | `ng_noise.py` | `.noise` 2.35 dB；`.sp` 4.32 dB **錯** |
| T10 | 單顆 BSIM4 | ngspice 卡轉 ADS BinModel，理想 bias tee 下比 Id、gm、3-port S | Id/gm < 0.1 %；S ≤ 0.05 dB | `bsim4/ng2ads_bsim4.py`、`bsim4/device_check.py` | PASS（Id 1e-4 %、S 0.015 dB） |
| T11 | LNA BSIM4 | 文字網表與 ADS BSIM4 schematic 產生的網表，全頻段 S 參數 | 同 T5 | `bsim4/lna_bsim4.py`、`build_ads_schematic.py --bsim4`、`bsim4/sim_schematic.py` | PASS（S11 0.00014 dB） |
| T12 | NF 比對 | ADS BSIM4 `nf[2]` vs ngspice `.noise`，2.5–4.5 GHz | ≤ 0.1 dB | `bsim4/make_figs.py` | PASS（≤ 0.063 dB） |

## 已找到的根因（依影響大小）

1. **S3P 萃取偏壓錯誤**（S21 −2.7 dB 的主因）：`gf180/M1.cir` 用 `V… DC … portnum 1 z0 50` 同時給偏壓和當 port。ngspice 的 port 內含 50 Ω，DC 電流也流過它，所以 M1 實際偏在 Vd = 0.585 V、Vs = 0.091 V、Id = 1.63 mA（應為 3.56 mA），gm 從 21.5 mS 掉到 14.7 mS。改成理想 bias tee 後，萃取工作點與 LNA 完全一致。
2. **CEX、RBG 接錯節點**：舊 schematic 用座標拉長線，ADS 會把落在 pin 上的線端點接起來；最終模擬網表 CEX/RBG 接在 Rm1g 的 FET 側（m1_gi），ngspice 是接在 g1l。
3. **被動元件值**：MIM 模型含周長電容，PDK 等效值比面積公式大 0.3–5 %；ppolyf 有端點電阻與兩顆氧化層電容。
4. 舊報告「Touchstone 是單一工作點、ngspice 是大訊號 BSIM」的解釋不成立：ngspice `.sp` 本身也是在工作點線性化的小訊號分析，偏壓正確時兩者應該一致（T5 已證實）。

## 雜訊結論（T8、T9、T12）

- **更正**：之前說 ADS 的 NF 約 41 dB，那是讀到 `nf[1]`（以 port 1 為輸出，即反方向）。LNA 的 NF 是 `nf[2]`。`run_ads.py` 已改讀 `nf[2]`。
- ADS BSIM4 `nf[2]` = 2.39 dB，ngspice `.noise` = 2.35 dB（3.5 GHz），全頻段差 ≤ 0.063 dB，PASS。把偏壓電路換成理想源，`.noise` 結果不變。
- ngspice-41 `.sp` 的 NF（4.32 dB）與同一個 ngspice 的 `.noise` 不符，是 `.sp` 雜訊計算的問題；NF 基準改用 `.noise`。`.noise` 若以 T = 300 K 為源阻基準是 2.28 dB，與原機紀錄 pre 2.27 dB 接近。
- S3P 流程的 `nf[2]`（1.55 dB）只含被動元件雜訊，不可用。
- 剩下約 0.045 dB 的 ADS–ngspice 差（兩邊都是 tnoimod=0、同一張卡）未再追，在允收內。

## BSIM4 版本（T10、T11）

- 模型：`bsim4/ng2ads_bsim4.py` 把 `sm141064.ngspice` 的 `nfet_03v3_t`（16 bin）轉成 `bsim4/out/nfet_03v3_bsim4_ads.net`（ADS BSIM4 + BinModel）。
- ADS schematic：`build_ads_schematic.py --bsim4` 建 `tools/ads_mcp/workspaces/lna_rx5g_bsim4_wrk`，M1/M2 為 `BSIM4_NMOS`，模型用 NetlistInclude；擺放與 S3P 版相同，網表比對 0 差異。
- 結果：S 參數與 ngspice 差 ≤ 0.00014 dB（S3P 流程 0.022 dB），所以 S3P 流程的殘差是萃取／內插造成。`tools/ads_mcp/runs/lna_xyce_bsim4` 的 Xyce 卡版本差 0.79 dB，原因是舊被動值，不是模型。

## 重跑方式

在 `projects/rx5g_student/export/ads_lna/consistency/` 下，用 ADS 內建 Python 的 venv：

```powershell
$env:HPEESOF_DIR = "C:\Program Files\Keysight\ADS2025_Update1"
$py = "D:\clin\openPDK\openPDK\tools\ads_mcp\.venv\Scripts\python.exe"
& $py ng_extract.py           # T0–T3：工作點、被動等效、bias-tee S3P、ngspice 參考
& $py ablation.py             # T6：歸因
& $py build_ads_schematic.py  # T4/T7：重畫 ADS schematic、產生 netlist、LVS 比對
& $py residual_check.py       # T5-b
& $py run_consistency.py      # T5：最終比較、圖、results.json
& $py ng_noise.py             # T9：ngspice .noise NF
& $py bsim4\ng2ads_bsim4.py   # ngspice 卡 → ADS BSIM4 BinModel
& $py bsim4\device_check.py   # T10
& $py bsim4\lna_bsim4.py      # T11/T12（文字網表）
& $py build_ads_schematic.py --bsim4   # BSIM4 schematic + LVS 比對
& $py bsim4\sim_schematic.py  # T11：模擬 schematic 產生的網表
& $py bsim4\make_figs.py      # BSIM4／NF 圖
```

`build_ads_schematic.py` 會重建 `tools/ads_mcp/workspaces/lna_rx5g_labeled_wrk`（加 `--bsim4` 則是 `lna_rx5g_bsim4_wrk`），執行前要先關閉開著該 workspace 的 ADS。
