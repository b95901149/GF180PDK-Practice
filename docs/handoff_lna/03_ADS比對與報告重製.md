# 03　ADS vs ngspice 一致性比對：重跑與報告重製

工作目錄：`<ROOT>\projects\rx5g_student\export\ads_lna\consistency\`。
完整測試計畫、根因分析和結論見同一個目錄的 **`TEST_PLAN.md`**。本文件只整理搬到新機器後要注意的地方。

ADS 只在 Windows 上，所以整個流程在 **Windows 主機**上跑。ngspice 用 Windows 版。

## 1. 前置

- 依 01 文件建好 ADS venv，並設定 `HPEESOF_DIR`、`HOME`、`PYTHONIOENCODING`、`$py`。
- ngspice：`ng_extract.py` 會依序找以下位置：
  1. 環境變數 `NGSPICE`
  2. `tools\conda-ngspice\...\ngspice_con.exe`
  3. `tools\Spice64\bin\ngspice_con.exe`
  4. PATH

  要指定版本時，這樣設定：

  ```powershell
  $env:NGSPICE = "<ROOT>\tools\Spice64\bin\ngspice_con.exe"
  ```

- PDK 模型：`<ROOT>\pdk\Chipathon2025\models_updated_2025.07.19\ngspice`。
- `bsim4\ng2ads_bsim4.py` 會讀 ADS 的 `BSIM4_Model` itemdef 檔，路徑寫死在 `ADS2025_Update1`。ADS 版本不同時，要改該檔第 22 行的 `AEL`。
- `build_ads_schematic.py` 會**刪掉重建** `tools\ads_mcp\workspaces\lna_rx5g_labeled_wrk`；加 `--bsim4` 時重建的是 `lna_rx5g_bsim4_wrk`。執行前要先關掉開著這兩個 workspace 的 ADS。

## 2. 重跑順序

```powershell
cd <ROOT>\projects\rx5g_student\export\ads_lna\consistency
& $py ng_extract.py                    # T0–T3：工作點、被動等效、bias-tee S3P、ngspice 參考
& $py ablation.py                      # T6：差距歸因
& $py build_ads_schematic.py           # T4/T7：S3P 版 ADS schematic + 網表 LVS（要印出 NETLIST DIFF OK）
& $py residual_check.py                # T5-b：殘差定位
& $py run_consistency.py               # T5：最終 S 參數比較、圖、out\results.json
& $py ng_noise.py                      # T9：ngspice .noise NF（2.345 dB）
& $py bsim4\ng2ads_bsim4.py            # ngspice 卡 → ADS BSIM4 BinModel
& $py bsim4\device_check.py            # T10：單顆電晶體
& $py bsim4\lna_bsim4.py               # T11/T12：BSIM4 文字網表
& $py build_ads_schematic.py --bsim4   # BSIM4 版 schematic + LVS
& $py bsim4\sim_schematic.py           # T11：模擬 schematic 產生的網表
& $py bsim4\make_figs.py               # fig\bsim4_*.png、fig\nf_*.png、out\nf_summary.json
```

### 判定基準

| 測試 | 預期 |
|---|---|
| T0 | 與 `../compare_summary.json` 差 < 0.001 dB |
| T5 | S11 0.022 dB／0.19°，S21 0.006 dB |
| T11 | S11 ≤ 0.00014 dB |
| T12 | NF 差 ≤ 0.063 dB（3.5 GHz 為 0.046 dB） |

注意：`bsim4\lna_bsim4.py` 會順便比對 `tools\ads_mcp\runs\lna_xyce_bsim4\lna_bsim4.net`。那份是**別人的檔案**，這包沒有附；找不到時，結果裡只會多一個 `error` 欄位，不影響其他結果。

## 3. ADS 讀 NF 的注意事項

- LNA 的 NF 要讀 `nf[2]`，也就是以 port 2 為輸出。`nf[1]` 是反方向，約 41 dB，不能用。`run_ads.py` 已經改成讀 `nf[2]`。
- S3P 流程的 NF 不含電晶體雜訊，只能用 BSIM4 流程的 NF。

## 4. 報告重製

報告的插圖都在 `fig\`：

| 圖檔 | 來源 |
|---|---|
| `ablation.png`、`sparam_overlay.png`、`delta_after_fix.png`、`bsim4_*.png`、`nf_*.png` | 腳本產生，重跑上面的流程就會更新 |
| `sch_ads_labeled.jpg`、`sch_ads_bsim4.jpg` | ADS schematic 視窗**手動截圖**。重建 workspace 後，在 ADS 開 `lna_lib` → `lna_tb` → schematic，按 View All，再截圖 |
| `sch_ads_old.png` | 舊版（修正前）的 schematic 截圖，已經無法重建，保留原圖 |
| `sch_ngspice_xschem.png` | Xschem 的 LNA 電路圖。VM 上可以用 `xschem print png ...` 重新輸出（見 02 文件） |

編譯：

```powershell
cd <ROOT>\projects\rx5g_student\export\ads_lna\consistency
<ROOT>\tools\tectonic\tectonic.exe report.tex      # → report.pdf（目前 8 頁）
```

- 字型是 Calibri 和 Microsoft JhengHei，只有 Windows 有。在 Linux 編譯時，要把 `report.tex` 第 4–5 行換成 Noto Sans／Noto Sans CJK TC。
- 第 5.1 節是橫向頁（pdflscape），放左右兩欄的電路圖對照。
- 報告的數字是手打在 `report.tex` 裡的，不會自動帶入。重跑後如果數字有變，要對照 `out\results.json`、`out\t9_noise.json`、`out\nf_summary.json` 手動更新。

## 5. 包內其他相關檔（`export/ads_lna/`）

| 檔案 | 說明 |
|---|---|
| `README_ADS.md` | ADS 複測包原始說明（Touchstone、網表、建議步驟） |
| `lna_pre.sp`、`lna_post.sp` | ngspice 原始網表，比對的基準 |
| `lna_*.s2p` | ngspice 結果的 Touchstone 檔 |
| `lna_ads_*.net` | 各版本 ADS 網表 |
| `gf180/` | 舊版 S3P 萃取卡（有偏壓錯誤，T3 說明了原因），保留作對照 |
| `lna_ngspice_ads_*.tex/.pdf` | 更早的比對報告（已被 `consistency/report.pdf` 取代） |
