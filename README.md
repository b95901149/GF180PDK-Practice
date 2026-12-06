# GF180PDK 實作練習 · GF180PDK Practice

> 用開源工具鏈（**Xschem · ngspice · KLayout · Magic/Netgen**）和 GlobalFoundries 0.18 µm **GF180MCU 開源 PDK**，從電路圖一路做到 DRC／LVS 都通過的 GDS。
> 8 份圖文教材（中文＋英文）、配音影片（中文）、可重跑的腳本。
> 🌐 課程網頁：**https://b95901149.github.io/GF180PDK-Practice/**（右上角可切換 English）
>
> From schematic to a DRC/LVS-clean GDS with open-source tools (**Xschem · ngspice · KLayout · Magic/Netgen**) and the GlobalFoundries 0.18 µm **GF180MCU open PDK**.
> 8 illustrated guides (Chinese + English), narrated videos (Chinese), and scripts you can rerun.
> 🌐 Course site: **https://b95901149.github.io/GF180PDK-Practice/?lang=en** (switch language at the top right)

## ⚠️ 先說清楚：這是怎麼做出來的 · How this was made

- 整個專案（環境建置、電路設計、佈局、模擬、教材、影片）是由 **Claude Code（Claude Opus 5.5，Medium 推理強度）** 協助建置與自動開發。
- repo 作者**沒有太多佈局與電路設計經驗**，工作是**審核 AI 產出的東西**，再決定下一步。
- 所以目標是**熟悉整套工具鏈**，以及展示「開源 PDK ＋ AI 助手」讓入門變得多容易；**不是**要做高性能的晶片。書中的 LNA、混頻器等規格與數據是學習範例，不保證可量產、也未經過實際流片與量測。
- 教學對象：修過基礎微波系統導論、但沒有太多量測與 EDA 經驗的學生。

<!-- -->

- The whole project (environment setup, circuit design, layout, simulation, guides, videos) was built and developed with **Claude Code (Claude Opus 5.5, medium reasoning effort)**.
- The repo author **has little layout and circuit design experience**; the author's job is to **review what the AI produces** and decide the next step.
- The goal is to **learn the whole tool chain** and show how easy an "open PDK + AI assistant" makes getting started, **not** to build a high-performance chip. Specs and data for the LNA, mixer and so on are learning examples: not production-ready, never taped out or measured.
- Audience: students who have taken an introductory microwave systems class but have little measurement or EDA experience.
- The English guides are translations of the Chinese originals, made with Claude; where they differ, the Chinese version is authoritative.

## PDK 到底有多好上手？· How easy is the PDK?

| | |
|---|---|
| ![sweep](assets/img/c1_sweep.png) | ![tb](assets/img/c1_tb.png) |
| **一行指令查電晶體參數**（ch1）：從 60 個元件的目錄挑出 `nfet_03v3`，直接掃 Id–Vgs。<br>**Transistor parameters in one command** (ch1): pick `nfet_03v3` from a catalog of 60 devices and sweep Id–Vgs. | **畫圖即模擬**（ch1）：Xschem 內建 PDK 元件符號，畫完就能網表、跑 ngspice。<br>**Draw and simulate** (ch1): Xschem has the PDK symbols built in; netlist and run ngspice as soon as you finish drawing. |
| ![layout](assets/img/c2_layout.png) | ![lvs](assets/img/c2_lvs.png) |
| **參數化元件佈局**（ch2）：用腳本產生電晶體，加 GSG pad 與 MIM 電容。<br>**Parameterized layout** (ch2): generate transistors from a script, add GSG pads and a MIM capacitor. | **DRC／LVS 自動檢查**（ch2）：規則檔現成，LVS 一行比對通過。<br>**Automatic DRC/LVS** (ch2): the rule decks come ready; LVS passes with one command. |

## 一路走到整顆晶片 · All the way to a full chip

| | |
|---|---|
| ![block](assets/img/c4_block.png) | ![chip4](assets/img/c4_chip.png) |
| **接收前端系統**（ch4）：LNA → 混頻器 ← VCO／LO 緩衝器，1.86 × 1.50 mm。<br>**Receiver front end** (ch4): LNA → mixer ← VCO/LO buffer, 1.86 × 1.50 mm. | **全晶片佈局**（ch4）：含 seal ring 與金屬填充。<br>**Full-chip layout** (ch4): with seal ring and metal fill. |
| ![gain](assets/img/c3_gain.png) | ![corners](assets/img/c5_corners.png) |
| **LNA 設計**（ch3）：手算起點 → 最佳化 → 佈局後修正。<br>**LNA design** (ch3): hand-calculated start → optimization → post-layout fixes. | **v2 改善**（ch5）：15 個製程角的佈局後模擬。<br>**v2 improvements** (ch5): post-layout simulation over 15 process corners. |
| ![esd](assets/img/c5_esd.png) | ![chip5](assets/img/c5_chip.png) |
| **RF 輸入 ESD 保護**（ch5）。<br>**ESD protection at the RF input** (ch5). | **v2 全晶片**（ch5）：全晶片 LVS match。<br>**v2 full chip** (ch5): full-chip LVS match. |
| ![](assets/img/c6_fp.png) | ![](assets/img/c6_chip.png) |
| **v3 平面規劃**（ch6）：2.79 → 2.19 mm²。<br>**v3 floorplan** (ch6): 2.79 → 2.19 mm². | **v2 與 v3 同比例佈局**（ch6）：LVS match。<br>**v2 and v3 at the same scale** (ch6): LVS match. |
| ![](assets/img/c7_chip.png) | ![](assets/img/c7_hbm.png) |
| **v3 與 v3.1**（ch7）：2.19 → 1.993 mm²。<br>**v3 and v3.1** (ch7): 2.19 → 1.993 mm². | **HBM**（ch7）：依實際佈局重算，RF 焊墊仍有 9 V。<br>**HBM** (ch7): recomputed from the drawn layout, the RF pad still reaches 9 V. |

## 課程內容 · Chapters

| 章 Ch. | 主題 Topic | 中文教材 Chinese | English | 影片 Video (zh) |
|---|---|---|---|---|
| ch0 | 起點報告：ngspice 模擬 ↔ ADS 一致性比對<br>Starting report: ngspice vs. ADS consistency | [md](chapters/00-ngspice-ads-report/GUIDE_ngspice_LNA.md) · [pdf](chapters/00-ngspice-ads-report/GUIDE_ngspice_LNA.pdf) · [比對報告 report](chapters/00-ngspice-ads-report/ads_consistency/report.pdf) | [md](chapters/00-ngspice-ads-report/GUIDE_ngspice_LNA.en.md) · [pdf](chapters/00-ngspice-ads-report/GUIDE_ngspice_LNA.en.pdf) | [▶ YouTube](https://youtu.be/Z3XDuYYxHmo) |
| ch1 | PDK 元件導覽與 Xschem 繪圖<br>PDK device tour and Xschem schematics | [md](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.md) · [pdf](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.pdf) | [md](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.en.md) · [pdf](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.en.pdf) | [▶ YouTube](https://youtu.be/1cRDTIwkcOw) |
| ch2 | 佈局、DRC 與 LVS，到送廠 GDS<br>Layout, DRC and LVS, to a tape-out GDS | [md](chapters/02-layout-drc-lvs/GUIDE_Layout_DRC_WSL.md) · [pdf](chapters/02-layout-drc-lvs/GUIDE_Layout_DRC_WSL.pdf) | [md](chapters/02-layout-drc-lvs/GUIDE_Layout_DRC_WSL.en.md) · [pdf](chapters/02-layout-drc-lvs/GUIDE_Layout_DRC_WSL.en.pdf) | [▶ YouTube](https://youtu.be/N-MNAevWBaY) |
| ch3 | RX-5G LNA 設計實戰<br>RX-5G LNA design in practice | [md](chapters/03-lna-design/GUIDE_LNA_Design.md) · [pdf](chapters/03-lna-design/GUIDE_LNA_Design.pdf) | [md](chapters/03-lna-design/GUIDE_LNA_Design.en.md) · [pdf](chapters/03-lna-design/GUIDE_LNA_Design.en.pdf) | [▶ YouTube](https://youtu.be/4gvlmiyZvYQ) |
| ch4 | RX-5G 接收前端系統專案（12 步）<br>RX-5G receiver front-end project (12 steps) | [md](chapters/04-rx5g-system/GUIDE_RX5G_System.md) · [pdf](chapters/04-rx5g-system/GUIDE_RX5G_System.pdf) | [md](chapters/04-rx5g-system/GUIDE_RX5G_System.en.md) · [pdf](chapters/04-rx5g-system/GUIDE_RX5G_System.en.pdf) | [▶ YouTube](https://youtu.be/UiMsoICPFAQ) |
| ch5 | 改善計畫：七個問題到 v2 晶片<br>Improvement plan: seven issues to the v2 chip | [md](chapters/05-rx5g-improve/GUIDE_RX5G_Improve.md) · [pdf](chapters/05-rx5g-improve/GUIDE_RX5G_Improve.pdf) | [md](chapters/05-rx5g-improve/GUIDE_RX5G_Improve.en.md) · [pdf](chapters/05-rx5g-improve/GUIDE_RX5G_Improve.en.pdf) | [▶ YouTube](https://youtu.be/5IbNAnoHK3Y) |
| ch6 | v3：補增益、算雜訊、加箝位、縮面積<br>v3: recover gain, compute noise, add a clamp, shrink the die | [md](chapters/06-rx5g-v3/GUIDE_RX5G_v3.md) · [pdf](chapters/06-rx5g-v3/GUIDE_RX5G_v3.pdf) | [md](chapters/06-rx5g-v3/GUIDE_RX5G_v3.en.md) · [pdf](chapters/06-rx5g-v3/GUIDE_RX5G_v3.en.pdf) | [▶ YouTube](https://youtu.be/KklO-6KZdfg) |
| ch7 | v3.1：2.0 mm²、把箝位畫進佈局、量 LO 輸出<br>v3.1: 2.0 mm², the clamp in the layout, LO output | [md](chapters/07-rx5g-v31/GUIDE_RX5G_v31.md) · [pdf](chapters/07-rx5g-v31/GUIDE_RX5G_v31.pdf) | [md](chapters/07-rx5g-v31/GUIDE_RX5G_v31.en.md) · [pdf](chapters/07-rx5g-v31/GUIDE_RX5G_v31.en.pdf) | [▶ YouTube](https://youtu.be/yA4LhjQ0ZEA) |
| ch8 | v4：I/Q 混頻器、ESD 收尾、電感互耦、DRC 全清與密度填充<br>v4: I/Q mixer, ESD finished, inductor coupling, clean DRC and density fill | [md](chapters/08-rx5g-v4/GUIDE_RX5G_v4.md) · [pdf](chapters/08-rx5g-v4/GUIDE_RX5G_v4.pdf) | [md](chapters/08-rx5g-v4/GUIDE_RX5G_v4.en.md) · [pdf](chapters/08-rx5g-v4/GUIDE_RX5G_v4.en.pdf) | [▶ YouTube](https://youtu.be/AtzMF6UnqPo) |

建議順序 ch1 → ch2 → ch3 → ch4 → ch5 → ch6 → ch7 → ch8；ch0 是整件事的起點，想先確認「開源模擬可不可信」可先讀。

Suggested order: ch1 → ch2 → ch3 → ch4 → ch5 → ch6 → ch7 → ch8. ch0 is where it all started; read it first if you want to know whether open-source simulation can be trusted.

## Claude 資源耗用 · Claude usage

ch1–ch5 教材由一個連續的 Claude Opus 5.5 對話完成（2026-12-04 20:14 → 12-05 10:57，UTC+8）：

Chapters 1–5 were made in one continuous Claude Opus 5.5 conversation (2026-12-04 20:14 → 12-05 10:57, UTC+8):

| 章 Ch. | 呼叫次數 Calls | 輸出 tokens Output | 寫入快取 Cache write | 讀取快取 Cache read |
|---|--:|--:|--:|--:|
| ch1 | 112 | 129,994 | 316,381 | 26,016,005 |
| ch2 | 106 | 148,536 | 260,314 | 50,997,732 |
| ch3 | 33 | 64,287 | 118,922 | 22,541,957 |
| ch4 | 113 | 123,436 | 316,433 | 82,252,733 |
| ch5 | 407 | 394,594 | 901,230 | 92,309,650 |
| **合計 Total** | **771** | **860,847** | **1,913,280** | **274,118,077** |

**換算成 Claude API 等值金額與推估實際花費**（Opus 5.5 牌價：輸入 $4／輸出 $20／快取寫入 $8（1 小時）／快取讀取 $0.20，每百萬 tokens；作者實測訂閱價值約為月費的 35–40 倍，故實際花費 ≈ API 等值 ÷ 35–40；新台幣以 1 USD ≈ NT$32 假設匯率換算）：

**API-equivalent cost and estimated real cost** (Opus 5.5 list prices per million tokens: input $4 / output $20 / cache write $8 (1 h) / cache read $0.20. The author measured the subscription delivering about 35–40× its fee, so real cost ≈ API equivalent ÷ 35–40. NT$ at an assumed 1 USD ≈ NT$32):

| 章 Ch. | API 等值 API equiv. | 推估實際花費 Est. real cost (USD/NT$) | 占 $100 月費 Share of $100 plan |
|---|--:|--:|--:|
| ch1 | $10.34 | $0.26–0.30（NT$8–9） | 約 ~0.3% |
| ch2 | $15.25 | $0.38–0.44（NT$12–14） | 約 ~0.4% |
| ch3 | $6.75 | $0.17–0.19（NT$5–6） | 約 ~0.2% |
| ch4 | $21.45 | $0.54–0.61（NT$17–20） | 約 ~0.5% |
| ch5 | $33.57 | $0.84–0.96（NT$27–31） | 約 ~0.9% |
| ch6（多模型 multi-model） | $18.22 | $0.46–0.52（NT$15–17） | 約 ~0.5% |
| ch7（多模型 multi-model） | $14.61 | $0.37–0.42（NT$12–13） | 約 ~0.4% |
| **ch1–ch7 合計 Total** | **$120.18** | **$3.00–3.43（NT$96–110）** | **3.0–3.4%** |
| RX-5G 前置設計（估算，約等於一次 ch4）<br>Earlier RX-5G design (estimate, ≈ one ch4) | ~$21.45 | ~$0.54–0.61（NT$17–20） | ~0.5% |
| **含估算總計 Total incl. estimate** | **~$141.63** | **~$3.54–4.05（NT$113–129）** | **~3.5–4.0%** |

ch6 起改成多模型分工：Opus 5.5 主筆（計畫、佈局、報告、網頁）；Fable 5.2 medium 審核計畫書、初版平面圖與初版佈局；Sonnet 5.5 撰寫並執行模擬自動化與出圖；Haiku 5.5 批次跑佈局後驗證。ch6 的 API 等值：Opus $8.07、Fable $5.46、Sonnet $4.62、Haiku $0.07（各依其牌價）。實測：做 ch6 期間帳號每週用量（所有模型）由 69% 升到約 71%。ch7 同樣分工：Opus $9.80、Fable $3.83、Sonnet $0.94、Haiku $0.04（合計 $14.61，統計到網站更新前）；每週用量由 71% 升到約 72%。

From ch6 on, the work is split across models: Opus 5.5 writes (plan, layout, report, web page); Fable 5.2 (medium) reviews the plan, the first floorplan and the first layout; Sonnet 5.5 writes and runs the simulation automation and figures; Haiku 5.5 runs the post-layout batch checks. ch6 API equivalent: Opus $8.07, Fable $5.46, Sonnet $4.62, Haiku $0.07 (each at its own list price); the account's weekly usage (all models) went from 69% to about 71% during ch6. ch7, same split: Opus $9.80, Fable $3.83, Sonnet $0.94, Haiku $0.04 (total $14.61, counted up to the site update); weekly usage went from 71% to about 72%.

5 小時視窗檢查（[tools/claude_windows.py](tools/claude_windows.py)）：ch1–ch5 落在 3 個視窗（第 3 個只是收尾），最重的一個約 $59 API 等值，約占訂閱每週價值的 6–7%，用量合理。以上都是估計，不是帳單；ch0 與 RX-5G 前置設計沒有對話紀錄，RX-5G 一列為估算值。方法、欄位意義與限制見 [docs/USAGE.md](docs/USAGE.md)；統計腳本 [tools/claude_usage.py](tools/claude_usage.py)。

5-hour window check ([tools/claude_windows.py](tools/claude_windows.py)): ch1–ch5 fall into 3 windows (the 3rd is only the wrap-up); the heaviest is about $59 API equivalent, about 6–7% of the subscription's weekly value, a reasonable load. These are estimates, not bills; ch0 and the earlier RX-5G design have no conversation logs, so the RX-5G row is an estimate. Method, columns and limits: [docs/USAGE.md](docs/USAGE.md) (Chinese); counting script: [tools/claude_usage.py](tools/claude_usage.py).

## 自己動手 · Do it yourself

1. 安裝 WSL Ubuntu 與工具：[docs/INSTALL.md](docs/INSTALL.md)。<br>Install WSL Ubuntu and the tools: [docs/INSTALL.en.md](docs/INSTALL.en.md).
2. PDK 說明：[docs/GF180-ngspice-models.md](docs/GF180-ngspice-models.md)。<br>PDK notes (Chinese): [docs/GF180-ngspice-models.md](docs/GF180-ngspice-models.md).
3. 從 [ch1](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.md) 開始。各章 `tools/` 有產圖與資料的腳本。<br>Start with [ch1](chapters/01-pdk-xschem/GUIDE_PDK_Xschem_WSL.en.md). Each chapter's `tools/` has the scripts that make its figures and data.

## Repo 結構 · Repo layout

```
index.html, site-data.js     課程網頁（GitHub Pages），中文／English 切換 · course site with a language switch
chapters/00..07-*/           各章教材（GUIDE_*.md 中文、GUIDE_*.en.md 英文，各含 pdf/html）、img、data、tools
                             guides per chapter (GUIDE_*.md Chinese, GUIDE_*.en.md English, each with pdf/html), img, data, tools
assets/img/                  README 與網頁用的精選圖 · selected images for the README and site
docs/                        INSTALL（中／英）、PDK 筆記、USAGE、PLAN、PLAN_i18n · install (zh/en), PDK notes, usage, plans
youtube/                     上傳輔助頁與準備腳本（mp4 不進版控）· upload helper page and scripts (mp4 not in git)
tools/                       build_site_data.py、md2pdf.py、claude_usage.py …
```

影片檔（mp4）放在 YouTube，不放在 repo；網頁用內嵌播放。英文配音版之後可能另開播放清單。

Videos (mp4) live on YouTube, not in the repo; the site embeds them. An English-dubbed playlist may follow later.

## 授權與免責 · License and disclaimer

- 本 repo 的文字、圖與腳本：見 [LICENSE](LICENSE)。
- GF180MCU PDK、Xschem、ngspice、KLayout 等屬各自作者與授權，這裡只引用與示範。
- 內容由 AI 產生並經作者審核，可能有錯；請以實際製程文件與規則為準。

<!-- -->

- Text, images and scripts in this repo: see [LICENSE](LICENSE).
- The GF180MCU PDK, Xschem, ngspice, KLayout and other tools belong to their authors under their own licenses; this repo only cites and demonstrates them.
- The content was generated by AI and reviewed by the author, and may contain mistakes; follow the actual process documents and rules.
