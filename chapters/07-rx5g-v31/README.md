# 第七章（延伸實戰，beta）：RX-5G v3.1——2.0 mm²、把箝位畫進佈局、量 LO 輸出

接續第六章第 8 節的題目：

- **晶粒縮到 2.0 mm² 以下**：上排焊墊下移，2.19 → 1.993 mm²。
- **VDD18 電源箝位的佈局**：gLayout BigFET 2000 µm、反相器鏈、280 kΩ／2.5 pF，LVS match。
- **lo1／lo2 的輸出**：佈局後整晶片測試平台。

本章最重要的結果是一個沒過關的數字：依實際佈局的走線電阻重跑 HBM，RF 焊墊仍有 9.0 V（假設上限 6.5 V），vdd18 焊墊放電更到 15 V。報告說明原因與第八章的改法。

計畫書與初版佈局各經 Fable 5.2（medium）審核一次，修訂紀錄在 [PLAN_v7.md](PLAN_v7.md)。

| 檔案 | 內容 |
|---|---|
| [GUIDE_RX5G_v31.md](GUIDE_RX5G_v31.md)（`.pdf`、`.html`） | 本章教學文件 |
| [PLAN_v7.md](PLAN_v7.md) | 計畫書與兩次審核的修訂紀錄 |
| `tools/patch_b.py`、`b_build.sh` | 題目 B：焊墊下移 |
| `tools/clamp_fets.py`、`patch_a.py`、`a_build.sh`、`lvs_netlist.py`、`hbm_v31.py` | 題目 A：箝位佈局、LVS、HBM |
| `tools/lo_out.py` | 題目 D：LO 輸出 |
| `tools/post_v31_all.sh`（`sync_v3.sh`、`post_v3_*.sh`） | 佈局後驗證 |
| `tools/figs_ch7.py`、`figs_lay_ch7.sh`、`compose_ch7.py`、`layout_png.py`、`md2pdf.py` | 圖、佈局截圖、PDF |
| `gds/rx5g_top_v31.gds` | v3.1 佈局 |
| `data/`、`logs/`、`lvs/` | 數據、執行紀錄、LVS 報告 |

## 重現（WSL）

```bash
cp -a /root/rx5g_ch6 /root/rx5g_ch7                          # 模擬用
mkdir -p /root/rx5g_ch7L && rsync -a --exclude run/ /root/rx5g_ch6L/ /root/rx5g_ch7L/
T=/mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/tools
bash $T/b_build.sh drc                                        # 題目 B：1460 × 1365，LVS、DRC
bash $T/clamp_fets.sh                                         # 題目 A：gLayout 電晶體（Windows gLayout venv）
bash $T/a_build.sh drc                                        # 題目 A：箝位佈局，LVS、DRC
python3 $T/hbm_v31.py                                         # 題目 A：HBM
cd /root/rx5g_ch7/projects/rx5g_student && python3 $T/lo_out.py --corner typical --temp 27 --out /mnt/d/cursor/openPDK/docs/rx5g_v7_tutorial/data/lo_out_typ.json
bash $T/post_v31_all.sh                                       # 佈局後驗證
python3 $T/figs_ch7.py && bash $T/figs_lay_ch7.sh             # 圖
```
