# GF180 佈局、DRC 與 LVS 教學（WSL 版）：從電路圖到送廠 GDS
# GF180 Layout, DRC, and LVS Tutorial (WSL edition): From Schematic to Tape-out GDS

English guide: [GUIDE_Layout_DRC_WSL.en.md](GUIDE_Layout_DRC_WSL.en.md) | 中文教學：[GUIDE_Layout_DRC_WSL.md](GUIDE_Layout_DRC_WSL.md)

對象：修過「微波系統導論」、量測經驗不多的同學。範例是一顆 NMOS 共源極級加輸入／輸出 MIM 隔直流電容，配上 GSG 射頻探針 pad、直流 pad、seal ring 與金屬填充，做到 DRC（主規則／密度／天線）與 LVS 全部通過。

Audience: students who have taken an introductory microwave systems course and have little measurement experience. The example is an NMOS common-source stage with input/output MIM DC-blocking capacitors, plus GSG RF probe pads, DC pads, a seal ring, and metal fill, taken through to passing DRC (main rules / density / antenna) and LVS.

| 檔案 | 內容 |
|---|---|
| [GUIDE_Layout_DRC_WSL.md](GUIDE_Layout_DRC_WSL.md)（`.pdf`、`.html`） | 主教學文件 |
| `video/Layout_DRC_tutorial.mp4`、`.srt` | 中文配音教學影片（1920×1080，約 9 分鐘） |
| `layout/chip_top.gds` | 最終送廠檔（600 µm × 440 µm，variant D），`chip_top.gds.sha256` 為指紋 |
| `layout/rf_cs_stage.gds` | 電路方塊（DRC、LVS clean） |
| `xschem/rf_cs_stage.sch` | LVS 參考電路圖 |
| `tools/flow.sh` | 一鍵跑完整流程 |
| `tools/` 其他 | 各步驟腳本，見文件附錄 B |

| File | Contents |
|---|---|
| [GUIDE_Layout_DRC_WSL.en.md](GUIDE_Layout_DRC_WSL.en.md) (`.pdf`, `.html`), [GUIDE_Layout_DRC_WSL.md](GUIDE_Layout_DRC_WSL.md) | Main tutorial (English / Chinese) |
| `video/Layout_DRC_tutorial.mp4`, `.srt` | Chinese narrated tutorial video (1920×1080, about 9 minutes) |
| `layout/chip_top.gds` | Final tape-out file (600 µm × 440 µm, variant D); `chip_top.gds.sha256` is its fingerprint |
| `layout/rf_cs_stage.gds` | Circuit block (DRC and LVS clean) |
| `xschem/rf_cs_stage.sch` | LVS reference schematic |
| `tools/flow.sh` | Run the whole flow with one command |
| Other files in `tools/` | Scripts for each step; see Appendix B of the guide |

## 快速開始 / Quick start

```bash
cd /mnt/d/cursor/openPDK/docs/layout_drc_tutorial
export PDK_ROOT=/root/.ciel PDK=gf180mcuD
bash tools/flow.sh
```

## 使用的工具 / Tools used

| 工具 | 位置 | 用途 |
|---|---|---|
| ciel GF180MCU PDK（variant D） | WSL `/root/.ciel/gf180mcuD` | 官方 DRC／LVS 規則、填充腳本、seal ring 產生器 |
| KLayout 0.30.0 | WSL | 組裝佈局、DRC、LVS、看圖 |
| Xschem 3.4.4 | WSL | LVS 參考電路圖 |
| gLayout 0.2.0 | Windows `tools/glayout-venv`（從 WSL 呼叫） | 產生電晶體 |
| KLayout 0.30.13 | Windows `tools/klayout`（從 WSL 呼叫） | 只跑天線規則（WSL 的 0.30.0 不支援） |

| Tool | Location | Purpose |
|---|---|---|
| ciel GF180MCU PDK (variant D) | WSL `/root/.ciel/gf180mcuD` | Official DRC/LVS rules, fill scripts, seal ring generator |
| KLayout 0.30.0 | WSL | Assemble the layout, DRC, LVS, viewing |
| Xschem 3.4.4 | WSL | LVS reference schematic |
| gLayout 0.2.0 | Windows `tools/glayout-venv` (called from WSL) | Generate transistors |
| KLayout 0.30.13 | Windows `tools/klayout` (called from WSL) | Runs only the antenna rules (WSL's 0.30.0 does not support them) |

說明：Ubuntu 套件的 Magic 8.3.105 載入這版 PDK 技術檔會當掉，所以本教學採用純 KLayout 的 DRC／LVS 流程（也是 PDK 官方的簽核規則）。

Note: the Ubuntu package of Magic 8.3.105 crashes when loading this PDK's tech file, so this tutorial uses a pure KLayout DRC/LVS flow (which is also the PDK's official sign-off rule set).

## 重新產生文件與影片 / Regenerate documents and videos

```bash
klayout -z -r tools/render.py                    # 佈局圖片 / layout images
bash tools/shoot_layout.sh                        # 終端機、KLayout、Xschem 截圖 / terminal, KLayout, Xschem screenshots
python3 tools/md2pdf.py GUIDE_Layout_DRC_WSL.md   # PDF
python3 tools/make_video.py                       # 影片 / video (edge-tts 神經語音 neural voice, needs internet; TTS_ENGINE=windows 為離線語音 is the offline voice)
```
