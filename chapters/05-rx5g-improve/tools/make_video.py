#!/usr/bin/env python3
"""Narrated tutorial video for GUIDE_RX5G_Improve.md (sections 1-12) — runs inside WSL Ubuntu.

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

usage:  python3 tools/make_video.py        -> video/RX5G_Improve_tutorial.mp4 / .srt / preview_*.png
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
NAME = "RX5G_Improve_tutorial"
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
TAG = "第五章 RX-5G 延伸實戰"

# (image or None, chapter title, [sentences], highlight boxes in original image pixels or None)
SCENES = [
    (None, "第五章：RX-5G 的完整改善計畫", [
        "歡迎來到第五章。第四章最後，我們列出了 RX 5G 還沒做、或做得不夠好的七件事。",
        "這一章是一份完整的改善計畫：先逐一處理全系統製程角、 LNA 的 ff 角頻寬、完整 LVS 、 LNA 輸出走線、 ESD 保護、鏡像抑制和線性度。",
        "接著做電感最佳化，把所有修改整合成第二版晶片 v2 ，最後跑 DRC 、 LVS 和十五個角落的系統模擬，交出最終產出。",
        "每個題目都照同一個順序：先量出問題有多大，找出原因，提出修正，再驗證修正。",
    ], None),
    ("f1_corner_cg.png", "1. 全系統製程角", [
        "第一個題目是全系統製程角。注意每個角落都要先把 LO 鎖在三點六 G 赫茲，就像真實晶片裡的 PLL ，否則中頻跑掉，增益根本不能比。",
        "看灰色長條，原設計在 ff 角少了十 dB ，在 ss 角八十五度甚至變成負八 dB 。",
        "把增益拆成兩段，發現 LNA 在各角落只變化正負二點五 dB ，問題全部在混頻器。",
    ], None),
    ("s_mixer.png", "1. 混頻器電路：負載電阻在哪裡", [
        "先看混頻器的電路。 RF 對管把電壓轉成電流， LO 開關把電流交替送到兩邊，負載電阻再把電流轉回電壓。",
        "所以中頻增益和負載電阻成正比，負載電阻一變，增益就跟著變。",
    ], None),
    ("s_poly.png", "1. 找出原因：電阻材料", [
        "增益掉了，先看直流工作點。混頻器的電流在各角落幾乎不變，但負載電阻上的壓降，從零點二伏變到二點五伏。",
        "原因是負載電阻用了矽化物多晶矽。左邊是有矽化物的多晶矽，電流走在上面的金屬矽化物；右邊用 RESISTOR 層擋住矽化物，電流才走在多晶矽本身。",
    ], None),
    ("f1_res_corner.png", "1. 電阻在角落的變化", [
        "矽化物多晶矽的片電阻在 ff 角只有一歐姆，在 ss 角變成十五歐姆，一顆一千歐姆的電阻，變成一百五十到兩千歐姆。",
        "它是拿來當導線的，不是精密電阻。改成高阻多晶矽之後，變化只剩正負百分之二十。",
        "修正之後， ss 角八十五度從負八 dB 回到將近二十 dB ， ff 角也恢復正常。",
    ], None),
    ("s_lna_esd.png", "2. LNA 在 ff 角的頻寬", [
        "第二個題目， LNA 在 ff 角的輸入匹配往上偏，三點三 G 赫茲沒有涵蓋到。",
        "最便宜的旋鈕是圖中的 C EX ，也就是 M1 閘極到源極的外加電容。把它從零點一三加到零點二一 pF ，六個角落的 S11 都低於負十 dB 。",
        "代價是 NF 多零點一二 dB 。先找最便宜的旋鈕，是這一題的重點。",
    ], None),
    ("f3_lvs_steps.png", "3. 完整 LVS", [
        "第三個題目，用 PDK 官方的 KLayout 規則檔做全晶片 LVS 。第一次跑，一顆電容都配對不到。",
        "一步一步修：佈局缺了 MIM 的標記層，規則檔在這個 MIM 選項下沒有把極板接到繞線層，還有假元件、對稱電路的命名和參數容差。",
        "最後一關是五條網路不符，它們的共同點是都接到一顆參數有警告的 MIM 。補上周長的容差之後，終於出現 Netlists match 。",
        "LVS 除錯的方法：別只看哪些不符，要找不符的東西之間有什麼共同點。",
    ], None),
    ("f4_lnaout.png", "4. 縮短 LNA 到混頻器的走線", [
        "第四個題目，原本想重新擺放佈局，把 LNA 到混頻器七百五十微米的走線縮短。",
        "動手之前先量化效益：在模擬裡把走線縮短，系統增益的變化不到零點五 dB ，而且越短不一定越好。",
        "因為第四章佈局後重調 C D 的時候，已經把這段走線的電容吸收進諧振腔了。結論是不值得重畫佈局。",
    ], None),
    ("f5_esd.png", "5. RF 輸入的 ESD 保護", [
        "第五個題目是 ESD 。回到剛才的 LNA 輸入電路，兩顆保護二極體帶著寄生電容，直接並在匹配網路的最前面，所以 ESD 要和匹配一起設計。",
        "加上一百微米的雙二極體， S11 的頻段往上移， ff 角又不涵蓋三點三 G 赫茲了。",
        "解法和第二題一樣，把 C EX 加到零點二七 pF ，頻段就移回來。",
    ], None),
    ("s_iq.png", "6. I/Q 鏡像抑制：架構", [
        "第六個題目是鏡像。低中頻架構裡，三點七 G 赫茲的鏡像也會降到一百 M 赫茲，單顆混頻器分不出來。",
        "用兩顆混頻器， LO 差九十度，再把輸出合成 I 加 j Q 的複數訊號。看下面的頻譜，訊號和鏡像就落在正負兩邊的頻率。",
    ], None),
    ("f6_iq.png", "6. I/Q 鏡像抑制：模擬", [
        "電路模擬顯示，鏡像抑制從一點三 dB 提高到四十 dB 左右，主要受 LO 相位誤差限制，和理論吻合。",
        "LO 振幅誤差的影響比理論小很多，因為混頻器的開關是硬切換的，對 LO 振幅不敏感。",
    ], None),
    ("f7_lin.png", "7. 改善線性度", [
        "第七個題目是線性度。我們做了一個只有 LNA 和混頻器的快速測試平台，每次都檢查 IM3 的斜率是不是三。",
        "回到混頻器的電路圖，在 RF 對管的源極之間加兩百歐姆的退化電阻， IIP3 從負十四點八提高到負九 dBm 。 tail 電流源拆成兩半，退化電阻就不吃直流壓降。",
        "代價是增益變低。這正是預算表說的取捨，要回到系統預算重新分配。",
    ], None),
    ("s_spiral.png", "8. 電感最佳化：原理", [
        "第八步是電感最佳化。第四章的六顆螺旋電感都用十微米線寬，在三點五 G 赫茲的 Q 只有四點七到七點八。",
        "線越寬、越短，串聯電阻越小， Q 越高；但線寬變寬，對基板的寄生電容也變大，自振頻率下降。",
        "所以我們在電感值不變的條件下，掃圈數、線寬和間距，並限制多出來的寄生電容，必須能被共振腔的固定電容吸收。",
    ], None),
    (None, "8. 電感最佳化：結果", [
        "結果六顆電感的 Q 平均提高約百分之十七。 L S 從四點七提高到六點二，提高最多，因為換成兩圈半之後，同樣的電感只要更短的線。",
        "共振腔的固定電容跟著調小， C D 從零點二一降到零點一七 pF 。在 LNA 測試平台上， NF 改善零點一七 dB 。",
        "提醒一下，這些 Q 來自集總模型，下線前還要用電磁場模擬確認。",
    ], None),
    ("l_esd.png", "9. 整合成 v2", [
        "第九步，用一支腳本 patch v2 ，把 C EX 、 ESD 、退化電阻和新電感全部寫進設計，產生第二版晶片 v2 。這是 RF 焊墊旁邊新加的 ESD 二極體。",
        "第一次跑 LVS ，只有二十三組對上，一百組不符，還有三組短路。",
        "很多修改一起進來時，就一次只改一樣。我們每次只換一顆電感，結果一顆電感正好對應一個短路。",
    ], None),
    ("l_lna.png", "9. 找到的八個錯誤", [
        "一共找到八個錯誤。大多數是佈局產生器裡寫死的座標，例如電感中心寫成汲極減九十八點五，這個數字只對舊尺寸成立。",
        "左邊是第四章，右邊是 v2 ， L G 變成四圈半， L S 變成兩圈半。電感一換尺寸，引線位置就變了，走線接錯、或壓到別的網路。",
        "修正方法是改成用電感的引線位置反推中心。另外 ESD 二極體還要補一塊 LVPWELL 圖層，官方規則檔才抽得出來。",
        "全部修完之後， LVS 出現 Netlists match ，六十五組全部相符。",
    ], None),
    ("f10_v2_corners.png", "10. 最終驗證：十五個角落", [
        "第十步是最終驗證。全晶片 DRC 只剩四處金屬開槽，和第四章一樣，沒有新增錯誤。",
        "系統模擬的十五個角落全部鎖頻，增益在十九點四到二十七點九 dB 之間。第四章最差的角落是負八 dB ，現在大幅改善。",
        "電感最佳化讓 LNA 多了一點五 dB ， VCO 振幅從零點五二伏變成零點六七伏。",
    ], None),
    (None, "10. 最終產出：規格總表", [
        "看規格總表。六個角落的 S11 全部涵蓋三點三到三點八 G 赫茲；含 ESD 的 NF 是二點八 dB ； IIP3 是負九點一 dBm ，達到規格。",
        "唯一沒達標的是 typical 系統增益二十四點八 dB ，比二十五 dB 的規格少零點二 dB ，這是用增益換線性度的代價。",
        "最終產出包括 v2 的 GDS 、 LVS 報告、 DRC 紀錄、所有模擬數據，以及可以重跑的腳本。",
    ], None),
    (None, "總結與下一步", [
        "總結這一章：角落要跑整條鏈；改之前先量化效益； ESD 是匹配的一部分；線性度要回到系統預算解決；電感要在同樣電感值下比 Q 。",
        "整合的時候一次只改一樣，而佈局產生器裡寫死的座標，是最容易被忽略的相依。",
        "下一版 v3 的題目：在中頻加一級放大器補回增益、 I/Q 混頻器進佈局、電源箝位，以及電感的電磁場模擬。",
        "謝謝收看。",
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
    for keep in ("00_0.png", "03_1.png", "15_1.png"):
        if (WORK / keep).exists():
            shutil.copy(WORK / keep, OUT / f"preview_{keep}")
    shutil.rmtree(WORK, ignore_errors=True)
    print(mp4, f"{t0:.1f} s", mp4.stat().st_size, "bytes", f"{len(items)} subtitles / {len(SCENES)} scenes")


if __name__ == "__main__":
    main()
