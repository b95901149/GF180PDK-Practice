#!/usr/bin/env python3
"""Narrated tutorial video for GUIDE_PDK_Xschem_WSL.md — runs inside WSL Ubuntu.

Same method as docs/ngspice_tutorial/tools/make_video.py (one scene = one image + chapter title,
one sentence = one subtitle + one TTS clip), ported to Linux:
  * TTS (two engines, TTS_ENGINE):
      edge    (default) Microsoft neural voices through edge-tts, natural Taiwanese Mandarin:
              zh-TW-HsiaoChenNeural (default), zh-TW-HsiaoYuNeural (female), zh-TW-YunJheNeural (male).
              Needs internet; the narration text is sent to Microsoft's online TTS service.
              Install once:  python3 -m venv /root/.venvs/tts && /root/.venvs/tts/bin/pip install edge-tts
      windows offline Windows OneCore voices via WSL interop + tools/tts.ps1 ("Microsoft Yating"),
              sounds more robotic but needs no network
  * ffmpeg: the Ubuntu package (apt install ffmpeg)
  * fonts: Microsoft JhengHei from /mnt/c/Windows/Fonts, falls back to Noto Sans CJK

usage:  python3 tools/make_video.py        -> video/PDK_Xschem_tutorial.mp4 / .srt / preview_*.png
env:    TTS_ENGINE=edge|windows   TTS_VOICE=zh-TW-HsiaoYuNeural   TTS_RATE=+0%  (edge) or 1.0 (windows)
        EDGE_TTS=/root/.venvs/tts/bin/edge-tts
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

TUT = Path(__file__).resolve().parents[1]
IMG = TUT / "img"
OUT = TUT / "video"
WORK = OUT / "_work"
NAME = "PDK_Xschem_tutorial"
W, H = 1920, 1080
TOP, BOTTOM = 96, 150
ENGINE = os.environ.get("TTS_ENGINE", "edge")
VOICE = os.environ.get("TTS_VOICE", "zh-TW-HsiaoChenNeural" if ENGINE == "edge" else "Microsoft Yating")
RATE = os.environ.get("TTS_RATE", "+0%" if ENGINE == "edge" else "1.0")
EDGE_TTS = os.environ.get("EDGE_TTS") or shutil.which("edge-tts") or "/root/.venvs/tts/bin/edge-tts"
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
FONT_CANDIDATES = [("/mnt/c/Windows/Fonts/msjhbd.ttc", "/mnt/c/Windows/Fonts/msjh.ttc"),
                   ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]
FONT_B, FONT_R = next(c for c in FONT_CANDIDATES if Path(c[0]).exists())
TAG = "GF180 PDK × Xschem（WSL）"

# (image or None, chapter title, [sentences], highlight boxes in original image pixels or None)
SCENES = [
    (None, "PDK 元件導覽與 Xschem 繪圖", [
        "歡迎來到 GF180 PDK 元件導覽與 Xschem 繪圖教學。",
        "這支影片是給修過微波系統導論、但還沒有太多量測經驗的同學。",
        "我們會在 Windows 的 WSL 裡，用一整套開源軟體，認識 PDK 有哪些元件、快速找到需要的元件、查電晶體參數，最後用 Xschem 畫一張電路圖並完成模擬。",
    ], None),
    ("t01_env_check.png", "1. 準備環境", [
        "首先打開 WSL 的 Ubuntu 終端機，切換到教學資料夾。Windows 的 D 槽，在 WSL 裡叫做 /mnt/d 。",
        "設定 PDK_ROOT 和 PDK 兩個環境變數，告訴所有工具 PDK 裝在哪裡、用哪一版。",
        "接著確認 xschem 、 ngspice 都找得到，版本分別是 3.4.4 和 45.2 。",
    ], None),
    ("t02_pdk_tree.png", "2. PDK 裡有什麼", [
        "PDK 是晶圓廠給設計者的說明書加零件庫。",
        "對我們最重要的有兩樣：xschem 資料夾裡的符號，用來畫電路圖；以及 ngspice 資料夾裡的模型檔，告訴模擬器每個元件的電氣行為。",
        "這一版的符號庫一共有六十個元件。",
    ], None),
    ("t02_pdk_tree.png", "2. 元件名稱怎麼讀", [
        "元件名稱其實有規則。例如 nfet_03v3 ，n 是 N 型， fet 是場效電晶體，零三 v 三代表額定三點三伏。",
        "cap_mim 是金屬絕緣層金屬電容，一 f 五 f F 代表每平方微米一點五飛法拉。 ppolyf_u_1k 是每方塊大約一千歐姆的多晶矽電阻。",
        "請特別注意額定電壓：模擬軟體不會阻止你加超過額定的電壓，但真的晶片會壞掉，就像量測前一定要先設好電源的限流一樣。",
    ], None),
    ("t03_catalog_summary.png", "3. 快速找元件：產生目錄", [
        "六十個元件一個一個看太慢，所以我們寫了一支小工具 pdk_catalog.py 。",
        "它直接讀本機 PDK 的符號檔和模型檔，整理出每個元件的種類、電壓、尺寸範圍和中文說明，並存成 CSV ，Excel 可以直接打開。",
        "統計結果是：電容十三個、二極體九個、電晶體十三個、電阻十五個、雙極電晶體十個。注意，PDK 裡沒有電感，射頻用的螺旋電感要自己畫，再用電磁模擬萃取模型。",
    ], None),
    ("t04_catalog_find.png", "3. 快速找元件：關鍵字搜尋", [
        "用 find 加關鍵字就能篩選，英文中文都可以，全部關鍵字都要符合才會列出。",
        "例如輸入 nmos 3.3v ，馬上找到 nfet_03v3 ，最小長度零點二八微米，模擬時要載入模型檔的 typical 段落。",
        "輸入電阻 poly ，就列出九種多晶矽電阻，射頻電路的偏壓電阻常用高阻的 ppolyf_u_1k 。",
    ], None),
    ("t05_catalog_show.png", "3. 快速找元件：單一元件細節", [
        "用 show 可以看單一元件的完整資料。",
        "接腳順序是汲極、閘極、源極、基極。 spiceprefix 是 X ，表示 PDK 的電晶體在 ngspice 裡是子電路，網表那一行要用 X 開頭。",
        "這個工具也會抓出有符號、但模型檔裡沒有的元件，例如十伏的 LDMOS ，挑元件時要避開。",
    ], None),
    ("x01_pdk_tests_index.png", "3. PDK 測試電路總表", [
        "第二種找法，是打開 PDK 內建的測試電路總表 0_top.sch 。",
        "畫面分成電晶體、電容、雙極電晶體、二極體、電阻五欄，每個綠框是一個元件的測試電路。",
        "點一下綠框，再按 e 就可以進到裡面，按 Ctrl e 回到上一層。",
    ], [(40, 195, 292, 893)]),
    ("x02_pdk_test_nfet.png", "3. 看懂測試電路", [
        "這是 nfet_03v3 的測試電路，告訴你三件事：符號怎麼接、要載入哪些模型、用什麼分析。",
        "自己畫新電路時，直接照抄左下角的 MODELS 方塊，最不會出錯。",
        "右邊的電流是負的，因為 SPICE 規定電流從電壓源的正端流進去才是正，這和用電源電錶量測時要注意電流方向是同一件事。",
    ], [(48, 698, 622, 802)]),
    ("t06_mos_quick_op.png", "4. 快速查電晶體參數", [
        "設計低雜訊放大器之前，最想知道的是：這顆電晶體在這個偏壓下， gm 多大、 Cgs 多大、能放大到幾 G 赫茲。",
        "mos_quick.py 一行指令就能回答。這裡是寬十微米、長零點二八微米，閘源電壓零點九伏。",
        "汲極電流兩百三十三微安，轉導一點二三毫西門子，閘源電容大約八點七飛法拉。",
        "fT 是電流增益降到一的頻率，大約十七 G 赫茲。經驗上工作頻率最好在 fT 的五分之一以下，所以拿來做三點五 G 赫茲的放大器剛好可以。",
    ], [(14, 180, 640, 201), (14, 333, 960, 372)]),
    ("t06_mos_quick_op.png", "4. 模擬和量測的差別", [
        "工具裡的 fT 用兩種方法算：一種是課本公式 gm 除以二 pi 乘 Cgg ，另一種是 AC 模擬汲極短路時的電流增益，和網路分析儀量 fT 的定義相同。",
        "真的晶片量到的 fT 會更低，因為模擬沒有佈局的寄生電容、閘極電阻和量測用的 pad ，量測時還要先做去嵌入，把 pad 的影響扣掉。",
    ], None),
    ("mos_sweep_nfet_03v3.png", "4. 掃描偏壓", [
        "加上 sweep 參數，工具會把閘源電壓從零掃到三點三伏，畫出三張圖。",
        "左圖是對數座標的電流，前段的直線是弱反轉；中圖是 gm 除以 Id ，代表每一毫安電流換到多少轉導，弱反轉時最省電。",
        "右圖是 fT 對電流，電流越大速度越快，到大約二點六毫安時達到峰值。選偏壓點，就是在這張圖上拿功耗換速度。",
    ], None),
    ("t08_xschem_launch.png", "5. 啟動 Xschem", [
        "接下來用 Xschem 畫電路圖。 Xschem 會讀目前資料夾的 xschemrc ，所以一定要先 cd 到 xschem 資料夾再啟動。",
        "這個設定檔會載入 PDK 的符號庫和模型路徑，並把網表和模擬結果放到 simulations 資料夾。",
    ], None),
    ("x03_new_empty.png", "5. 開新電路圖", [
        "選 File 、 New Schematic ，開一張空白的電路圖。右上角有 Netlist 、 Simulate 、 Waves 三個按鈕，等一下會用到。",
        "Xschem 幾乎所有操作都有快捷鍵，按鍵時滑鼠要停在畫布上。",
    ], None),
    ("x04_insert_symbol.png", "5. 插入元件", [
        "按 Insert 鍵，會跳出選擇符號的對話框。",
        "左邊點 PDK 的 symbols 資料夾，右邊選 nfet_03v3 點 sym ，按 OK ，再到畫布上點一下放下。下方的搜尋欄可以打關鍵字篩選。",
        "左邊紅色的 devices 是 Xschem 內建的通用元件，例如電壓源、接地和標籤。",
    ], [(252, 232, 436, 250), (452, 556, 560, 574)]),
    ("x05_place_nfet.png", "5. 放好電晶體", [
        "電晶體放好了。紅色小方塊是接腳：上面是汲極、左邊閘極、下面源極、右邊基極。",
        "旁邊的黃字顯示目前的 finger 數和寬長。",
    ], None),
    ("x06_edit_props.png", "5. 設定尺寸", [
        "雙擊電晶體，或選取後按 q ，打開屬性對話框，把寬度改成十 u ，也就是十微米。",
        "單位一定要寫。在 SPICE 裡，大寫 M 和小寫 m 一樣都是毫，百萬要寫 meg 。把一百萬歐姆寫成 1M ，模擬出來會變成一毫歐姆，這是初學者最常犯的錯。",
    ], [(702, 433, 760, 450)]),
    ("x07_sources_gnd.png", "5. 電壓源與接地", [
        "再從 devices 放兩個電壓源和四個接地。",
        "雙擊電壓源，一個命名為 VG ，值是零點九伏；另一個命名為 VD ，值是一點六五伏。",
    ], None),
    ("x08_wires_labels.png", "5. 連線與標籤", [
        "按 w 畫導線，從一個接腳的紅色方塊拉到另一個接腳。源極和基極接地。",
        "再放兩個網路標籤，命名為 g 和 d 。標籤名稱就是網表裡的節點名稱，除錯時比較好認。",
        "導線一定要接在接腳的端點上，只是交叉不會相連。選取導線按 k ，可以把整個相連的網路標亮來檢查。",
    ], None),
    ("x09_tb_complete.png", "5. 模型與分析指令", [
        "最後加上兩個文字方塊。 MODELS 方塊載入 PDK 模型；NGSPICE 方塊寫分析指令。",
        "op 先算工作點；dc 做巢狀掃描，外圈閘極電壓從零點六到一點八伏，內圈汲極電壓從零掃到三點三伏。",
        "let id 等於負的 i VD ，把電流換成流進汲極的正值，再用 write 存成 raw 檔，給右邊的波形圖使用。",
    ], [(24, 162, 736, 405), (24, 833, 552, 926)]),
    ("t09_netlist.png", "5. 產生網表", [
        "按右上角的 Netlist ，Xschem 會把電路圖轉成 ngspice 看得懂的文字網表。",
        "XM1 這一行的四個節點依序是汲極、閘極、源極、基極，接到 d 、 g 和地；模型路徑也已經自動換成真正的資料夾。",
        "網表如果出現 net1 、 net2 ，代表有線沒有接上標籤，先修好再模擬。",
    ], None),
    ("x11_simulate_xterm.png", "5. 執行模擬", [
        "按 Simulate ， Xschem 會開一個終端機視窗執行 ngspice 。",
        "工作點的汲極電流是兩百三十三微安，和剛才 mos_quick 算的完全一樣。用兩種方法交叉驗證同一個數字，是模擬和量測最好的習慣。",
        "看完後在 ngspice 提示符號後面打 quit 關掉視窗。",
    ], [(701, 694, 1040, 790)]),
    ("x12_waves.png", "5. 看波形", [
        "按住 Ctrl ，用滑鼠左鍵點綠色箭頭，就會載入模擬結果，畫出汲極電流對汲極電壓的曲線族。",
        "左邊斜線是線性區，電晶體像電阻；右邊平坦的是飽和區，電晶體像電流源，放大器要偏壓在這裡。",
        "飽和區的線微微往上斜，斜率就是輸出電導 gds 。",
    ], [(706, 243, 1434, 880), (658, 170, 732, 205)]),
    ("x13_lna_sch.png", "6. 延伸：RX-5G LNA", [
        "最後打開前一份教學模擬的低雜訊放大器電路圖。",
        "現在每個元件你都認得了： M1 、 M2 是 nfet_03v3 ，電容是 MIM 電容，偏壓電阻是 ppolyf_u_1k ，電感則是自己做的螺旋電感等效模型。",
    ], None),
    (None, "總結與提醒", [
        "今天我們認識了 GF180 PDK 的六十個元件，學會用關鍵字快速找元件、一行指令查電晶體參數，並用 Xschem 完成畫圖、網表和模擬。",
        "最後提醒三件事：先確認直流工作點，再看射頻；注意單位和電流方向；模型不是實物，真實晶片還有寄生和製程變異。",
        "更多細節和練習題，請看教學文件。謝謝收看。",
    ], None),
]


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


NO_START = set("，。、；：？！）」』,.;:?!)")


def wrap(text, fnt, width, draw):
    toks = re.findall(r"[A-Za-z0-9_./:\\\-+=*]+|\s+|.", text)
    lines, cur = [], ""
    for t in toks:
        if draw.textlength(cur + t, font=fnt) > width and cur.strip():
            if t[0] in NO_START:
                cur += t
                continue
            lines.append(cur.rstrip())
            cur = t.lstrip()
        else:
            cur += t
    if cur.strip():
        lines.append(cur.rstrip())
    return lines


def frame(img_name, title, subtitle, boxes, path):
    im = Image.new("RGB", (W, H), (24, 28, 36))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, TOP), fill=(31, 95, 153))
    d.text((40, TOP // 2), title, font=font(46, True), fill="white", anchor="lm")
    d.text((W - 40, TOP // 2), TAG, font=font(28), fill=(200, 220, 240), anchor="rm")
    area = (40, TOP + 20, W - 40, H - BOTTOM - 16)
    if img_name:
        src = Image.open(IMG / img_name).convert("RGB")
        aw, ah = area[2] - area[0], area[3] - area[1]
        s = min(aw / src.width, ah / src.height, 1.6)      # small terminal shots: enlarge, but not too blurry
        nw, nh = int(src.width * s), int(src.height * s)
        src = src.resize((nw, nh), Image.LANCZOS)
        x0, y0 = area[0] + (aw - nw) // 2, area[1] + (ah - nh) // 2
        im.paste(src, (x0, y0))
        d.rectangle((x0 - 2, y0 - 2, x0 + nw + 1, y0 + nh + 1), outline=(90, 100, 115), width=2)
        for b in boxes or []:
            d.rectangle([x0 + b[0] * s, y0 + b[1] * s, x0 + b[2] * s, y0 + b[3] * s], outline=(255, 196, 0), width=5)
    else:
        d.text((W // 2, H // 2 - 80), title, font=font(88, True), fill="white", anchor="mm")
        d.text((W // 2, H // 2 + 40), "GF180MCU · ciel · Xschem · ngspice · WSL Ubuntu", font=font(44), fill=(190, 210, 235), anchor="mm")
    d.rectangle((0, H - BOTTOM, W, H), fill=(0, 0, 0))
    fs = font(42)
    lines = wrap(subtitle, fs, W - 160, d)
    lh = 56
    y = H - BOTTOM + (BOTTOM - lh * len(lines)) // 2 + lh // 2
    for ln in lines:
        d.text((W // 2, y), ln, font=fs, fill="white", anchor="mm")
        y += lh
    im.save(path)


SPOKEN = [  # display text -> what the voice should say (longest / most specific first)
    (r"nfet_03v3", "N fet 零三 V 三"), (r"ppolyf_u_1k", "P poly F U 一 K"), (r"pdk_catalog\.py", "PDK catalog 點 py"),
    (r"mos_quick\.py", "MOS quick 點 py"), (r"mos_quick", "MOS quick"), (r"0_top\.sch", "零 top 點 sch"),
    (r"cap_mim", "cap M I M"), (r"spiceprefix", "spice prefix"), (r"xschemrc", "X schem RC"),
    (r"PDK_ROOT", "PDK root"), (r"Xschem|xschem", "X schem"), (r"ngspice", "N G spice"), (r"\bPDK\b", "P D K"),
    (r"\bWSL\b", "W S L"), (r"/mnt/d", "斜線 M N T 斜線 D"), (r"\bMIM\b", "M I M"), (r"\bLDMOS\b", "L D MOS"),
    (r"\bCSV\b", "C S V"), (r"\bSPICE\b", "spice"), (r"\bgds\b", "G D S"), (r"\bgm\b", "G M"), (r"\bCgg\b", "C G G"),
    (r"\bCgs\b", "C G S"), (r"\bfT\b", "F T"), (r"\bId\b", "I D"), (r"\bVG\b", "V G"), (r"\bVD\b", "V D"),
    (r"\bi VD\b", "I V D"), (r"\bXM1\b", "X M 一"), (r"\bM1\b", "M 一"), (r"\bM2\b", "M 二"), (r"\bop\b", "O P"),
    (r"\bdc\b", "D C"), (r"\bAC\b", "A C"), (r"\bpad\b", "pad"), (r"\braw\b", "raw"), (r"net1", "net 一"), (r"net2", "net 二"),
    (r"\b1M\b", "一 大寫 M"), (r"\bmeg\b", "M E G"), (r"\bpi\b", "派"), (r"\bCtrl e\b", "Control E"), (r"\bCtrl\b", "Control"),
    (r"\bq\b", "Q"), (r"\bw\b", "W"), (r"\bk\b", "K"), (r"\be\b", "E"), (r"\bg\b", "G"), (r"\bd\b", "D"), (r"\bu\b", "U"),
    (r"3\.4\.4", "三點四點四"), (r"45\.2", "四十五點二"), (r"\b3\.3v\b", "三點三 V"), (r"\bnmos\b", "N MOS"),
    (r"\bfet\b", "fet"), (r"\bsym\b", "sym"), (r"\bOK\b", "O K"), (r"RX-5G LNA", "R X 5 G LNA"), (r"\bLNA\b", "L N A"),
]


def spoken(t):
    for a, b in SPOKEN:
        t = re.sub(a, b, t)
    return t


def wav_seconds(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def winpath(p: Path) -> str:
    return subprocess.run(["wslpath", "-w", str(p)], capture_output=True, text=True, check=True).stdout.strip()


def tts(tsv: Path, outdir: Path):
    if ENGINE == "edge":
        return tts_edge(tsv, outdir)
    ps = shutil.which("powershell.exe") or "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", winpath(TUT / "tools" / "tts.ps1"),
                    "-In", winpath(tsv), "-OutDir", winpath(outdir), "-Voice", VOICE, "-Rate", RATE],
                   check=True, stdout=subprocess.DEVNULL)


def tts_edge(tsv: Path, outdir: Path):
    """One mp3 per line from the edge-tts CLI (4 in parallel, retried), converted to wav for timing."""
    outdir.mkdir(parents=True, exist_ok=True)
    jobs = [ln.split("\t", 1) for ln in tsv.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def one(job):
        i, text = job
        mp3, wav = outdir / f"{i}.mp3", outdir / f"{i}.wav"
        for attempt in range(6):
            r = subprocess.run([EDGE_TTS, "--voice", VOICE, f"--rate={RATE}", "--text", text, "--write-media", str(mp3)],
                               capture_output=True, text=True)
            if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 1000:
                break
            time.sleep(2 + 3 * attempt)
        else:
            raise SystemExit(f"edge-tts failed for line {i} ({VOICE}): {r.stderr[-400:]}\n"
                             "Try again later, pick another TTS_VOICE, or use TTS_ENGINE=windows.")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000", "-ac", "1", str(wav)], check=True)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, jobs))


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    items = []
    for si, (img, title, sents, boxes) in enumerate(SCENES):
        for k, s in enumerate(sents):
            items.append((f"{si:02d}_{k}", img, title, s, boxes))
    tsv = WORK / "lines.tsv"
    tsv.write_text("\n".join(f"{i}\t{spoken(s)}" for i, _, _, s, _ in items), encoding="utf-8")
    tts(tsv, WORK / "wav")
    seg_list, srt, t0 = [], [], 0.0
    for n, (i, img, title, s, boxes) in enumerate(items):
        png = WORK / f"{i}.png"
        frame(img, title, s, boxes, png)
        wav = WORK / "wav" / f"{i}.wav"
        dur = wav_seconds(wav) + 0.45
        seg = WORK / f"{i}.mp4"
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "25", "-i", str(png), "-i", str(wav),
                        "-af", "apad", "-t", f"{dur:.3f}", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                        "-r", "25", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", str(seg)], check=True)
        seg_list.append(f"file '{seg.as_posix()}'")

        def ts(x):
            h, r = divmod(x, 3600)
            m, s2 = divmod(r, 60)
            return f"{int(h):02d}:{int(m):02d}:{int(s2):02d},{int((s2 % 1) * 1000):03d}"
        srt.append(f"{n + 1}\n{ts(t0)} --> {ts(t0 + dur - 0.2)}\n{s}\n")
        t0 += dur
    (WORK / "list.txt").write_text("\n".join(seg_list), encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    mp4 = OUT / f"{NAME}.mp4"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(WORK / "list.txt"),
                    "-c", "copy", "-movflags", "+faststart", str(mp4)], check=True)
    (OUT / f"{NAME}.srt").write_text("\n".join(srt), encoding="utf-8")
    for keep in ("07_0.png", "09_0.png", "22_0.png"):
        if (WORK / keep).exists():
            shutil.copy(WORK / keep, OUT / f"preview_{keep}")
    shutil.rmtree(WORK, ignore_errors=True)
    print(mp4, f"{t0:.1f} s", mp4.stat().st_size, "bytes", f"{len(items)} subtitles / {len(SCENES)} scenes")


if __name__ == "__main__":
    main()
