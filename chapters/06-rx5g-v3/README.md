# 第六章（延伸實戰，beta）：RX-5G v3——補增益、算雜訊、加箝位、縮面積

接續第五章第 12 節的 v3 題目：補回系統增益（R_DEG 200 → 180 Ω）、系統 NF（含鏡像摺疊的 Friis 手算與模擬對照）、VDD18 的 RC 觸發電源箝位（電路模擬），以及本章重點——**佈局面積最小化**（2.79 → 2.19 mm²，LVS match、DRC 只剩 3 處 MSLOT.1）。每個題目都附區塊圖、電路圖與 v2／v3 佈局對照。

計畫書、初版平面圖與初版佈局各經 Fable 5.2（medium）審核一次，修訂紀錄在 [PLAN_v3.md](PLAN_v3.md)。

| 檔案 | 內容 |
|---|---|
| [GUIDE_RX5G_v3.md](GUIDE_RX5G_v3.md)（`.pdf`、`.html`） | 本章教學文件 |
| [PLAN_v3.md](PLAN_v3.md) | 計畫書與兩次審核的修訂紀錄 |
| `tools/rdeg_sweep.sh`、`lin_tb.py`、`run_corners.sh`、`corner_sys.py`、`lock_summary.py` | 題目 A：R_DEG 掃描、15 角落 |
| `tools/nf_friis.py`、`nf_decomp.py`、`patch_nf_sys.py`、`run_nf_*.sh` | 題目 B：系統 NF |
| `tools/clamp_tb.py` | 題目 C：電源箝位 |
| `tools/floorplan_fig.py`、`patch_v3_floorplan.py`、`v3_build.sh`、`run_lvs.sh`、`chip_drc.sh`、`sync_v3.sh` | 題目 D：平面圖、佈局、LVS、DRC |
| `tools/post_v3_*.sh`、`esd_lna.py`、`vco_v3.py` | 佈局後驗證 |
| `tools/schem_ch6.py`、`figs_ch6.py`、`layout_png.py`、`layout_figs_v3.sh`、`compose_lay.py`、`md2pdf.py` | 圖、佈局截圖、PDF |
| `gds/rx5g_top_v3.gds` | v3 佈局 |
| `data/`、`logs/`、`lvs/` | 數據、執行紀錄、LVS 報告 |

## 重現（WSL）

```bash
cp -a /root/rx5g_ch5 /root/rx5g_ch6                       # 主工作副本（v2 狀態）
T=/mnt/d/cursor/openPDK/docs/rx5g_v3_tutorial/tools
bash $T/rdeg_sweep.sh                                      # 題目 A（之後把 design.py 的 RDEG 改成 180）
bash $T/run_nf_v2.sh && python3 $T/nf_friis.py             # 題目 B
python3 $T/clamp_tb.py                                     # 題目 C
mkdir -p /root/rx5g_ch6L/projects && rsync -a --exclude run/ /root/rx5g_ch6/projects/rx5g_student /root/rx5g_ch6L/projects/
cd /root/rx5g_ch6L/projects/rx5g_student && cp layout_top.py layout_top_v2.py
python3 $T/patch_v3_floorplan.py layout_top.py 1460        # 題目 D
RX5G_WORK=/root/rx5g_ch6L bash $T/v3_build.sh              # GDS + LVS
RX5G_WORK=/root/rx5g_ch6L TAG=v3 bash $T/chip_drc.sh main  # DRC（約 5 分鐘）
bash $T/sync_v3.sh && bash $T/post_v3_corners.sh && bash $T/post_v3_lna_lin.sh && bash $T/post_v3_vco.sh
```
