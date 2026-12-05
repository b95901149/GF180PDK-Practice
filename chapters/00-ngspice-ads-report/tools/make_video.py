"""Narrated tutorial video: screenshots + subtitles + Microsoft zh-TW TTS (Yating).

Each scene is one image with a chapter title; each sentence of a scene is one
subtitle and one TTS clip, so subtitles stay in sync with the voice.

usage: python make_video.py            (writes video/ngspice_LNA_tutorial.mp4)
needs: tools/tts.ps1 (Windows OneCore voices), an ffmpeg with libx264 + aac
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

TUT = Path(__file__).resolve().parents[1]
IMG = TUT / "img"
OUT = TUT / "video"
WORK = OUT / "_work"
W, H = 1920, 1080
TOP, BOTTOM = 96, 150
VOICE = os.environ.get("TTS_VOICE", "Microsoft Yating")
FFMPEG_CANDIDATES = [
    os.environ.get("FFMPEG", ""),
    r"C:\Program Files (x86)\CST Studio Suite 2023\Library\Misc\FFmpeg\ffmpeg.exe",
    shutil.which("ffmpeg") or "",
]
FONT = r"C:\Windows\Fonts\msjhbd.ttc"
FONT_R = r"C:\Windows\Fonts\msjh.ttc"

# (image or None, chapter title, [sentences], optional highlight boxes in image pixels)
SCENES = [
    (None, "ngspice 操作教學", [
        "歡迎來到 ngspice 操作教學。",
        "這支影片會帶你在 Windows 上，用 GF180 製程模型，模擬一顆 3.5 GHz 的低雜訊放大器。",
        "我們依序做三件事：直流工作點、S 參數，以及雜訊指數。",
    ], None),
    ("s01_spice64_bin.png", "1. 準備環境：確認 ngspice", [
        "首先打開 PowerShell，切換到專案資料夾。",
        "ngspice 放在 tools 底下的 Spice64 資料夾，有兩個執行檔。",
        "ngspice.exe 有自己的視窗，可以畫圖，適合學習；ngspice_con.exe 在終端機裡執行，適合批次模擬。",
        "輸入 ngspice_con -v，看到 ngspice-41 的版本訊息，就表示可以使用。",
    ], None),
    ("s02_tutorial_folder.png", "1. 準備環境：教學資料夾", [
        "教學用的檔案放在 docs 底下的 ngspice_tutorial 資料夾。",
        "裡面有三份網表，分別對應工作點、S 參數和雜訊三個步驟。",
        "三份網表的電路完全相同，只有最後的分析指令不一樣。",
    ], [(300, 235, 560, 325)]),
    ("lna_schematic.png", "1. 要模擬的電路", [
        "這是我們要模擬的電路：一顆電感源極退化的疊接式低雜訊放大器。",
        "輸入經過 CIN 和 LG 進到 M1 的閘極，源極的 LS 和 LG 一起完成五十歐姆的輸入匹配。",
        "M2 疊在 M1 上方，提高增益和反向隔離；LD、CD、CC 組成輸出匹配。",
    ], None),
    ("s03_notepad_top.png", "2. 認識網表：PDK 模型", [
        "用記事本打開 lna_2_sp.cir。",
        "第一行是標題，ngspice 一定會把第一行當成電路名稱；星號開頭的是註解。",
        "點 include 和點 lib 這幾行讀入 GF180 的模型，typical 是電晶體的典型製程角落，另外兩行是 MIM 電容和電阻。",
        "下面的點 subckt 是螺旋電感的等效電路，包含串聯的電感、電阻，以及對基板的寄生電容和電阻。",
    ], [(10, 140, 870, 215)]),
    ("s04_notepad_lna_subckt.png", "2. 認識網表：LNA 子電路", [
        "這一段是 LNA 本體的子電路，接腳依序是輸入、輸出、電源、偏壓和地。",
        "元件名稱的第一個字母決定種類：R 是電阻、C 是電容、X 是子電路。",
        "PDK 的電晶體也是子電路，例如 Xm1 這一行，寬一百微米、長零點二八微米、十根 finger、並聯兩顆。",
    ], [(10, 222, 925, 244)]),
    ("s05_notepad_bottom.png", "2. 認識網表：埠與分析指令", [
        "網表最後是電源、偏壓電路，以及兩個五十歐姆的埠。",
        "V1 和 V2 後面的 portnum 和 z0，告訴 ngspice 這是做 S 參數用的第一埠和第二埠。",
        "點 control 到點 endc 之間是 ngspice 的指令稿，決定要跑什麼分析、畫什麼圖。最後一定要有點 end。",
    ], [(10, 118, 340, 172), (10, 190, 560, 375)]),
    ("s06_ngspice_start.png", "3. 啟動 ngspice", [
        "到 Spice64 的 bin 資料夾，雙擊 ngspice.exe。",
        "視窗上方是輸出區，最下面一行是指令輸入框。",
    ], None),
    ("s07_type_cd.png", "3. 切換到教學資料夾", [
        "在輸入框打 cd，加上教學資料夾的路徑，然後按 Enter。注意在 ngspice 裡，路徑要用正斜線。",
        "網表裡的模型路徑是相對路徑，會以網表所在的資料夾為起點；先切換資料夾，檔名可以打得短，輸出的資料也會存在這裡。",
    ], [(0, 284, 754, 309)]),
    ("s08_op_result.png", "4. 步驟一：直流工作點", [
        "輸入 source lna_1_op.cir，ngspice 會讀入網表，並自動執行裡面的 op 分析。",
        "閘極偏壓是零點九零一伏，M2 的汲極是一點七七伏。",
        "M1 的汲極電流是三點五六毫安，轉導是二十一點五毫西門子。工作點正確，後面的模擬才有意義。",
    ], [(0, 143, 345, 267)]),
    ("s09_sp_text.png", "5. 步驟二：S 參數", [
        "接著輸入 source lna_2_sp.cir，執行 S 參數分析，頻率從 2.5 到 4.5 GHz，每 10 MHz 一點。",
        "輸出區印出第一百點，也就是 3.5 GHz 的結果：S11 是負十四點五 dB，S21 是六點五 dB。",
    ], None),
    ("s10_sp_plot.png", "5. 步驟二：S 參數曲線", [
        "同時會跳出圖形視窗。綠色是 S11，代表輸入反射，越低越好，最低點大約在 3.7 GHz。",
        "紅色是 S21，也就是增益；藍色是 S22，輸出反射。",
        "在圖上拖一個框可以放大，點一下可以讀出座標。",
    ], None),
    ("s11_noise_text.png", "6. 步驟三：雜訊指數", [
        "最後輸入 source lna_3_noise.cir，用 noise 分析算雜訊指數。",
        "這份網表把輸入換成五十歐姆源阻，輸出接一個不計雜訊的五十歐姆負載。",
        "ngspice 算出等效輸入雜訊，再以兩百九十 K 的源阻雜訊為參考換算成 NF。3.5 GHz 的 NF 是二點三五 dB。",
    ], None),
    ("s12_nf_plot.png", "6. 步驟三：NF 曲線", [
        "NF 曲線在 3.45 GHz 附近最低，往高頻逐漸變差。",
        "請注意，這一版 ngspice 用 sp 分析直接算出的 NF 並不正確，要用 noise 分析，結果才和 ADS 一致。",
    ], None),
    ("s14_batch_mode.png", "7. 批次模式", [
        "需要重複模擬很多次時，可以改用 ngspice_con 加 -b 的批次模式，在 PowerShell 裡直接執行網表。",
        "先輸入 chcp 65001，把終端機切成 UTF-8，中文註解才不會變成亂碼。",
        "批次模式不能畫圖，plot 會被略過，但 print 和 wrdata 都會照常執行。",
    ], None),
    ("s13_wrdata_txt.png", "7. 匯出資料", [
        "wrdata 指令把結果存成文字檔，每一行是一個頻率點。",
        "每個向量前面都會重複一次頻率欄，用 Python 或 Excel 讀進來，就可以自己畫圖。",
    ], None),
    (None, "總結", [
        "我們完成了 LNA 的直流工作點、S 參數和雜訊指數模擬。",
        "在 3.5 GHz，S11 是負十四點五 dB，S21 是六點五 dB，NF 是二點三五 dB。",
        "接下來可以試試教學文件最後的練習，改變源極電感、偏壓電流或製程角落，看看結果怎麼變化。謝謝收看。",
    ], None),
]


def font(size, bold=False):
    return ImageFont.truetype(FONT if bold else FONT_R, size)


NO_START = set("，。、；：？！）」』,.;:?!)")


def wrap(text, fnt, width, draw):
    # tokens: runs of ASCII word chars stay together; CJK chars are single tokens
    toks = re.findall(r"[A-Za-z0-9_./:\\\-+=*]+|\s+|.", text)
    lines, cur = [], ""
    for t in toks:
        if draw.textlength(cur + t, font=fnt) > width and cur.strip():
            if t[0] in NO_START:          # keep punctuation on the previous line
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
    d.text((W - 40, TOP // 2), "ngspice × GF180 LNA", font=font(28), fill=(200, 220, 240), anchor="rm")
    area = (40, TOP + 20, W - 40, H - BOTTOM - 16)
    if img_name:
        src = Image.open(IMG / img_name).convert("RGB")
        aw, ah = area[2] - area[0], area[3] - area[1]
        s = min(aw / src.width, ah / src.height)
        nw, nh = int(src.width * s), int(src.height * s)
        src = src.resize((nw, nh), Image.LANCZOS)
        x0, y0 = area[0] + (aw - nw) // 2, area[1] + (ah - nh) // 2
        im.paste(src, (x0, y0))
        d.rectangle((x0 - 2, y0 - 2, x0 + nw + 1, y0 + nh + 1), outline=(90, 100, 115), width=2)
        for b in boxes or []:
            bx = [x0 + b[0] * s, y0 + b[1] * s, x0 + b[2] * s, y0 + b[3] * s]
            d.rectangle(bx, outline=(255, 196, 0), width=5)
    else:
        d.text((W // 2, H // 2 - 80), title, font=font(96, True), fill="white", anchor="mm")
        d.text((W // 2, H // 2 + 40), "用 GF180 PDK 模擬 RX-5G LNA（Windows 版）", font=font(48), fill=(190, 210, 235), anchor="mm")
    # subtitle bar
    d.rectangle((0, H - BOTTOM, W, H), fill=(0, 0, 0))
    fs = font(42)
    lines = wrap(subtitle, fs, W - 160, d)
    lh = 56
    y = H - BOTTOM + (BOTTOM - lh * len(lines)) // 2 + lh // 2
    for ln in lines:
        d.text((W // 2, y), ln, font=fs, fill="white", anchor="mm")
        y += lh
    im.save(path)


SPOKEN = [  # display text -> what the voice should say
    (r"ngspice_con", "N G spice con"), (r"ngspice", "N G spice"), (r"\bcd\b", "C D"),
    (r"\.cir", " 點 cir"), (r"\.exe", " 點 exe"), (r"lna_", "LNA "), (r"\bop\b", "O P"),
    (r"\bNF\b", "N F"), (r"\bsp\b", "S P"), (r"MIM", "M I M"), (r"UTF-8", "U T F 8"),
    (r"chcp 65001", "C H C P 六五零零一"), (r"PowerShell", "Power Shell"), (r"\bdB\b", "D B"),
    (r"GHz", "G 赫茲"), (r"MHz", "M 赫茲"), (r"\bK\b", "K"), (r"\bS11\b", "S 一一"), (r"\bS21\b", "S 二一"), (r"\bS22\b", "S 二二"),
    (r" -v\b", " 減 V"), (r" -b\b", " 減 B"),
]


def spoken(t):
    for a, b in SPOKEN:
        t = re.sub(a, b, t)
    return t


def wav_seconds(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def main():
    ff = next(c for c in FFMPEG_CANDIDATES if c and Path(c).exists())
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    items = []
    for si, (img, title, sents, boxes) in enumerate(SCENES):
        for k, s in enumerate(sents):
            items.append((f"{si:02d}_{k}", img, title, s, boxes))
    tsv = WORK / "lines.tsv"
    tsv.write_text("\n".join(f"{i}\t{spoken(s)}" for i, _, _, s, _ in items), encoding="utf-8")
    subprocess.run(["powershell", "-NoProfile", "-File", str(TUT / "tools" / "tts.ps1"), "-In", str(tsv),
                    "-OutDir", str(WORK / "wav"), "-Voice", VOICE], check=True, stdout=subprocess.DEVNULL)
    seg_list = []
    srt = []
    t0 = 0.0
    for n, (i, img, title, s, boxes) in enumerate(items):
        png = WORK / f"{i}.png"
        frame(img, title, s, boxes, png)
        wav = WORK / "wav" / f"{i}.wav"
        dur = wav_seconds(wav) + 0.45
        seg = WORK / f"{i}.mp4"
        subprocess.run([ff, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "25", "-i", str(png), "-i", str(wav),
                        "-af", "apad", "-t", f"{dur:.3f}", "-c:v", "libx264", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                        "-r", "25", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", str(seg)], check=True)
        seg_list.append(f"file '{seg.as_posix()}'")
        def ts(x):
            h, r = divmod(x, 3600); m, s2 = divmod(r, 60)
            return f"{int(h):02d}:{int(m):02d}:{int(s2):02d},{int((s2 % 1) * 1000):03d}"
        srt.append(f"{n + 1}\n{ts(t0)} --> {ts(t0 + dur - 0.2)}\n{s}\n")
        t0 += dur
    (WORK / "list.txt").write_text("\n".join(seg_list), encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    mp4 = OUT / "ngspice_LNA_tutorial.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(WORK / "list.txt"),
                    "-c", "copy", "-movflags", "+faststart", str(mp4)], check=True)
    (OUT / "ngspice_LNA_tutorial.srt").write_text("\n".join(srt), encoding="utf-8")
    # keep a few frames as a preview, drop the rest of the work dir
    for keep in ("01_0.png", "08_0.png", "11_0.png"):
        if (WORK / keep).exists():
            shutil.copy(WORK / keep, OUT / f"preview_{keep}")
    shutil.rmtree(WORK, ignore_errors=True)
    print(mp4, f"{t0:.1f} s", mp4.stat().st_size)


if __name__ == "__main__":
    main()
