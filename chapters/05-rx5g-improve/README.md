# 第五章（延伸實戰）：RX-5G 改善計畫——從七個問題到 v2 晶片
# Chapter 5 (extended practice): The RX-5G Improvement Plan — From Seven Problems to the v2 Chip

English guide: [GUIDE_RX5G_Improve.en.md](GUIDE_RX5G_Improve.en.md) | 中文教學：[GUIDE_RX5G_Improve.md](GUIDE_RX5G_Improve.md)

接續第四章第 14 節的七個題目（全系統製程角、LNA ff 角頻寬、完整 LVS、縮短 lnaout、RF 輸入 ESD、I/Q 鏡像抑制、線性度），再加上螺旋電感的 Q 最佳化。每個題目都有電路圖／原理圖，先量出問題、找原因、修正、驗證；最後整合成 v2 佈局，最終產出是 v2 GDS、全晶片 LVS（match）、DRC，以及 15 個角落的佈局後模擬。

This chapter continues from the seven topics in Section 14 of Chapter 4 (full-system process corners, LNA ff-corner bandwidth, full LVS, shortening lnaout, RF input ESD, I/Q image rejection, linearity), plus Q optimization of the spiral inductor. Each topic has a circuit diagram/schematic: first measure the problem, find the cause, fix it, and verify. Everything is then integrated into the v2 layout. The final outputs are the v2 GDS, full-chip LVS (match), DRC, and post-layout simulation at 15 corners.

| 檔案 | 內容 |
|---|---|
| [GUIDE_RX5G_Improve.md](GUIDE_RX5G_Improve.md)（`.pdf`、`.html`） | 本章教學文件 |
| `video/RX5G_Improve_tutorial.mp4`、`.srt` | 配音教學影片 |
| `tools/setup_workcopy.sh` | 建立工作副本 `RX5G_WORK=/root/rx5g_ch5 bash tools/setup_workcopy.sh` |
| `tools/corner_sys.py`、`run_corners.sh` | 題目 1、4：全系統角落（鎖頻） |
| `tools/mixer_op.py`、`res_char.py`、`patch_project.py` | 題目 1：工作點、電阻角落、電阻材料修正 |
| `tools/lna_ff_fix.py` | 題目 2：C_EX 掃描 |
| `tools/run_lvs.sh`、`lvs_netlist.py`、`patch_lvs_deck.py`、`add_mim_mark.py` | 題目 3：全晶片 LVS |
| `tools/esd_lna.py` | 題目 5：ESD |
| `tools/iq_tb.py` | 題目 6：I/Q 鏡像抑制 |
| `tools/lin_tb.py` | 題目 7：雙音 IIP3 測試平台 |
| `tools/spiral_opt.py` | 第 8 節：螺旋電感最佳化 |
| `tools/patch_v2.py`、`make_esd_cells.py`、`v2_build.sh`、`spiral_bisect.sh` | 第 9 節：整合成 v2、產生 GDS、LVS、找佈局錯誤 |
| `tools/chip_drc.sh`、`v2_checks.sh` | 第 10 節：DRC、LNA 與 IIP3 |
| `tools/schem_ch5.py`、`layout_png.py`、`layout_figs.sh` | 電路圖、原理圖、佈局截圖 |
| `tools/figs_ch5.py`、`make_video.py`、`md2pdf.py` | 圖、影片、PDF |
| `data/`、`logs/`、`lvs/` | 數據、執行紀錄、LVS 報告 |

| File | Contents |
|---|---|
| [GUIDE_RX5G_Improve.en.md](GUIDE_RX5G_Improve.en.md) (`.pdf`, `.html`), [GUIDE_RX5G_Improve.md](GUIDE_RX5G_Improve.md) | Tutorial for this chapter (English / Chinese) |
| `video/RX5G_Improve_tutorial.mp4`, `.srt` | Narrated tutorial video |
| `tools/setup_workcopy.sh` | Create the working copy: `RX5G_WORK=/root/rx5g_ch5 bash tools/setup_workcopy.sh` |
| `tools/corner_sys.py`, `run_corners.sh` | Topics 1 and 4: full-system corners (frequency locked) |
| `tools/mixer_op.py`, `res_char.py`, `patch_project.py` | Topic 1: operating point, resistor corners, resistor material fix |
| `tools/lna_ff_fix.py` | Topic 2: C_EX sweep |
| `tools/run_lvs.sh`, `lvs_netlist.py`, `patch_lvs_deck.py`, `add_mim_mark.py` | Topic 3: full-chip LVS |
| `tools/esd_lna.py` | Topic 5: ESD |
| `tools/iq_tb.py` | Topic 6: I/Q image rejection |
| `tools/lin_tb.py` | Topic 7: two-tone IIP3 testbench |
| `tools/spiral_opt.py` | Section 8: spiral inductor optimization |
| `tools/patch_v2.py`, `make_esd_cells.py`, `v2_build.sh`, `spiral_bisect.sh` | Section 9: integrate into v2, generate GDS, LVS, find layout errors |
| `tools/chip_drc.sh`, `v2_checks.sh` | Section 10: DRC, LNA, and IIP3 |
| `tools/schem_ch5.py`, `layout_png.py`, `layout_figs.sh` | Circuit diagrams, schematics, layout screenshots |
| `tools/figs_ch5.py`, `make_video.py`, `md2pdf.py` | Figures, video, PDF |
| `data/`, `logs/`, `lvs/` | Data, run logs, LVS reports |

## 重現（WSL）/ Reproduce (WSL)

```bash
cd /mnt/d/cursor/openPDK/docs/rx5g_improve_tutorial
RX5G_WORK=/root/rx5g_ch5 bash tools/setup_workcopy.sh
bash tools/run_corners.sh                                  # 題目 1 修正前 / Topic 1 before the fix（TAG=v11）
cd /root/rx5g_ch5/projects/rx5g_student
T=/mnt/d/cursor/openPDK/docs/rx5g_improve_tutorial/tools
python3 $T/lna_ff_fix.py                                   # 題目 2 / Topic 2
klayout -b -r $T/add_mim_mark.py -rd inp=lay/rx5g_top.gds -rd out=/root/rx5g_ch5/rx5g_top_mk.gds
bash $T/run_lvs.sh /root/rx5g_ch5/rx5g_top_mk.gds          # 題目 3（要在 patch_project 之前跑）/ Topic 3 (run before patch_project)
python3 $T/patch_project.py && python3 $T/mixer_op.py      # 題目 1 修正 / Topic 1 fix
CEX=0.21 TAG=fix bash $T/run_corners.sh
python3 $T/esd_lna.py 0 50 100 150 && python3 $T/esd_lna.py 100 cex=0.27   # 題目 5 / Topic 5
python3 $T/iq_tb.py                                        # 題目 6 / Topic 6
python3 $T/lin_tb.py base && python3 $T/lin_tb.py rdeg200 rdeg=200        # 題目 7 / Topic 7
(cd /root/rx5g_ch5/orig && python3 $T/spiral_opt.py)                       # 第 8 節（原始 design.py）/ Section 8 (original design.py)
klayout -b -r $T/make_esd_cells.py -rd out=lay/fets && python3 $T/patch_v2.py   # 第 9 節 / Section 9
bash $T/v2_build.sh                                         # v2 GDS + LVS
TAG=v2 bash $T/chip_drc.sh main                             # 第 10 節 / Section 10
J=8 TAG=v2 bash $T/run_corners.sh && bash $T/v2_checks.sh
bash $T/layout_figs.sh && python3 $T/schem_ch5.py
cd - && python3 tools/figs_ch5.py && python3 tools/md2pdf.py GUIDE_RX5G_Improve.md && python3 tools/make_video.py
```
