# 01　Windows 環境建置

本文件整理這次在 Windows 主機上實際用到的工具和路徑。目標機的 repo 根目錄若不同，例如 `D:\cursor\openPDK`，把下文的 `<ROOT>` 換掉即可。

## 1. 工具一覽

| 用途 | 路徑（`<ROOT>` 相對） | 備註 |
|---|---|---|
| ngspice GUI（教學用） | `tools\Spice64\bin\ngspice.exe` | ngspice-41，有自己的視窗與繪圖 |
| ngspice 批次 | `tools\Spice64\bin\ngspice_con.exe -b x.cir` | Spice64 版 `meas sp` 會當掉、`meas noise` 不支援，所以腳本一律用 `print`／`wrdata` |
| ngspice 批次（比對腳本預設） | `tools\conda-ngspice\Library\bin\ngspice_con.exe` | 也是 ngspice-41。沒有這個時，`ng_extract.py` 會依序改找 Spice64、PATH，或環境變數 `NGSPICE`。兩者 T9 結果完全相同 |
| PDK 模型 | `pdk\Chipathon2025\models_updated_2025.07.19\ngspice` | `design.ngspice`、`sm141064.ngspice`（`typical`／`mimcap_typical`／`res_typical`） |
| LaTeX | `tools\tectonic\tectonic.exe` | 報告用 XeLaTeX 字型 Calibri＋Microsoft JhengHei，要在 Windows 編 |
| Python（ADS 腳本） | `tools\ads_mcp\.venv\Scripts\python.exe` | ADS 內建 Python 建的 venv，要能 `import keysight.ads.*`；也要有 numpy、matplotlib、Pillow |
| ADS | `C:\Program Files\Keysight\ADS2025_Update1` | 環境變數 `HPEESOF_DIR` 指到這裡 |
| ffmpeg（做影片） | 任何含 libx264＋aac 的 ffmpeg；可設環境變數 `FFMPEG` | 本機用 CST 附的 `C:\Program Files (x86)\CST Studio Suite 2023\Library\Misc\FFmpeg\ffmpeg.exe` |
| 語音（做影片） | Windows OneCore 語音：Microsoft Yating／Zhiwei／Hanhan（zh-TW） | 設定 → 時間與語言 → 語音 → 新增語音「中文（台灣）」。用 `tools\tts.ps1 -ListVoices` 檢查 |
| Chrome 或 Edge | 預設安裝路徑 | `md2pdf.py` 用 headless 列印 PDF |

## 2. ADS Python venv

```powershell
$env:HPEESOF_DIR = "C:\Program Files\Keysight\ADS2025_Update1"
cd <ROOT>\tools\ads_mcp
& "$env:HPEESOF_DIR\tools\python\python.exe" -m venv --system-site-packages .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt numpy matplotlib pillow
```

每次跑 ADS 腳本前都要先設定以下環境變數：

```powershell
$env:HPEESOF_DIR = "C:\Program Files\Keysight\ADS2025_Update1"
$env:HOME = $env:USERPROFILE
$env:PYTHONIOENCODING = "utf-8"
$py = "<ROOT>\tools\ads_mcp\.venv\Scripts\python.exe"
```

## 3. ngspice 快速驗證

```powershell
cd <ROOT>\docs\ngspice_tutorial
chcp 65001                       # 讓中文註解正常顯示
<ROOT>\tools\Spice64\bin\ngspice_con.exe -b lna_2_sp.cir
```

3.5 GHz 應印出：S11 = −14.5057 dB、S21 = 6.513389 dB、S22 = −2.18110 dB。
`lna_1_op.cir` 應印出：vb = 0.9013 V、M1 Id = 3.563 mA、gm = 21.51 mS。
`lna_3_noise.cir` 應印出：NF = 2.345 dB。

網表用相對路徑 `../../pdk/...` 讀模型，路徑是以網表所在的資料夾為起點，所以 `docs/ngspice_tutorial` 和 `pdk/` 必須保持在同一個 repo 裡。

## 4. Xschem Windows 版（狀態：未完成）

Xschem 官方沒有 Windows 安裝檔，MSYS2 也沒有 xschem 套件。可行的路線是在 **MSYS2 UCRT64** 裡從原始碼編譯：

1. 安裝 MSYS2：`msys2-x86_64-20261120.exe`，來源 <https://www.msys2.org/>，預設裝在 `C:\msys64`。這一步要使用者自己執行安裝程式。
2. 開「MSYS2 UCRT64」，執行 `pacman -Suy`，直到沒有更新為止。
3. 預計步驟（尚未在本機驗證）：

   ```bash
   pacman -S --needed git make mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-tcl \
       mingw-w64-ucrt-x86_64-tk mingw-w64-ucrt-x86_64-cairo mingw-w64-ucrt-x86_64-pkgconf \
       flex bison gawk
   git clone https://github.com/StefanSchippers/xschem.git && cd xschem
   ./configure --prefix=/ucrt64 && make -j && make install
   ```

   如果 configure 找不到 X11（Windows 版應該用 Tk 的 win32 後端），要看 Xschem 原始碼的 `INSTALL` 或 issue，以及有沒有 `--without-x` 之類的選項。

4. 驗證成功後，補進 `docs/ngspice_tutorial/GUIDE_ngspice_LNA.md` 的附錄 A.2。

**替代方案**：在 WSL Ubuntu 用 `apt` 或原始碼安裝的 Xschem 一定能跑，目標機也已經裝好了，見 02 文件。Windows 主機要用 WSL2 的話，BIOS 必須開啟虛擬化（本機目前沒開，WSL2 無法使用）。

## 5. 本機已知的小問題

- 在 PowerShell 用 `Set-Content`／`Out-File` 寫中文檔案容易變成亂碼。要產生中文檔案，請用 Python 寫，並指定 `encoding="utf-8"`。
- ngspice GUI 的 `cd` 要用正斜線，例如 `cd D:/cursor/openPDK/docs/ngspice_tutorial`。
- 主控台要先執行 `chcp 65001`，`ngspice_con` 印出的中文註解才不會變成亂碼。
