# 第三章（進階）：RX-5G LNA 設計實戰
# Chapter 3 (advanced): RX-5G LNA Design in Practice

English guide: [GUIDE_LNA_Design.en.md](GUIDE_LNA_Design.en.md) | 中文教學：[GUIDE_LNA_Design.md](GUIDE_LNA_Design.md)

說明 `projects/rx5g_student` 的 3.5 GHz LNA 是如何設計出來的：架構選擇、手算起點、電晶體與偏壓、PDK 被動元件與自製螺旋電感、輸入匹配、雜訊預算、疊接與穩定度、數值最佳化、佈局後修正、製程角，以及還能怎麼改進。

This chapter explains how the 3.5 GHz LNA in `projects/rx5g_student` was designed: architecture choice, hand-calculated starting point, transistor and bias, PDK passives and a custom spiral inductor, input matching, noise budget, cascode and stability, numerical optimization, post-layout fixes, process corners, and how it could be improved further.

這顆 LNA 的設計來自原專案（`design.py`、`tune_lna.py`、`opt_lna.py` 與 `reference/data/` 的最佳化紀錄）。本章依照這些資料重建設計過程，並用 `tools/lna_lab.py` **一次只改一個元件、重新模擬**來驗證每一個設計決策；文件中的數字都來自 `data/results.json`。

The design of this LNA comes from the original project (`design.py`, `tune_lna.py`, `opt_lna.py`, and the optimization records in `reference/data/`). This chapter rebuilds the design process from those data, and uses `tools/lna_lab.py` to **change one component at a time and re-simulate** to verify each design decision; every number in the guide comes from `data/results.json`.

| 檔案 | 內容 |
|---|---|
| [GUIDE_LNA_Design.md](GUIDE_LNA_Design.md)（`.pdf`、`.html`） | 本章教學文件（17 頁） |
| `video/LNA_Design_tutorial.mp4`、`.srt` | 配音教學影片（約 7.5 分鐘） |
| `tools/lna_lab.py` | 實驗室：`sim(mods, ib, corner, temp, cascode)` 回傳 S 參數、Zin、NF、工作點 |
| `tools/experiments.py` | 本章全部實驗 E0–E9 → `img/e*.png`、`data/results.json` |
| `img/p_*.png` | 取自原專案的圖（電路圖、佈局後增益、C_D 重調） |

| File | Contents |
|---|---|
| [GUIDE_LNA_Design.en.md](GUIDE_LNA_Design.en.md) (`.pdf`, `.html`), [GUIDE_LNA_Design.md](GUIDE_LNA_Design.md) | Tutorial for this chapter (English / Chinese; 17 pages in Chinese) |
| `video/LNA_Design_tutorial.mp4`, `.srt` | Narrated tutorial video (about 7.5 minutes) |
| `tools/lna_lab.py` | Lab: `sim(mods, ib, corner, temp, cascode)` returns S-parameters, Zin, NF, and the operating point |
| `tools/experiments.py` | All experiments E0–E9 of this chapter → `img/e*.png`, `data/results.json` |
| `img/p_*.png` | Figures taken from the original project (schematic, post-layout gain, C_D retuning) |

## 重現 / Reproduce

```bash
cd /mnt/d/cursor/openPDK/docs/lna_design_tutorial
python3 tools/lna_lab.py           # 基準 / baseline：S11 −14.5 dB、S21 6.5 dB、NF 2.35 dB、Id 3.56 mA
python3 tools/experiments.py       # 全部實驗，約 1 分鐘 / all experiments, about 1 minute
python3 tools/md2pdf.py GUIDE_LNA_Design.md
python3 tools/make_video.py        # 微軟神經語音（需連網） / Microsoft neural voice (needs internet)，TTS_ENGINE=windows 為離線語音 / is the offline voice
```
