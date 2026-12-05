#!/usr/bin/env python3
"""Narrated tutorial video for GUIDE_RX5G_System.md — runs inside WSL Ubuntu.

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

usage:  python3 tools/make_video.py        -> video/RX5G_System_tutorial.mp4 / .srt / preview_*.png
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
NAME = "RX5G_System_tutorial"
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
TAG = "第四章 RX-5G 綜合實戰"

# (image or None, chapter title, [sentences], highlight boxes in original image pixels or None)
SCENES = [
    (None, "第四章：RX 5G 綜合實戰", [
        "歡迎來到第四章綜合實戰。前三章我們分別練了模擬、畫圖、佈局驗證，以及單一顆 LNA 的設計。",
        "這一章把它們全部串起來：一個真正的系統專案，怎麼從一句規格，一步一步做到一顆完整的晶片、一份報告和一份交接文件。",
        "範例是專案裡的 RX 5G 接收前端，包含 LNA 、混頻器、 VCO 、 LO 緩衝器、濾波器和偏壓，全部做在 GF180 上。",
        "為了確認教材的每個數字都站得住，我們在 WSL 裡把整個專案從頭重跑了一次。",
    ], None),
    ("f0_roadmap.png", "整體路線圖", [
        "整個專案分成十二個步驟：規格、預算、架構、數值來源、區塊設計、系統組裝、佈局、驗證、寄生抽出、佈局後除錯、系統指標，最後是報告與交接。",
        "注意圖上往回走的箭頭。真實的專案不是一條直線，佈局後發現問題，常常要回到前面重新調整。",
    ], None),
    ("t01_setup.png", "0. 建立工作副本", [
        "開始之前，先用 setup workcopy 這支腳本，把專案複製到 WSL 自己的工作區。",
        "這樣你怎麼改、怎麼跑，都不會弄髒原本的資料和參考結果。",
        "另外一個重要設定：在 spice init 裡寫入 num threads 等於一。 ngspice 預設每個行程開滿所有核心，好幾個模擬同時跑時會互相搶 CPU ，慢十到二十倍。",
    ], None),
    ("p_fig_sys_spec.png", "1. 規格與頻率規劃", [
        "第一步，把做一個 5G 接收機，變成一張可以檢查的數字表：頻段三點三到三點八 G 赫茲，系統增益大於二十五 dB ， LNA 雜訊指數低於三 dB ，功耗低於五十毫瓦。",
        "架構選擇低中頻：本地振盪三點六 G 赫茲，中頻一百 M 赫茲，避開直流偏移和閃爍雜訊。",
        "代價是鏡像頻率在三點七 G 赫茲，就在頻段裡面，前面的濾波器擋不掉。寫規格的時候，也要寫下這個架構沒有處理哪些問題。",
    ], None),
    ("b1_budget.png", "2. 系統預算", [
        "還沒畫任何電路之前，先用 Friis 公式和串接 IIP3 公式做預算，把系統規格分配給每個區塊。",
        "用規劃值算， LNA 十五 dB 增益加上混頻器，系統增益二十五 dB ，雜訊指數三點五 dB ， IIP3 負十一 dBm 。",
        "這張圖是系統設計的核心取捨： LNA 增益越高，雜訊越好，但線性度越差。原專案最後增益做到二十八點六 dB ，線性度果然成了弱項，預算表一開始就預告了這件事。",
    ], None),
    ("p_fig_sys_block.png", "3. 架構與電源", [
        "系統由六個方塊組成：LNA 、 Gilbert 混頻器、 LC VCO 、 LO 緩衝器、 π 型低通加 Wilkinson 分配器，以及偏壓電路。",
        "電源分成三組。 VCO 獨立一組，避免它的大電流漣波耦合進 LNA 。混頻器三層電晶體疊起來，所以用三點三伏。",
        "偏壓只用一個一百微安的參考電流，經電流鏡分給所有區塊。量測時調一個電流，就能同比例調整全部電路。",
    ], None),
    ("t03_blocks.png", "4、5. 數值來源與區塊測試", [
        "所有元件值都放在 design 點 py 這一個檔案裡，註解要寫為什麼，不只寫是什麼。",
        "每個區塊都要有自己的測試平台：一個指令，三十秒內印出所有關鍵指標。",
        "這裡可以看到 LNA 佈局前後的 S 一一和雜訊指數、混頻器九 dB 的轉換增益，以及 VCO 三點六 G 赫茲的振盪頻率，都和原報告一致。",
    ], None),
    ("p_fig_mixer.png", "5. 混頻器與 VCO", [
        "混頻器的公式上限是十三點九 dB ，模擬只有九 dB 。差距來自正弦波 LO 和寄生電容。公式給上限，模擬給實際，報告要說明差多少、為什麼。",
        "兩個掃描決定了設計點： LO 振幅超過零點四五伏後增益飽和，負載電阻一到一點三千歐最好。",
        "VCO 的調諧範圍是三點四五到三點九二 G 赫茲，涵蓋三點六 G 赫茲，並留下給製程變異和佈局後頻偏的裕度。",
    ], None),
    ("t04_system.png", "6. 系統組裝", [
        "把所有區塊、焊墊模型和去耦電容接成一個網表，跑暫態模擬。佈局前的系統轉換增益是三十點零八 dB 。",
        "重跑時我們踩到一個坑：直接跑只得到二十七點一 dB 。因為 design 點 py 裡的 C D 已經是佈局後重調的值，佈局前的條件要另外指定。",
        "單一數值來源只存最新的值。要重現舊的結果，必須另外記錄當時的條件。",
    ], None),
    ("p_lay_chip_nofill.png", "7. 全晶片佈局", [
        "全晶片一點八六乘一點五毫米。 RF 輸入和 LNA 放左邊，路徑最短； LO 輸出放右邊，遠離 RF 輸入。",
        "先定好每一層金屬的用途再畫線：最厚的 Metal 5 走 RF 訊號和電感， Metal 4 走電源， Metal 1 整面接地。",
        "佈局由程式產生，同時輸出每段走線的電阻、電容、電感，給下一步的寄生模擬使用。",
    ], None),
    ("t06_chip_drc.png", "8. DRC 與 LVS lite", [
        "原專案的全晶片 DRC 是零違規。但我們改用 PDK 官方的規則檔重跑，發現了兩類問題。",
        "第一， MSLOT 規則：寬度超過三十微米的金屬必須開槽，整面接地的 Metal 1 就違反了。第二，晶片沒有做填充，金屬密度只有一成左右，規定要三成以上。",
        "教訓是：零違規只對那一份規則檔有效。正式下線前，一定要用晶圓廠指定的最新規則檔，主規則、密度、天線都要跑。",
    ], None),
    ("t05_lvs_lite.png", "8. LVS lite", [
        "LVS lite 檢查佈局的連通性：同一條網路有兩個名字就是短路，同一個名字落在兩條網路就是斷路。",
        "三百三十三個標籤、三十八條網路，沒有短路也沒有斷路。但它不檢查元件尺寸，真正下線前還是要做完整的 LVS 。",
    ], None),
    ("p_fig_lna_gain.png", "9、10. 寄生抽出與佈局後除錯", [
        "這是整個專案最花時間、也最能學到東西的一步。第一次把寄生加回去，增益從二十五點八掉到十二點三 dB 。",
        "除錯方法是二分法：寄生一組一組加回去，很快鎖定電源線。結果一半的問題來自寄生模型本身，分支電阻被錯誤地串成一條。",
        "接著修佈局：疊接閘極就近加去耦電容、拓寬源極的窄頸、重調 C D ，最後用 V TUNE 把中頻鎖回一百 M 赫茲，系統增益回到二十八點六 dB 。",
        "記得成對調整：先鎖頻率，再比增益，否則你比較的是兩個不同頻率點的增益。",
    ], None),
    ("f2_iip3_slope.png", "11. 線性度：檢查 IM3 斜率", [
        "系統指標包含 P1dB 和 IIP3 。這裡有一個很重要的檢查：三階互調產物，輸入每增加一 dB ，輸出要增加三 dB 。",
        "左圖是原報告的資料，兩個 IM3 的斜率只有一點七和二點二，低功率時被雜訊底卡住，所以負十六 dBm 並不可靠。",
        "右圖是我們重跑的 v 一點一版本，下側產物斜率三點零三，可信度最高， IIP3 大約負十四點三 dBm 。到實驗室用頻譜分析儀量 IIP3 時，也是一樣的道理。",
    ], None),
    ("t08_noise.png", "11. 系統雜訊與相位雜訊", [
        "混頻器有大訊號的 LO ，不能用小訊號的雜訊分析，所以用暫態雜訊模擬來算系統雜訊指數。",
        "重跑得到三點六六 dB ，原報告三點三 dB ，在一個標準差之內。要報告四十到一百六十 M 赫茲的平均，窄窗的值每次都在跳。",
        "ngspice 沒有週期穩態分析，相位雜訊改用 Leeson 公式估計，在一 M 赫茲偏移約負一百零四 dBc 。替代方法可以用，但要寫明是估計值和它的假設。",
    ], None),
    ("p_fig_power_area.png", "12. 功耗、面積與交接", [
        "總功耗三十三毫瓦，其中 VCO 加緩衝器占一半，五十歐姆的終端是主要代價。",
        "和文獻比較時，要誠實寫出比較差的地方：線性度落後、面積偏大，而且這是佈局後模擬，不是晶片量測。",
        "最後是交接文件：做到哪裡、怎麼重現、關鍵決策、踩過的坑和下一步建議。寫交接文件最好的時機，是踩到坑的當下。",
    ], None),
    ("t09_summary.png", "13. 重跑結果", [
        "整個專案改成單執行緒後，大約二十五分鐘可以重跑一次。所有區塊和佈局前系統都完全重現。",
        "對不上的地方都找得到原因：沒記錄的條件、模擬器版本、雜訊模擬的統計誤差。我們還發現同一份網表用不同版本的 ngspice ，振盪頻率差了四十 M 赫茲。",
        "對不上的時候，按順序排除：條件、工具版本、統計誤差，最後才是方法本身。",
    ], None),
    (None, "總結", [
        "這一章我們走完了一個系統專案的十二個步驟。真正的系統設計，是規格、預算、模擬、佈局和驗證之間不斷來回。",
        "文件最後列出了這顆晶片還沒完成的事，例如鏡像抑制、金屬開槽與填充、完整 LVS 和製程角，都可以當作你的專題題目。謝謝收看。",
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
        d.text((W // 2, H // 2 + 40), "GF180MCU · ngspice · 螺旋電感模型 · 最佳化", font=font(44), fill=(190, 210, 235), anchor="mm")
    d.rectangle((0, H - BOTTOM, W, H), fill=(0, 0, 0))
    fs = font(42)
    lines = wrap(subtitle, fs, W - 160, d)
    lh = 56
    y = H - BOTTOM + (BOTTOM - lh * len(lines)) // 2 + lh // 2
    for ln in lines:
        d.text((W // 2, y), ln, font=fs, fill="white", anchor="mm")
        y += lh
    im.save(path)


SPOKEN = [
    (r"\bNF\b", "N F"), (r"\bS11\b", "S 一一"), (r"\bS12\b", "S 一二"), (r"\bS21\b", "S 二一"), (r"\bdB\b", "D B"),
    (r"\bLNA\b", "L N A"), (r"\bPDK\b", "P D K"), (r"\bMIM\b", "M I M"), (r"\bESD\b", "E S D"), (r"\bGF180\b", "G F 一八零"),
    (r"\bL G\b", "L G"), (r"\bL S\b", "L S"), (r"\bC EX\b", "C E X"), (r"\bC D\b", "C D"), (r"\bM1\b", "M 一"), (r"\bM2\b", "M 二"),
    (r"\bgm\b", "G M"), (r"\bK\b", "K"), (r"RX 5G", "R X 5 G"), (r"\bn78\b", "N 七八"), (r"ngspice", "N G spice"),
    (r"IIP3", "I I P 3"), (r"P1dB", "P 1 D B"), (r"IM3", "I M 3"), (r"dBm", "D B M"), (r"dBc", "D B C"),
    (r"VCO", "V C O"), (r"LO", "L O"), (r"RF", "R F"), (r"DRC", "D R C"), (r"LVS", "L V S"),
    (r"WSL", "W S L"), (r"CPU", "C P U"), (r"MSLOT", "M slot"), (r"V TUNE", "V tune"), (r"LC", "L C"),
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
    for keep in ("00_0.png", "10_0.png", "13_0.png"):
        if (WORK / keep).exists():
            shutil.copy(WORK / keep, OUT / f"preview_{keep}")
    shutil.rmtree(WORK, ignore_errors=True)
    print(mp4, f"{t0:.1f} s", mp4.stat().st_size, "bytes", f"{len(items)} subtitles / {len(SCENES)} scenes")


if __name__ == "__main__":
    main()
