# RX-5G LNA 交接包：ngspice 教學 ＋ ADS 一致性比對

打包日期：2026-12-04。來源：Windows 主機（`D:\clin\openPDK\openPDK`）。
目的：搬到已建好 WSL／虛擬機環境的另一台機器（INSTALL.md 寫的是 `D:\cursor\openPDK`，WSL 掛載 `/mnt/d/cursor/openPDK`），在那邊：

1. 重拍 **VM（WSL Ubuntu）版**的操作截圖：Xschem 開 LNA 電路圖、ngspice 跑模擬，接著更新教學文件和影片。
2. 重跑 **ADS vs ngspice 一致性比對**，重新產生報告。

## 解壓方式

zip 裡的路徑是 **repo 相對路徑**，所以腳本裡的 `parents[4]` 這類相對位置都還能用。

```powershell
# 先解壓到暫存資料夾，確認內容後，再把資料夾複製到 repo 根目錄
Expand-Archive openPDK_LNA_handoff_20261204.zip -DestinationPath D:\tmp\lna_handoff
robocopy D:\tmp\lna_handoff D:\cursor\openPDK /E /XC /XN /XO   # 只補缺的檔案，不覆蓋舊檔
```

要覆蓋成這包的版本，就去掉 `/XC /XN /XO`。各資料夾的新舊狀態見下表。

## 內容

| 路徑 | 內容 | 目標機狀態 |
|---|---|---|
| `docs/handoff_lna/` | 本說明、三份流程文件、打包腳本、`MANIFEST.txt`（含 SHA-256） | 新增 |
| `docs/ngspice_tutorial/` | Windows 版 ngspice 教學：`GUIDE_ngspice_LNA.md/.pdf/.html`、三份網表、截圖 `img/`、影片 `video/`、工具腳本 `tools/` | 新增 |
| `projects/rx5g_student/export/ads_lna/` | ADS 複測包（網表、s2p、gf180 萃取卡），以及 `consistency/`（測試計畫、所有比對腳本、`fig/`、`out/`、`report.tex/.pdf`） | 可能有舊版：用這包覆蓋 |
| `projects/rx5g_student/xschem/` | `lna.sch` 等電路圖與 `xschemrc`（VM 版截圖要用） | repo 原有，通常相同 |
| `tools/ads_mcp/workspaces/lna_rx5g_labeled_wrk/`、`lna_rx5g_bsim4_wrk/` | 腳本建出的 ADS workspace（S3P 版、BSIM4 版）。可用 `build_ads_schematic.py` 重建 | 新增 |

**不包含**以下項目：

- `tools/` 底下的安裝檔，例如 ngspice、tectonic、Python venv 和 MSYS2 安裝檔。
- `pdk/` 模型。目標機的 repo 已經有。
- 原始未遮蔽的截圖 `img/raw/`，裡面有個人資料夾名稱。
- 影片的暫存檔 `video/_work/`。

## 文件導覽

| 文件 | 什麼時候看 |
|---|---|
| [01_Windows環境建置.md](01_Windows環境建置.md) | 在 Windows 上重建 ngspice／Python／tectonic／ADS 環境，以及 Xschem Windows 版的狀態 |
| [02_VM版教學與截圖重製.md](02_VM版教學與截圖重製.md) | 在 WSL 用 Xschem＋ngspice 重拍截圖，再重產教學 PDF 與配音影片 |
| [03_ADS比對與報告重製.md](03_ADS比對與報告重製.md) | 重跑 T0–T12 一致性測試，重編 `report.pdf` |

## 目前結果（重跑時的對照基準）

| 項目（3.5 GHz） | ngspice | ADS（BSIM4 schematic） | 差 |
|---|---|---|---|
| M1 Id／gm | 3.563 mA／21.5 mS | 同卡 | Id 1e-4 % |
| S11 | −14.506 dB | — | ≤ 0.00014 dB（全頻段） |
| S21 | 6.513 dB | — | 同上 |
| S22 | −2.181 dB | — | 同上 |
| NF | 2.345 dB（`.noise`） | 2.39 dB（`nf[2]`） | 0.046 dB；全頻段最大 0.063 dB |

注意：ngspice-41 `.sp` 算出的 NF（4.32 dB）是錯的，NF 一律用 `.noise`。

## 尚未完成

- **Xschem Windows 版**：MSYS2 安裝檔已經下載，但這台機器的權限設定不允許自動執行安裝程式，所以還沒編譯，教學的附錄 A.2 也還沒補。在 WSL 的 VM 環境可以直接用 `xschem`，見 02 文件。
- 教學影片目前只有 ngspice 的部分。Xschem 段要等 VM 版截圖拍好後再加。
