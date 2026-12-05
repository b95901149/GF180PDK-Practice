# GF180 PDK 元件導覽與 Xschem 繪圖教學（WSL 版）

對象：修過「微波系統導論」、量測經驗不多的同學。全部在 WSL Ubuntu 裡用開源軟體完成（ciel GF180MCU PDK、Xschem 3.4.4、ngspice 45.2、Python 3）。

| 檔案 | 內容 |
|---|---|
| [GUIDE_PDK_Xschem_WSL.md](GUIDE_PDK_Xschem_WSL.md)（`.pdf`、`.html`） | 主教學文件 |
| `video/PDK_Xschem_tutorial.mp4`、`.srt` | 中文配音教學影片（1920×1080，字幕燒在畫面上，另附 srt） |
| [pdk_catalog.md](pdk_catalog.md)、`pdk_catalog.csv` | PDK 60 個元件的目錄（由 `tools/pdk_catalog.py` 產生） |
| `tools/pdk_catalog.py` | 元件目錄與關鍵字搜尋：`find nmos 3.3v`、`show nfet_03v3` |
| `tools/mos_quick.py` | 一行指令查 MOSFET 工作點參數（Id、gm、gds、Cgs、fT…），`--sweep` 畫 Id／gm/Id／fT 圖 |
| `xschem/xschemrc`、`xschem/tb_nfet_char.sch` | Xschem 設定檔與教學中畫的 nfet I–V 測試電路 |
| `tools/shoot.sh`、`tools/shots.tcl` | 在 Xvfb 虛擬螢幕裡自動重拍所有截圖 |
| `tools/make_video.py`、`tools/tts.ps1` | 產生配音影片：預設用微軟神經語音 zh-TW-HsiaoChenNeural（edge-tts，需連網）；`TTS_ENGINE=windows` 改用離線的 Windows Yating 語音 |
| `tools/md2pdf.py` | Markdown → HTML → PDF（WSL 呼叫 Windows 的 Edge） |

## 快速開始

```bash
cd /mnt/d/cursor/openPDK/docs/xschem_pdk_tutorial
export PDK_ROOT=/root/.ciel PDK=gf180mcuD
python3 tools/pdk_catalog.py find nmos 3.3v
python3 tools/mos_quick.py nfet_03v3 --w 10u --l 0.28u --vgs 0.9 --vds 1.65
cd xschem && xschem &
```

## 重新產生所有輸出

```bash
bash tools/shoot.sh                               # 截圖 → img/
python3 tools/md2pdf.py GUIDE_PDK_Xschem_WSL.md   # → .html / .pdf
python3 tools/make_video.py                       # → video/
```

配音引擎（擇一）：

- **預設：微軟神經語音**（語氣自然、台灣口音）。先安裝一次 `python3 -m venv /root/.venvs/tts && /root/.venvs/tts/bin/pip install edge-tts`。需要連網，旁白文字會送到微軟的線上語音服務。換聲音：`TTS_VOICE=zh-TW-HsiaoYuNeural`（女）或 `zh-TW-YunJheNeural`（男）；調語速：`TTS_RATE=-5%`。
- **離線：Windows 內建語音**：`TTS_ENGINE=windows python3 tools/make_video.py`（Microsoft Yating，較機械）。

額外需要的 apt 套件：`ffmpeg imagemagick xdotool xvfb openbox xterm x11-xserver-utils python3-pil python3-matplotlib python3-numpy fonts-noto-cjk`。

製作方式沿用 `docs/ngspice_tutorial/`（交接包 `openPDK_LNA_handoff_20261204`）：截圖 → Markdown 文件 → `md2pdf.py` 轉 PDF → `make_video.py` 以「一張圖一個場景、一句話一段字幕與語音」合成影片。差別是這一版全部在 WSL 裡執行，截圖由腳本在虛擬螢幕中自動拍攝，可以完整重現。
