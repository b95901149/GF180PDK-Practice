#!/usr/bin/env python3
"""Narrated tutorial video for GUIDE_VACASK_RF.md (appendix B: VACASK HB and an openEMS inductor) — runs inside WSL Ubuntu.

Same method as docs/vacask_tutorial/tools/make_video.py (one scene = one image or a slide drawn here
("table", header, rows) / ("bullets", lines), one sentence = one subtitle + one TTS clip).
  * TTS: edge-tts (Microsoft neural voices, zh-TW-HsiaoChenNeural by default; the narration text is
    sent to Microsoft's online TTS service). Install once:
        python3 -m venv /root/.venvs/tts && /root/.venvs/tts/bin/pip install edge-tts
  * ffmpeg: the Ubuntu package (apt install ffmpeg)
  * fonts: Microsoft JhengHei from /mnt/c/Windows/Fonts, falls back to Noto Sans CJK
    (slides avoid characters JhengHei lacks: superscripts, the Unicode minus, <=)

usage:  python3 tools/make_video.py [--frames]   -> video/VACASK_RF_tutorial.mp4 / .srt / preview_*.png
env:    TTS_VOICE=zh-TW-HsiaoYuNeural   TTS_RATE=+0%   EDGE_TTS=/root/.venvs/tts/bin/edge-tts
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
NAME = "VACASK_RF_tutorial"
W, H = 1920, 1080
TOP, BOTTOM = 96, 150
VOICE = os.environ.get("TTS_VOICE", "zh-TW-HsiaoChenNeural")
RATE = os.environ.get("TTS_RATE", "+0%")
EDGE_TTS = os.environ.get("EDGE_TTS") or shutil.which("edge-tts") or "/root/.venvs/tts/bin/edge-tts"
FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"
FONT_CANDIDATES = [("/mnt/c/Windows/Fonts/msjhbd.ttc", "/mnt/c/Windows/Fonts/msjh.ttc"),
                   ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]
FONT_B, FONT_R = next(c for c in FONT_CANDIDATES if Path(c[0]).exists())
TAG = "附錄 B　VACASK HB × openEMS"
SUB = "第 0 章的 LNA · 諧波平衡 · openEMS（GPU）· LG 螺旋電感"

T_WHY = ("bullets", [
    "非線性指標（P1dB、諧波、IM3、IIP3）都是穩態頻譜",
    "沒有 HB：跑暫態 → 等穩態 → FFT → 每個功率重跑",
    "    雙音頻差 1 MHz：要模擬好幾微秒才有一個週期",
    "HB：直接解每個頻率的振幅與相位",
    "    一個功率點約 2 秒，掃描時用上一點的解接續",
    "ngspice 沒有 HB；VACASK 0.3.4 有 HB、HBAC、PSS"])
T_KEYS = ("bullets", [
    "1. 先跑 1 階 HB 存解（store），再當高階的起點（nodeset）",
    "    直接解會 NaN；用 op 的解當起點會當掉",
    "2. 容差收緊：reltol 1e-7、vntol 1e-12、abstol 1e-15",
    "    否則 -40 dBm 的 IM3 差 1 到 2 dB",
    "3. sweep 不能掃頂層參數",
    "    把訊號源包成 subckt，掃 instance 的參數"])
T_B3 = ("table", ["階數", "頻率數", "-10 dBm 增益", "-10 dBm IM3 低／高", "時間"], [
    ["3", "-", "不收斂", "不收斂", "-"],
    ["5", "31", "5.0765 dB", "-29.307／-29.450", "9.8 s"],
    ["7", "57", "5.0824 dB", "-29.331／-29.466", "18.6 s"],
    ["9", "91", "5.0827 dB", "-29.267／-29.449", "48.5 s"]])
T_GPU = ("table", ["MSL_NotchFilter 範例", "時間", "陷波頻率", "陷波深度"], [
    ["CPU（4 執行緒）", "182.3 s", "3.6711 GHz", "-52.909 dB"],
    ["GPU（RTX 3080）", "4.2 s", "3.6711 GHz", "-52.880 dB"]])
T_GPU_B = ("bullets", [
    "CUDA 13.2 工具包（NVIDIA 的 WSL 套件庫）",
    "    不要在 WSL 裝 Linux 驅動，驅動由 Windows 提供",
    "    CUDA 12.8 和 Ubuntu 26.04 的 glibc 衝突",
    "只取 AMD 的 HIP 標頭檔（ROCm 7.2 以上）",
    "OPENEMS_HIP_AS_CUDA：把 HIP 當 CUDA 編譯",
    "Python 只要加 engine='gpu'，約 5000 M cells/s"])
T_STACK = ("table", ["項目", "設定"], [
    ["金屬高度", "PDK 的 Magic 技術檔（gf180mcuD.tech）"],
    ["螺旋本體", "Metal4 + Via4 + MetalTop，4.68 到 6.83 um"],
    ["氧化層", "er 4.0（由 PDK 面積電容反推）"],
    ["矽基板", "10 S/m，截到 200 um，底面 PEC"],
    ["接地參考", "螺旋外 15 um 的 PEC 接地環"],
    ["埠", "兩個 50 ohm 集總埠"]])
T_RES = ("table", ["LG，3.5 GHz", "L", "Q", "SRF"], [
    ["解析模型（spiral.py）", "5.02 nH", "7.76", "8.6 GHz"],
    ["openEMS coarse（345 萬格）", "4.52 nH", "4.44", "9.29 GHz"],
    ["openEMS fine（1265 萬格）", "4.52 nH", "4.47", "9.33 GHz"]])
T_SENS = ("table", ["改變的設定", "L", "Q", "判讀"], [
    ["網格 coarse 到 fine", "+0.2 %", "+0.7 %", "已收斂"],
    ["底面 PEC 到 PML", "+0.3 %", "-0.4 %", "沒有影響"],
    ["加氮化矽保護層", "+0.3 %", "-0.5 %", "只影響 SRF"],
    ["接地環移遠", "+16 %", "-6 %", "影響最大"]])
T_GDS = ("table", ["4.5 圈 LG，3.5 GHz", "L", "Q", "SRF"], [
    ["解析模型", "5.32 nH", "8.36", "7.55 GHz"],
    ["openEMS（GDS 匯入，1043 萬格）", "4.24 nH", "4.41", "9.53 GHz"]])
T_B6 = ("table", ["LNA，3.5 GHz", "LG 解析", "LG openEMS", "差"], [
    ["S21", "6.52 dB", "5.45 dB", "-1.07 dB"],
    ["NF", "2.71 dB", "3.62 dB", "+0.90 dB"],
    ["S11 最低點", "3.73 GHz", "3.96 GHz", "+0.23 GHz"],
    ["輸入 P1dB", "-6.79 dBm", "-5.94 dBm", "+0.85 dB"],
    ["IIP3（低側）", "3.32 dBm", "4.11 dBm", "+0.79 dB"]])
T_SUM = ("bullets", [
    "HB 和暫態 + FFT 差 0.004 dB，同精度快兩百倍以上",
    "5 階 HB 就夠；box 要設 immax = 2 x nharm",
    "openEMS 用 GPU：細網格一個電感一小時內",
    "openEMS 的 Q 只有解析模型的六成，損耗在基板",
    "LNA 換上 openEMS 電感：NF 多 0.9 dB",
    "兩種模型的差，不是晶片量測；接地參考最關鍵"])

# (image file / slide / None, chapter title, [sentences])
SCENES = [
    (None, "附錄 B：VACASK 的諧波平衡與 openEMS 電感", [
        "歡迎來到附錄 B 。附錄 A 證明了 VACASK 的直流、 S 參數和雜訊，都和 ngspice 一致。",
        "這個附錄只做 VACASK 擅長、而 ngspice 沒有的分析：諧波平衡，也就是 HB 。電路仍然是第零章的 LNA 。",
        "後半段，我們用開源的電磁模擬器 openEMS ，在 GPU 上重新算一次 LNA 的閘極電感 LG ，再放回 LNA 看差多少。",
        "這一章由 Claude Code 完成，作者本人只做審閱。計畫由 Fable 審核， openEMS 的安裝與自動化由 Sonnet ，比對和撰寫由 Opus 負責。",
    ]),
    (T_WHY, "為什麼 RF 要用 HB", [
        "放大器的非線性指標，像 P1dB 、諧波、 IM3 和 IIP3 ，都是穩態的頻譜。",
        "沒有 HB 的模擬器，只能跑暫態，等電路穩定，再做 FFT ，而且每一個輸入功率都要重跑。",
        "HB 直接解每一個頻率的振幅和相位。掃描功率時，用上一點的解當起點，一個點只要一兩秒。",
    ]),
    (T_KEYS, "第一份 HB 網表：三個要點", [
        "第一，不能從零直接解高階的 HB ，會出現 NaN 。先跑一階的 HB 把解存起來，再當高階 HB 的起點。",
        "第二，容差要收緊。預設容差下，負四十 dBm 的 IM3 電壓低於收斂底限，會差一到兩 dB 。",
        "第三， sweep 不能掃頂層參數。要把訊號源包成子電路，掃它的參數。",
        "HB 的小訊號增益是六點五一五零七 dB ，和附錄 A 的 S21 只差十萬分之四 dB 。",
    ]),
    ("b1_single_tone.png", "單音：增益壓縮與諧波（B1）", [
        "單音從負四十掃到正十 dBm ，五十一點只要一點四秒。輸入的 P1dB 是負六點八 dBm 。",
        "在負十 dBm 用暫態對照，增益差零點零零零七 dB ，三次諧波差零點零一四 dB 。暫態要跑一百六十奈秒才穩定。",
    ]),
    ("b2_two_tone.png", "雙音：IM3 與 IIP3（B2）", [
        "雙音的 IM3 斜率是三點零零六，頻差十 MHz 時， IIP3 是三點三二 dBm 。",
        "頻差一 MHz 時， HB 和兩種暫態加 FFT 的 IM3 差在零點零零四 dB 以內。",
        "但速度差很多。同樣的精度，暫態一個功率點要九分鐘， HB 只要兩秒。要畫出這樣三十六點的曲線，暫態要五個半小時。",
    ]),
    (T_B3, "HB 要幾階才夠（B3）", [
        "HB 只算有限個頻率。三階會失敗，五階、七階、九階在接近壓縮時，差不到零點零七 dB ，所以五階就夠。",
        "另外發現一個文件沒寫的地方：盒形截斷仍然受 immax 限制，結果和菱形完全一樣。要真正的盒形，要把 immax 設成兩倍的 nharm 。",
    ]),
    (T_GPU_B, "安裝 openEMS，並用 GPU 計算", [
        "openEMS 是開源的時域有限差分電磁模擬器。 Ubuntu 二六點零四沒有套件，從原始碼編譯。",
        "它新版的 GPU 引擎是用 HIP 寫的。在 NVIDIA 顯示卡上，可以把 HIP 當成 CUDA 編譯，只需要 HIP 的標頭檔。",
        "注意不要在 WSL 裡裝 Linux 的驅動，驅動由 Windows 提供。 CUDA 十二點八和 Ubuntu 二六點零四的 glibc 衝突，要用十三點二。",
    ]),
    (T_GPU, "GPU vs CPU：官方範例", [
        "用官方的微帶線陷波濾波器範例檢查。 CPU 四執行緒要一百八十二秒， RTX 3080 只要四點二秒，快了四十多倍。",
        "陷波頻率完全一樣，深度差零點零三 dB 。後面的電感模擬全部用 GPU ，每秒約五十億格。",
    ]),
    ("em_lg_geometry.png", "LG 的 openEMS 模型", [
        "LG 是三點五圈的方形螺旋，線寬十微米，外徑兩百二十三點五微米。",
        "螺旋本體是 Metal4 、 Via4 和 MetalTop 疊成的一塊導體，跨接線用 Metal3 。兩個五十歐姆的埠，從外圈的接地環接到兩端。",
    ]),
    (T_STACK, "疊層從哪裡來", [
        "PDK 的線上文件有片電阻和電容表，但沒有金屬厚度。高度從 PDK 安裝目錄裡的 Magic 技術檔取得。",
        "氧化層的介電常數，用 PDK 的面積電容反推，大約是四。矽基板的電阻率、接地環的位置，則是估計值。",
    ]),
    (T_RES, "結果：L、Q 與自振頻率", [
        "三點五 G 赫茲，解析模型的 L 是五點零二奈亨利， Q 是七點七六。",
        "openEMS 的 L 是四點五二，低了一成；自振頻率高了零點七 G 赫茲。粗網格和細網格只差零點二趴，網格已經收斂。",
        "差最多的是 Q ，只有解析模型的六成。串聯支路的 Q 其實有十點六，損耗主要在經過氧化層到矽基板的並聯支路。",
    ]),
    ("em_lg_LQ.png", "L、Q 隨頻率的變化", [
        "這張圖是 L 和 Q 隨頻率的變化。實線是解析模型，綠線是 openEMS 的細網格，紫色虛線是從晶片 GDS 匯入的版本。",
        "openEMS 的 Q 在兩 G 赫茲附近就到頂，解析模型要到將近五 G 赫茲。",
    ]),
    (T_SENS, "收斂與敏感度", [
        "我們改了網格、基板厚度、底面邊界和保護層，結果都只差幾趴以內。",
        "影響最大的是接地環的位置。環移遠， L 就多了百分之十六。因為在 openEMS 裡，電感是埠到接地參考整個迴路的電感，解析模型沒有這一項。",
    ]),
    ("em_lg_gds_geometry.png", "從晶片 GDS 匯入", [
        "所以我們再從晶片的 GDS 直接匯入一次，用版圖上真的 Metal1 接地面當參考，周圍的金屬也一起放進來。",
        "要注意的是， GDS 裡的 LG 是第五章最佳化過的四點五圈，不是第零章 LNA 的三點五圈，所以只和同一幾何的解析模型比。",
    ]),
    (T_GDS, "第五章的 Q 改善，openEMS 看不到", [
        "第五章用解析模型，把 Q 從七點七六提高到八點三六。但 openEMS 看不到這個改善，三點五圈是四點四七，四點五圈是四點四一。",
        "因為解析模型的 Q 主要由金屬電阻決定，而 openEMS 的 Q 被基板損耗限制，加寬線寬幫助不大。",
    ]),
    ("b6_em_vs_analytic.png", "把 openEMS 的電感放回 LNA（B6）", [
        "最後，把 openEMS 的結果擬合成 π 模型，頻帶內 L 的誤差零點一四趴，放回第零章的 LNA ，只換 LG 。",
        "L 變小，輸入匹配往上移， S11 的最低點從三點七三移到三點九六 G 赫茲。 Q 變低，雜訊指數多了零點九 dB 。",
    ]),
    (T_B6, "LNA 的變化", [
        "增益少了一點零七 dB 。閘極上的訊號變小， P1dB 和 IIP3 因此改善了約零點八 dB ，換算到輸出，線性度沒有變好。",
        "這是兩種模型之間的差，不是晶片量測。要判斷哪一個對，需要晶片量測，或代工廠的電感模型。",
    ]),
    (T_SUM, "總結", [
        "總結這個附錄。 VACASK 的 HB 和暫態加 FFT 一致到零點零零四 dB ，同樣精度快了兩百倍以上，五階就夠。",
        "openEMS 用 GPU 計算，一顆電感的細網格在一小時內完成。它的 Q 只有解析模型的六成，換回 LNA 後 NF 多零點九 dB 。",
        "電磁模擬最關鍵的是接地參考，要和實際的版圖一致。謝謝收看。",
    ]),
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


def slide(spec, d, area):
    """Draw a table or bullet slide inside area."""
    x0, y0, x1, y1 = area
    d.rounded_rectangle(area, radius=18, fill=(34, 40, 52), outline=(70, 80, 98), width=2)
    if spec[0] == "bullets":
        fs = font(46)
        lh = min(96, (y1 - y0 - 80) // len(spec[1]))
        y = y0 + 60 + lh // 2
        for ln in spec[1]:
            sub = ln.startswith("    ")
            x = x0 + (150 if sub else 80)
            if not sub:
                d.ellipse((x - 34, y - 8, x - 18, y + 8), fill=(0, 184, 148))
            d.text((x, y), ln.strip(), font=font(40) if sub else fs, fill=(185, 200, 220) if sub else "white", anchor="lm")
            y += lh
        return
    _, head, rows = spec
    n = len(head)
    fh, fr = font(38, True), font(38)
    widths = [max(d.textlength(str(r[c]), font=fr) for r in rows + [head]) + 60 for c in range(n)]
    scale = min(1.0, (x1 - x0 - 80) / sum(widths))
    if scale < 1.0:
        fh, fr = font(int(38 * scale), True), font(int(38 * scale))
        widths = [w * scale for w in widths]
    lh = min(110, (y1 - y0 - 60) // (len(rows) + 1))
    xs = [x0 + 40]
    for w in widths[:-1]:
        xs.append(xs[-1] + w)
    y = y0 + 30 + lh // 2
    for c, h in enumerate(head):
        d.text((xs[c] + 10, y), h, font=fh, fill=(0, 184, 148), anchor="lm")
    y += lh
    for r in rows:
        d.line((x0 + 30, y - lh // 2, x1 - 30, y - lh // 2), fill=(70, 80, 98), width=2)
        for c, v in enumerate(r):
            d.text((xs[c] + 10, y), v, font=fh if c == 0 else fr, fill="white" if c else (200, 215, 235), anchor="lm")
        y += lh


def frame(spec, title, subtitle, path):
    im = Image.new("RGB", (W, H), (24, 28, 36))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, TOP), fill=(31, 95, 153))
    d.text((40, TOP // 2), title, font=font(46, True), fill="white", anchor="lm")
    d.text((W - 40, TOP // 2), TAG, font=font(28), fill=(200, 220, 240), anchor="rm")
    area = (40, TOP + 20, W - 40, H - BOTTOM - 16)
    if isinstance(spec, str):
        src = Image.open(IMG / spec).convert("RGB")
        aw, ah = area[2] - area[0], area[3] - area[1]
        s = min(aw / src.width, ah / src.height, 1.6)
        nw, nh = int(src.width * s), int(src.height * s)
        src = src.resize((nw, nh), Image.LANCZOS)
        bx0, by0 = area[0] + (aw - nw) // 2, area[1] + (ah - nh) // 2
        im.paste(src, (bx0, by0))
        d.rectangle((bx0 - 2, by0 - 2, bx0 + nw + 1, by0 + nh + 1), outline=(90, 100, 115), width=2)
    elif spec:
        slide(spec, d, (area[0] + 60, area[1] + 20, area[2] - 60, area[3] - 10))
    else:
        d.text((W // 2, H // 2 - 80), title, font=font(88, True), fill="white", anchor="mm")
        d.text((W // 2, H // 2 + 40), SUB, font=font(44), fill=(190, 210, 235), anchor="mm")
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
    (r"\bdBm\b", "D B M"), (r"P1dB", "P 1 D B"), (r"\bIIP3\b", "I I P 3"), (r"\bIM3\b", "I M 3"),
    (r"\bopenEMS\b", "open E M S"), (r"\bGPU\b", "G P U"), (r"\bCPU\b", "C P U"), (r"\bFFT\b", "F F T"),
    (r"\bGDS\b", "G D S"), (r"\bLG\b", "L G"), (r"\bNaN\b", "N A N"), (r"\bMHz\b", "M 赫茲"),
    (r"RTX 3080", "R T X 三零八零"), (r"\bHIP\b", "H I P"), (r"\bimmax\b", "I M max"), (r"\bnharm\b", "N harm"),
    (r"Metal4", "Metal 四"), (r"Via4", "Via 四"), (r"Metal3", "Metal 三"), (r"Metal1", "Metal 一"),
    (r"\bglibc\b", "G lib C"), (r"\bsweep\b", "sweep"), (r"\bClaude Code\b", "Claude Code"),
    (r"\bNF\b", "N F"), (r"\bS11\b", "S 一一"), (r"\bS21\b", "S 二一"), (r"\bdB\b", "D B"),
    (r"\bLNA\b", "L N A"), (r"\bPDK\b", "P D K"), (r"\bMIM\b", "M I M"), (r"\bGF180\b", "G F 一八零"),
    (r"\bM1\b", "M 一"), (r"RX 5G", "R X 5 G"), (r"ngspice", "N G spice"), (r"\bADS\b", "A D S"),
    (r"\bRF\b", "R F"), (r"\bWSL\b", "W S L"), (r"\bHB\b", "H B"), (r"HBAC", "H B A C"), (r"\bPSS\b", "P S S"),
    (r"\bMPI\b", "M P I"), (r"\bKLU\b", "K L U"), (r"BSIM4", "B SIM 四"), (r"VACASK", "VA cask"),
    (r"OpenVAF", "Open V A F"), (r"ng2vc", "N G 2 V C"), (r"\bsed\b", "S E D"), (r"\bns\b", "奈秒"),
    (r"\bnf\b", "N F"), (r"\bopt\b", "opt"), (r"HSPICE", "H spice"), (r"PSpice", "P spice"),
]


def spoken(t):
    for a, b in SPOKEN:
        t = re.sub(a, b, t)
    return t


def wav_seconds(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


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
            raise SystemExit(f"edge-tts failed for line {i} ({VOICE}): {r.stderr[-400:]}")
        subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "48000", "-ac", "1", str(wav)], check=True)

    with ThreadPoolExecutor(4) as ex:
        list(ex.map(one, jobs))


def main(frames_only=False):
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    items = []
    for si, (spec, title, sents) in enumerate(SCENES):
        for k, s in enumerate(sents):
            items.append((f"{si:02d}_{k}", spec, title, s))
    if frames_only:                      # quick layout check: first frame of every scene
        for i, spec, title, s in items:
            if i.endswith("_0"):
                frame(spec, title, s, OUT / f"check_{i}.png")
        return
    tsv = WORK / "lines.tsv"
    tsv.write_text("\n".join(f"{i}\t{spoken(s)}" for i, _, _, s in items), encoding="utf-8")
    tts_edge(tsv, WORK / "wav")
    seg_list, srt, t0 = [], [], 0.0
    for n, (i, spec, title, s) in enumerate(items):
        png = WORK / f"{i}.png"
        frame(spec, title, s, png)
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
    for keep in ("00_0.png", "04_0.png", "10_0.png"):
        if (WORK / keep).exists():
            shutil.copy(WORK / keep, OUT / f"preview_{keep}")
    shutil.rmtree(WORK, ignore_errors=True)
    print(mp4, f"{t0:.1f} s", mp4.stat().st_size, "bytes", f"{len(items)} subtitles / {len(SCENES)} scenes")


if __name__ == "__main__":
    import sys
    main(frames_only="--frames" in sys.argv)
