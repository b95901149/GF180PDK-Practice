# GF180PDK 實作練習

> 用開源工具鏈（**Xschem · ngspice · KLayout · Magic/Netgen**）和 GlobalFoundries 0.18 µm **GF180MCU 開源 PDK**，從電路圖一路做到 DRC／LVS 都通過的 GDS。
> 6 份圖文教材、6 支配音影片、可重跑的腳本。
> 🌐 課程網頁：**https://b95901149.github.io/GF180PDK-Practice/**

## ⚠️ 先說清楚：這是怎麼做出來的

- 整個專案（環境建置、電路設計、佈局、模擬、教材、影片）是由 **Claude Code（Claude Opus 5.5，Medium 推理強度）** 協助建置與自動開發。
- repo 作者**沒有太多佈局與電路設計經驗**，工作是**審核 AI 產出的東西**，再決定下一步。
- 所以目標是**熟悉整套工具鏈**，以及展示「開源 PDK ＋ AI 助手」讓入門變得多容易；**不是**要做高性能的晶片。書中的 LNA、混頻器等規格與數據是學習範例，不保證可量產、也未經過實際流片與量測。
- 教學對象：修過基礎微波系統導論、但沒有太多量測與 EDA 經驗的學生。

## PDK 到底有多好上手？

| | |
|---|---|
| ![sweep](assets/img/c1_sweep.png) | ![tb](assets/img/c1_tb.png) |
| **一行指令查電晶體參數**（ch1）：從 60 個元件的目錄挑出 `nfet_03v3`，直接掃 Id–Vgs。 | **畫圖即模擬**（ch1）：Xschem 內建 PDK 元件符號，畫完就能網表、跑 ngspice。 |
| ![layout](assets/img/c2_layout.png) | ![lvs](assets/img/c2_lvs.png) |
| **參數化元件佈局**（ch2）：用腳本產生電晶體，加 GSG pad 與 MIM 電容。 | **DRC／LVS 自動檢查**（ch2）：規則檔現成，LVS 一行比對通過。 |

## 一路走到整顆晶片

| | |
|---|---|
| ![block](assets/img/c4_block.png) | ![chip4](assets/img/c4_chip.png) |
| **接收前端系統**（ch4）：LNA → 混頻器 ← VCO／LO 緩衝器，1.86 × 1.50 mm。 | **全晶片佈局**（ch4）：含 seal ring 與金屬填充。 |
| ![gain](assets/img/c3_gain.png) | ![corners](assets/img/c5_corners.png) |
| **LNA 設計**（ch3）：手算起點 → 最佳化 → 佈局後修正。 | **v2 改善**（ch5）：15 個製程角的佈局後模擬。 |
| ![esd](assets/img/c5_esd.png) | ![chip5](assets/img/c5_chip.png) |
| **RF 輸入 ESD 保護**（ch5）。 | **v2 全晶片**（ch5）：全晶片 LVS match。 |
| ![](assets/img/c6_fp.png) | ![](assets/img/c6_chip.png) |
| **v3 平面規劃**（ch6）：2.79 → 2.19 mm²。 | **v2 與 v3 同比例佈局**（ch6）：LVS match。 |
| ![](assets/img/c7_chip.png) | ![](assets/img/c7_hbm.png) |
| **v3 與 v3.1**（ch7）：2.19 → 1.993 mm²。 | **HBM**（ch7）：依實際佈局重算，RF 焊墊仍有 9 V。 |

## 課程內容

| 章 | 主題 | 教材 | 影片 |
|---|---|---|---|
| ch0 | 起點報告：ngspice 模擬 ↔ ADS 一致性比對 | [md](chapters/00-ngspice-ads-report/GUIDE_ngspice_LNA.md) · [pdf](chapters/00-ngspice-ads-report/GUIDE_ngspice_LNA.pdf) · [比對報告](chapters/00-ngspice-ads-report/ads_consistency/report.pdf) | [▶ YouTube](https://youtu.be/Z3XDuYYxHmo) |
| ch1 | PDK 元件導覽與 Xschem 繪圖 | [md](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.md) · [pdf](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.pdf) | [▶ YouTube](https://youtu.be/1cRDTIwkcOw) |
| ch2 | 佈局、DRC 與 LVS，到送廠 GDS | [md](chapters/02-layout-drc-lvs/GUIDE_Layout_DRC_WSL.md) · [pdf](chapters/02-layout-drc-lvs/GUIDE_Layout_DRC_WSL.pdf) | [▶ YouTube](https://youtu.be/N-MNAevWBaY) |
| ch3 | RX-5G LNA 設計實戰 | [md](chapters/03-lna-design/GUIDE_LNA_Design.md) · [pdf](chapters/03-lna-design/GUIDE_LNA_Design.pdf) | [▶ YouTube](https://youtu.be/4gvlmiyZvYQ) |
| ch4 | RX-5G 接收前端系統專案（12 步） | [md](chapters/04-rx5g-system/GUIDE_RX5G_System.md) · [pdf](chapters/04-rx5g-system/GUIDE_RX5G_System.pdf) | [▶ YouTube](https://youtu.be/UiMsoICPFAQ) |
| ch5 | 改善計畫：七個問題到 v2 晶片 | [md](chapters/05-rx5g-improve/GUIDE_RX5G_Improve.md) · [pdf](chapters/05-rx5g-improve/GUIDE_RX5G_Improve.pdf) | [▶ YouTube](https://youtu.be/5IbNAnoHK3Y) |
| ch6 | v3：補增益、算雜訊、加箝位、縮面積 | [md](chapters/06-rx5g-v3/GUIDE_RX5G_v3.md) · [pdf](chapters/06-rx5g-v3/GUIDE_RX5G_v3.pdf) | （影片待製作） |
| ch7（beta） | v3.1：2.0 mm²、把箝位畫進佈局、量 LO 輸出 | [md](chapters/07-rx5g-v31/GUIDE_RX5G_v31.md) · [pdf](chapters/07-rx5g-v31/GUIDE_RX5G_v31.pdf) | （影片待製作） |

建議順序 ch1 → ch2 → ch3 → ch4 → ch5 → ch6 → ch7；ch0 是整件事的起點，想先確認「開源模擬可不可信」可先讀。

## Claude 資源耗用

ch1–ch5 教材由一個連續的 Claude Opus 5.5 對話完成（2026-12-04 20:14 → 12-05 10:57，UTC+8）：

| 章 | 呼叫次數 | 輸出 tokens | 寫入快取 | 讀取快取 |
|---|--:|--:|--:|--:|
| ch1 | 112 | 129,994 | 316,381 | 26,016,005 |
| ch2 | 106 | 148,536 | 260,314 | 50,997,732 |
| ch3 | 33 | 64,287 | 118,922 | 22,541,957 |
| ch4 | 113 | 123,436 | 316,433 | 82,252,733 |
| ch5 | 407 | 394,594 | 901,230 | 92,309,650 |
| **合計** | **771** | **860,847** | **1,913,280** | **274,118,077** |

**換算成 Claude API 等值金額與推估實際花費**（Opus 5.5 牌價：輸入 $4／輸出 $20／快取寫入 $8（1 小時）／快取讀取 $0.20，每百萬 tokens；作者實測訂閱價值約為月費的 35–40 倍，故實際花費 ≈ API 等值 ÷ 35–40；新台幣以 1 USD ≈ NT$32 假設匯率換算）：

| 章 | API 等值 | 推估實際花費（USD／NT$） | 占 $100 月費 |
|---|--:|--:|--:|
| ch1 | $10.34 | $0.26–0.30（NT$8–9） | 約 0.3% |
| ch2 | $15.25 | $0.38–0.44（NT$12–14） | 約 0.4% |
| ch3 | $6.75 | $0.17–0.19（NT$5–6） | 約 0.2% |
| ch4 | $21.45 | $0.54–0.61（NT$17–20） | 約 0.5% |
| ch5 | $33.57 | $0.84–0.96（NT$27–31） | 約 0.9% |
| ch6（多模型，見下） | $18.22 | $0.46–0.52（NT$15–17） | 約 0.5% |
| ch7（多模型，見下） | $14.61 | $0.37–0.42（NT$12–13） | 約 0.4% |
| **ch1–ch7 合計** | **$120.18** | **$3.00–3.43（NT$96–110）** | **3.0–3.4%** |
| RX-5G 前置設計（估算，約等於一次 ch4） | ~$21.45 | ~$0.54–0.61（NT$17–20） | ~0.5% |
| **含估算總計** | **~$141.63** | **~$3.54–4.05（NT$113–129）** | **~3.5–4.0%** |

ch6 起改成多模型分工：Opus 5.5 主筆（計畫、佈局、報告、網頁）；Fable 5.2 medium 審核計畫書、初版平面圖與初版佈局；Sonnet 5.5 撰寫並執行模擬自動化與出圖；Haiku 5.5 批次跑佈局後驗證。ch6 的 API 等值：Opus $8.07、Fable $5.46、Sonnet $4.62、Haiku $0.07（各依其牌價）。實測：做 ch6 期間帳號每週用量（所有模型）由 69% 升到約 71%。ch7 同樣分工：Opus $9.80、Fable $3.83、Sonnet $0.94、Haiku $0.04（合計 $14.61，統計到網站更新前）；每週用量由 71% 升到約 72%。

5 小時視窗檢查（[tools/claude_windows.py](tools/claude_windows.py)）：ch1–ch5 落在 3 個視窗（第 3 個只是收尾），最重的一個約 $59 API 等值，約占訂閱每週價值的 6–7%，用量合理。以上都是估計，不是帳單；ch0 與 RX-5G 前置設計沒有對話紀錄，RX-5G 一列為估算值。方法、欄位意義與限制見 [docs/USAGE.md](docs/USAGE.md)；統計腳本 [tools/claude_usage.py](tools/claude_usage.py)。

## 自己動手

1. 安裝 WSL Ubuntu 與工具：[docs/INSTALL.md](docs/INSTALL.md)。
2. PDK 說明：[docs/GF180-ngspice-models.md](docs/GF180-ngspice-models.md)。
3. 從 [ch1](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.md) 開始。各章 `tools/` 有產圖與資料的腳本。

## Repo 結構

```
index.html, site-data.js     課程網頁（GitHub Pages）
chapters/00..05-*/           各章教材（md/pdf/html）、img、data、tools、字幕 srt
assets/img/                  README 與網頁用的精選圖
docs/                        INSTALL、PDK 筆記、USAGE、PLAN、交接包說明
youtube/                     上傳輔助頁與準備腳本（mp4 不進版控）
tools/                       claude_usage.py、build_site_data.py
```

影片檔（mp4）放在 YouTube，不放在 repo；網頁用內嵌播放。

## 授權與免責

- 本 repo 的文字、圖與腳本：見 [LICENSE](LICENSE)。
- GF180MCU PDK、Xschem、ngspice、KLayout 等屬各自作者與授權，這裡只引用與示範。
- 內容由 AI 產生並經作者審核，可能有錯；請以實際製程文件與規則為準。
