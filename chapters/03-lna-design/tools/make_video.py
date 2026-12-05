#!/usr/bin/env python3
"""Narrated tutorial video for GUIDE_LNA_Design.md — runs inside WSL Ubuntu.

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

usage:  python3 tools/make_video.py        -> video/LNA_Design_tutorial.mp4 / .srt / preview_*.png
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
NAME = "LNA_Design_tutorial"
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
TAG = "第三章 LNA 設計實戰"

# (image or None, chapter title, [sentences], highlight boxes in original image pixels or None)
SCENES = [
    (None, "第三章：LNA 設計實戰", [
        "歡迎來到第三章進階單元：LNA 設計實戰。",
        "前面我們模擬、畫佈局、跑驗證，用的都是一顆現成的 LNA 。這一章要回答：它的每一個元件值是怎麼決定的。",
        "先說明來源：這顆 LNA 來自專案裡的 RX 5G 接收機。我們依照它的設計腳本和最佳化紀錄，把設計過程重建出來，而且每一個設計決策都重新做一次實驗。",
    ], None),
    ("p_sch_lna.png", "1. 規格與架構", [
        "規格是 5G 的 n78 頻段，三點三到三點八 G 赫茲，S11 低於負十 dB ，雜訊指數低於三 dB ，電源一點八伏。",
        "架構選擇電感源極退化加疊接。關鍵在源極電感 L S ：它讓閘極看進去的阻抗長出一個實部，大小是 omega T 乘 L S 。",
        "電感理想上不產生雜訊，所以可以用它造出五十歐姆而不加雜訊，再用閘極電感 L G 抵消電容，完成匹配。",
    ], None),
    ("e0_baseline.png", "2. 公式與模擬的差距", [
        "從模擬讀出 M1 的參數：電流三點五六毫安，轉導二十一點五毫西門子，閘極電容兩百六十二飛法拉。",
        "公式算出的匹配中心是三點七一 G 赫茲，模擬是三點六九，幾乎一樣。",
        "但輸入阻抗實部，公式只有三十點七歐姆，模擬是三十八點九。多出來的八歐姆，來自串聯在輸入路徑上的損耗：電感電阻和閘極電阻。它們幫忙湊出五十歐姆，但它們是有雜訊的。",
    ], None),
    ("e4_bias.png", "3. 電晶體與偏壓", [
        "M1 用最短的零點二八微米閘極，總寬兩百微米，切成二十根 finger ，把閘極電阻降到四點三歐姆。",
        "偏壓由電流鏡產生。電流從一點九增加到三點六毫安， NF 改善零點四一 dB ；再加到五點一毫安，只改善零點一四 dB 。報酬遞減，所以取三點五毫安附近。",
        "也要注意，電流改變 gm ，匹配也跟著變，偏壓不是獨立的旋鈕。",
    ], None),
    ("e7_spiral.png", "4. PDK 沒有電感", [
        "MIM 電容和多晶矽電阻 PDK 都有，但 GF180 沒有電感元件。三顆電感是用頂層金屬自己畫的螺旋電感。",
        "電感值用修正 Wheeler 公式，損耗用 Yue Wong 模型，金屬電阻直接取自 PDK 的片電阻。",
        "Q 只有五到八，這是一點一微米厚頂層金屬的典型值；而且接近自振頻率時，等效電感比低頻值大，匹配要用等效值計算。",
    ], None),
    ("e1_ls.png", "5. L S 決定實部", [
        "第一個實驗：只改源極電感。輸入阻抗實部幾乎線性增加，斜率和 omega T 乘 L S 的公式一致。",
        "L S 越大，S11 越好，但它也是負回授，增益會下降。設計值零點五六奈亨，是頻寬剛好蓋住三點三 G 赫茲和增益之間的取捨。",
    ], None),
    ("e2_cex.png", "5. 為什麼要多一顆 C EX", [
        "閘極和源極之間多加的零點一三皮法拉電容，等於人為降低 omega T ，讓 L G 可以小一點、比較好做。",
        "實驗顯示它主要在移動匹配頻率：太小，匹配跑到四點一 G 赫茲；太大，掉到三點一，而且 NF 惡化將近零點九 dB 。",
        "一顆八微米見方的電容，就能把匹配移動幾百 M 赫茲，是一個很便宜的旋鈕。",
    ], None),
    ("e9_noise_budget.png", "6. 雜訊預算", [
        "NF 只告訴你總共多吵，要改善必須知道誰在吵。 ngspice 可以列出每個元件的雜訊貢獻。",
        "最重要的發現是：輸入電感 L G 的電阻，占輸出雜訊百分之十二點六，比電晶體 M1 本身的百分之十點九還多。",
        "它串聯在訊號源和電晶體之間，雜訊和訊號一起被放大，沒有辦法分開。",
    ], None),
    ("e3_q.png", "6. 如果電感更好呢", [
        "把 L G 換成理想電感， NF 從二點三五降到一點四五 dB ；其他兩顆電感加起來只影響零點四 dB 。",
        "這就是業界做低雜訊 LNA 時，常把 L G 放到晶片外，或使用較厚金屬製程的原因。",
        "不過 L G 理想化後 S11 變差，因為原本它的電阻也幫忙湊了五十歐姆。每個元件都互相牽動。",
    ], None),
    ("e5_cascode.png", "7. 疊接與穩定度", [
        "拿掉疊接電晶體 M2 ，結果和直覺不同： NF 反而從二點三五降到一點八一 dB ，因為 M2 自己也有雜訊。",
        "疊接換來的是反向隔離和穩定度： S12 從負十九改善到負四十五 dB ，穩定因子 K 從勉強大於一變成十四。",
        "在接收機裡，這代表本地振盪訊號不容易倒灌到天線。用零點五 dB 雜訊換穩定和隔離，是值得的交易。",
    ], None),
    ("e8_optimisation.png", "8. 數值最佳化", [
        "六個元件彼此牽動，所以原專案把規格寫成一個分數：增益減三倍 NF ，再加上匹配、頻率和穩定度的懲罰。權重本身就是設計決策。",
        "第一階段的粗網格有三百二十四點，但三百一十九點的增益峰值都落在掃描上限，最好只有十一點七 dB 。網格適合看趨勢，不適合找最佳點。",
        "第二階段用 Nelder Mead 法，一百一十次評估後收斂到增益二十五點八 dB 、 NF 二點二九 dB 。這是接混頻器負載的電壓增益，不是五十歐姆的 S21 。",
    ], None),
    ("p_fig_lna_gain.png", "9. 佈局後的問題", [
        "第一次把佈局寄生加回模擬，增益從二十五點八掉到十二點三 dB 。設計者把寄生分組，一組一組加回去找原因。",
        "源極到 L S 的細線有五點六歐姆， NF 升到三點一一 dB ，改走寬的頂層金屬修好；疊接閘極的去耦電容太遠，就近加七皮法拉。",
        "最後汲極諧振被走線電容拉低，重新掃描 C D 從零點二九調到零點二一皮法拉，增益回到二十三點八 dB 。",
    ], None),
    ("e0_smith.png", "10. 製程角與改進方向", [
        "五個製程角和八十五度下， NF 都低於三 dB ，最差二點九一 dB 。但快角的匹配從三點三九 G 赫茲才開始，沒蓋住頻段下緣，這是已知缺口。",
        "還能改進的方向，依影響大小：提高 L G 的 Q 、修正快角頻寬、縮短到混頻器的走線，以及加上真正晶片一定要有的 ESD 保護和焊墊電容。",
    ], None),
    (None, "總結", [
        "這一章我們看到： LNA 設計從公式出發，但公式只是起點；真正的答案來自一次調一個旋鈕的實驗、雜訊預算、數值最佳化，以及佈局後的修正。",
        "文件最後有五個練習，用 lna lab 點 py 幾秒鐘就能跑完，試著做出一顆更低雜訊或更省電的版本。謝謝收看。",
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
    (r"Nelder Mead", "Nelder Mead"), (r"Yue Wong", "Yue Wong"), (r"lna lab", "LNA lab"),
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
    for keep in ("02_0.png", "07_0.png", "10_0.png"):
        if (WORK / keep).exists():
            shutil.copy(WORK / keep, OUT / f"preview_{keep}")
    shutil.rmtree(WORK, ignore_errors=True)
    print(mp4, f"{t0:.1f} s", mp4.stat().st_size, "bytes", f"{len(items)} subtitles / {len(SCENES)} scenes")


if __name__ == "__main__":
    main()
