# 第四章（綜合實戰）：RX-5G 接收前端系統專案 step by step
# Chapter 4 (integrated practice): The RX-5G Receiver Front-End System Project, Step by Step

English guide: [GUIDE_RX5G_System.en.md](GUIDE_RX5G_System.en.md) | 中文教學：[GUIDE_RX5G_System.md](GUIDE_RX5G_System.md)

把 `projects/rx5g_student`（5G NR n78 接收前端：LNA、Gilbert 混頻器、LC VCO、LO 緩衝器、π 低通＋Wilkinson、偏壓，GF180MCU，1.86 × 1.50 mm）當作教材，整理成 12 個步驟：規格與頻率規劃 → 系統預算 → 架構與電源 → 單一數值來源 → 區塊設計 → 系統組裝 → 全晶片佈局 → DRC／LVS-lite → 寄生抽出 → 佈局後除錯 → 系統指標 → 報告與交接。

This chapter uses `projects/rx5g_student` (a 5G NR n78 receiver front end: LNA, Gilbert mixer, LC VCO, LO buffer, π low-pass + Wilkinson, bias; GF180MCU, 1.86 × 1.50 mm) as course material, organized into 12 steps: specification and frequency plan → system budget → architecture and supply → single source of numbers → block design → system assembly → full-chip layout → DRC/LVS-lite → parasitic extraction → post-layout debugging → system metrics → report and handoff.

RX-5G 的設計、佈局與報告都是原專案的成果。本章在 WSL 裡**把整個專案從頭重跑一次**來核對每個數字，對照表在文件第 13 節；重跑時另外發現兩件原報告沒有的事：PDK 官方規則檔下的金屬開槽（MSLOT.1）與密度違規，以及 IIP3 資料的 IM3 斜率問題。佈局（GDS）沒有重新產生。

The RX-5G design, layout, and report are the results of the original project. This chapter **reruns the whole project from scratch** in WSL to check every number; the comparison table is in Section 13 of the guide. The rerun also found two things the original report did not mention: metal slotting (MSLOT.1) and density violations under the PDK's official rule deck, and an IM3 slope problem in the IIP3 data. The layout (GDS) was not regenerated.

| 檔案 | 內容 |
|---|---|
| [GUIDE_RX5G_System.md](GUIDE_RX5G_System.md)（`.pdf`、`.html`） | 本章教學文件（28 頁） |
| `video/RX5G_System_tutorial.mp4`、`.srt` | 配音教學影片（約 10 分鐘） |
| `tools/setup_workcopy.sh` | 把專案複製到 WSL 工作區 `/root/rx5g_work`，設定 ngspice 路徑與 `~/.spiceinit` 的 `set num_threads=1` |
| `tools/run_all.sh` | 依 README 順序重跑全部 18 步，紀錄寫到 `logs/`、摘要 `logs/summary.txt`，結果 JSON 複製到 `results/`（`FROM=11_p1db` 可從某一步續跑） |
| `tools/budget.py`、`tools/roadmap.py` | 系統預算（Friis NF、串接 IIP3）與路線圖 |
| `tools/chip_drc.sh` | 用 ciel 安裝的 PDK 官方規則檔跑全晶片 DRC（`main`／`density`） |
| `tools/klayout_run.py` | 讓專案的 `lvs_lite.py` 在 KLayout 內建 Python 執行 |
| `tools/linearity.py`、`tools/fig_iip3.py` | P1dB／IIP3，並逐一檢查 IM3 斜率 |
| `tools/shoot_ch4.sh` | 終端機截圖 `img/t*.png`（Xvfb） |
| `logs/` | 本章重跑的執行紀錄、DRC 報告（`.lyrdb`）、`wincheck/`（同一網表用 Windows ngspice-41 的對照） |
| `img/p_*.png` | 取自原專案的圖 |

| File | Contents |
|---|---|
| [GUIDE_RX5G_System.en.md](GUIDE_RX5G_System.en.md) (`.pdf`, `.html`), [GUIDE_RX5G_System.md](GUIDE_RX5G_System.md) | Tutorial for this chapter (English / Chinese; 28 pages in Chinese) |
| `video/RX5G_System_tutorial.mp4`, `.srt` | Narrated tutorial video (about 10 minutes) |
| `tools/setup_workcopy.sh` | Copy the project to the WSL workspace `/root/rx5g_work`, and set the ngspice path and `set num_threads=1` in `~/.spiceinit` |
| `tools/run_all.sh` | Rerun all 18 steps in README order; logs go to `logs/`, the summary to `logs/summary.txt`, and result JSON files are copied to `results/` (`FROM=11_p1db` resumes from a given step) |
| `tools/budget.py`, `tools/roadmap.py` | System budget (Friis NF, cascaded IIP3) and roadmap |
| `tools/chip_drc.sh` | Run full-chip DRC with the PDK's official rule deck installed by ciel (`main`/`density`) |
| `tools/klayout_run.py` | Run the project's `lvs_lite.py` in KLayout's built-in Python |
| `tools/linearity.py`, `tools/fig_iip3.py` | P1dB/IIP3, with a check of the IM3 slope for each point |
| `tools/shoot_ch4.sh` | Terminal screenshots `img/t*.png` (Xvfb) |
| `logs/` | Run logs of this chapter's rerun, DRC reports (`.lyrdb`), and `wincheck/` (the same netlist run with Windows ngspice-41 for comparison) |
| `img/p_*.png` | Figures taken from the original project |

## 重現 / Reproduce

```bash
cd /mnt/d/cursor/openPDK/docs/rx5g_system_tutorial
bash tools/setup_workcopy.sh       # 建立工作副本（會重設 /root/rx5g_work 裡先前的結果）/ create the working copy (resets earlier results in /root/rx5g_work)
bash tools/run_all.sh              # 全部約 25 分鐘；bash tools/run_all.sh quick 跳過雜訊暫態與 IIP3 / about 25 minutes in total; "quick" skips the noise transient and IIP3
bash tools/chip_drc.sh main        # 全晶片 DRC，約 11 分鐘 / full-chip DRC, about 11 minutes
bash tools/chip_drc.sh density
python3 tools/md2pdf.py GUIDE_RX5G_System.md
python3 tools/make_video.py        # 微軟神經語音（需連網），TTS_ENGINE=windows 為離線語音 / Microsoft neural voice (needs internet); TTS_ENGINE=windows is the offline voice
```

> ngspice 預設每個行程開滿所有核心；專案的 `sys_meas.py`、`nf_sys.py`、`block_data.py` 會同時開好幾個 ngspice，不設定 `set num_threads=1` 會慢 10–20 倍。
>
> By default each ngspice process uses all cores; the project's `sys_meas.py`, `nf_sys.py`, and `block_data.py` launch several ngspice instances at once, and without `set num_threads=1` they run 10–20 times slower.
