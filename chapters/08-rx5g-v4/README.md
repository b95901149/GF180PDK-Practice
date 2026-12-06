# 第八章（延伸實戰）：RX-5G v4——I/Q 混頻器、ESD 收尾、電感互耦、DRC 全清與密度填充
# Chapter 8 (extended practice): RX-5G v4 — I/Q Mixer, ESD Finished, Inductor Coupling, Clean DRC and Density Fill

English guide: [GUIDE_RX5G_v4.en.md](GUIDE_RX5G_v4.en.md) | 中文教學：[GUIDE_RX5G_v4.md](GUIDE_RX5G_v4.md)

把第七章第 8 節留下的六個題目一次做完：

- **I/Q 混頻器**：RC-CR 移相、兩組 LO 緩衝、第二顆混頻器；typical 轉換增益 25.84／26.12 dB、IRR 36.3 dB。
- **ESD 收尾**：20 顆焊墊全有放電路徑；RF 焊墊 HBM 8.88 → 4.82 V；新增「焊墊→箝位電阻」自動檢查。
- **電感互耦**：自寫部分電感萃取；LS–LT1 0.044 → 0.0095，RF 焊墊 LO 洩漏 −24.9 → −36.6 dBm。
- **DRC 全清與密度填充**：主 DRC 660 條 0 錯誤；Metal1–4 密度過關；最終 GDS 含填充。
- **系統 NF**：暫態雜訊方法驗證到 0.02 dB；更正第六章的結論。

This chapter finishes all six topics left in Section 8 of Chapter 7:

- **I/Q mixer**: RC-CR phase shift, two LO buffers, a second mixer; typical conversion gain 25.84/26.12 dB, IRR 36.3 dB.
- **ESD finished**: a discharge path at all 20 pads; RF pad HBM 8.88 → 4.82 V; a new automatic pad-to-clamp resistance check.
- **Inductor coupling**: a home-made partial-inductance extractor; LS–LT1 0.044 → 0.0095, LO leakage at the RF pad −24.9 → −36.6 dBm.
- **Clean DRC and density fill**: main DRC 0 errors on 660 rules; Metal1–4 density passes; the final GDS includes fill.
- **System NF**: the transient-noise method checks out to 0.02 dB; chapter 6's conclusion is corrected.

沒有達標的項目（角落 IRR、全鏈 IIP3、LNA S11／NF 差一點、MetalTop 等密度 waiver）在教學文件第 9 節逐條列出原因與做法。計畫書與初版佈局各經 Fable 5.2（medium）審核一次。

Specs that were missed (corner IRR, full-chain IIP3, LNA S11/NF by a small margin, density waivers for MetalTop and others) are listed with causes and fixes in Section 9 of the guide. The plan and the first layout were each reviewed once by Fable 5.2 (medium).

| 檔案 File | 內容 Contents |
|---|---|
| [GUIDE_RX5G_v4.md](GUIDE_RX5G_v4.md)、[.en.md](GUIDE_RX5G_v4.en.md)（`.pdf`、`.html`） | 教學文件 Tutorial (Chinese / English) |
| [PLAN_v8.md](PLAN_v8.md)、[PROGRESS_v8.md](PROGRESS_v8.md) | 計畫、審核與逐階段紀錄 Plan, reviews, phase log (Chinese) |
| `tools/kx_geom.py`、`kextract.py`、`kx_*.py` | 電感互感萃取 Inductor coupling extraction |
| `tools/nf_full.py` | 暫態雜訊系統 NF Transient-noise system NF |
| `tools/iq_*.py`、`tools/iq_design/` | I/Q 電路與角落批次 I/Q circuit and corner runs |
| `tools/layout_v4/` | v4 佈局產生器、LVS／DRC／禁置區／電阻檢查、填充 Layout generator, checks, fill |
| `tools/post_v4_*` | 佈局後驗證 Post-layout verification |
| `gds/rx5g_top_v4.gds`、`gds/rx5g_top_v4_fill.gds` | v4 佈局（未填充／含填充）v4 layout (unfilled / filled) |
| `data/`、`logs/` | 數據與執行紀錄（LVS 資料庫 `.lvsdb` 太大未收）Data and logs (`.lvsdb` files omitted, too large) |
