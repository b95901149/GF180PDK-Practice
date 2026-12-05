#!/usr/bin/env python3
"""Narrated tutorial video for GUIDE_Layout_DRC_WSL.md — runs inside WSL Ubuntu.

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

usage:  python3 tools/make_video.py        -> video/Layout_DRC_tutorial.mp4 / .srt / preview_*.png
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
NAME = "Layout_DRC_tutorial"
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
TAG = "GF180 Layout × DRC × LVS（WSL）"

# (image or None, chapter title, [sentences], highlight boxes in original image pixels or None)
SCENES = [
    (None, "從電路圖到送廠 GDS", [
        "歡迎來到 GF180 佈局、 DRC 與 LVS 教學。",
        "前兩份教學我們學了模擬和畫電路圖，這一份要走到晶片製作的最後一步：把電路畫成佈局，通過所有檢查，輸出一個可以交給晶圓廠的 GDS 檔。",
        "我們的範例是一顆共源極電晶體，輸入和輸出各接一顆隔直流的 MIM 電容，再加上射頻探針用的 pad ，之後就能上探針台量 S 參數。",
    ], None),
    ("l06_chip_nofill.png", "1. 整體流程", [
        "流程分成九步：產生電晶體、組裝電路方塊、 DRC 、 LVS 、加上 pad 、加 seal ring 、金屬填充，最後做簽核檢查，交出 GDS 。",
        "DRC 檢查佈局有沒有違反製程規則，例如金屬太細或靠太近，沒通過的檔案晶圓廠不會收。",
        "LVS 則從佈局反推出電路，和你的電路圖比對，確認做出來的就是你要的電路。",
    ], None),
    ("t01_gen_fet.png", "2. 製程選項與環境", [
        "開始之前，先確認製程選項。本機的 PDK 是 variant D ：五層金屬、頂層金屬十一千埃，MIM 電容在第四和第五層金屬之間。",
        "這個選項一定要和實際下單的晶圓一致， DRC 、 LVS 和電路圖裡的電容型號都要跟著它。",
        "第一步用 gLayout 產生電晶體。它裝在 Windows 的 Python 環境裡，我們從 WSL 直接呼叫。",
    ], None),
    ("l01_m1_nfet.png", "3. 步驟一：電晶體", [
        "這就是 gLayout 畫的電晶體：中間四根閘極，每根寬二點五微米，總寬十微米。切成多根 finger 可以降低閘極電阻，對射頻增益有幫助。",
        "左右各有一根 dummy 閘極，讓真正的 finger 兩側環境一致；外圍一圈是基板接觸環，穩定基板電位、防止閂鎖。",
    ], None),
    ("l02_rf_cs_stage.png", "4. 步驟二：組裝電路方塊", [
        "接著用 KLayout 腳本把電晶體、兩顆電容、繞線和接腳組成電路方塊。",
        "電晶體外圍的接地環是第一和第二層金屬，所以閘極和汲極的線要先爬到第三層金屬，才能跨過接地環，否則會短路。",
        "源極則用一條第三層金屬的跳線接到接地環，讓源極和基板同電位。",
    ], None),
    ("l03_mim_layers.png", "4. MIM 電容", [
        "這是 MIM 電容的圖層。上極板是 FuseTop ，十乘十微米，每平方微米二飛法拉，總共兩百飛法拉。",
        "上面蓋第五層金屬，用一整片 Via 接起來；下極板是第四層金屬，往旁邊延伸一段，再往下接到電晶體。",
        "旁邊的 CAP MK 和 MIM L MK 是標記層，告訴 DRC 和 LVS 這裡是一顆電容。少了它們，LVS 就認不出電容。",
    ], None),
    ("g01_klayout_main.png", "4. 用 KLayout 看佈局", [
        "用 KLayout 打開佈局，載入 PDK 的圖層顏色。左邊是 cell 階層，右邊是圖層列表。",
        "滾輪縮放、按住中鍵平移、按 F2 全圖顯示；對圖層按右鍵可以隱藏或顯示，工具列的 Ruler 可以量距離。",
    ], None),
    ("t02_assemble_drc.png", "5. 步驟三： DRC", [
        "組裝完成後跑 DRC 。 run DRC 腳本呼叫 PDK 的官方規則檔，指定 variant D ，一共檢查六百六十條規則。",
        "結果是零違規。不過第一次就全部通過，最好確認規則真的有在檢查。",
    ], None),
    ("t03_drc_bad.png", "5. 故意做錯一次", [
        "所以我們故意加兩個錯誤：一條只有零點一微米寬的第一層金屬，和兩塊只隔零點一五微米的第二層金屬。",
        "DRC 馬上抓到： M1 點 1 是第一層金屬最小線寬零點二三微米， M2 點 2a 是第二層金屬最小間距零點二八微米。",
    ], None),
    ("g02_marker_browser.png", "5. Marker Browser", [
        "在 KLayout 打開 DRC 報告，用 Marker Browser 展開 By Category ，點一條規則，畫面就會跳到違規的位置。",
        "手動畫佈局時，就是這樣反覆跑 DRC 、看違規、修正，直到零違規。記得， DRC 通過只代表做得出來，不代表電路是對的。",
    ], None),
    ("x01_rf_cs_stage_sch.png", "6. 步驟四： LVS 參考電路圖", [
        "LVS 需要一份正確答案，就是這張 Xschem 電路圖。",
        "佈局裡有的東西都要畫進來：兩顆接地的 dummy 電晶體，以及一顆天線保護二極體。電容型號也要和 variant 一致。",
    ], None),
    ("t04_lvs.png", "6. 跑 LVS", [
        "run LVS 腳本先用 Xschem 的 LVS 網表模式輸出電路圖網表，再用 PDK 的規則檔從佈局抽取電路，兩者比對。",
        "電路圖寫的是一顆十微米、四根 finger 的電晶體，佈局抽出來是四根並聯後合併成十微米；兩顆電容面積都是一百平方微米。全部對上，就是 LVS CLEAN 。",
    ], None),
    ("g03_netlist_browser.png", "6. 實際踩過的 LVS 錯誤", [
        "其實這份教學的 LVS 並不是一次就通過。最嚴重的一次，是電容少畫了上極板層， Via 直接把上下兩層金屬接起來，電容被短路了。",
        "這個錯誤 DRC 完全抓不到，只有 LVS 抓得到。如果沒跑 LVS 就送廠，晶片回來量到的會是一條直通的線，而不是放大器。",
        "其他還有源極沒接上、電路圖少了 dummy 、參數名稱不一致等等，都整理在文件第七節。",
    ], None),
    ("l06_chip_nofill.png", "7. 步驟五：探針 pad", [
        "電路方塊只有四十九乘十一微米，探針點不到，所以要加上 pad 。",
        "左右兩組是 GSG 射頻 pad ，接網路分析儀的第一和第二埠；上下兩個是直流 pad ，給閘極和汲極偏壓。外圈第五層金屬的地線環，把所有地接在一起。",
        "提醒要上探針台的同學： GSG pad 的間距一定要和實驗室的探針一致；正式下線時，最好再放 open 和 short 去嵌入結構，量測後把 pad 的影響扣掉。",
    ], None),
    ("l07_sealring_corner.png", "8. 步驟六： seal ring", [
        "接著沿晶片邊緣加上 seal ring ，它是每一層金屬和 Via 疊成的一道牆，切割晶圓時可以擋住裂痕和濕氣。每一顆要下線的晶片都要有。",
    ], None),
    ("t06_chip_density.png", "9. 步驟七：密度與填充", [
        "對還沒填充的晶片跑密度檢查，結果有六項違規：第一到第四層金屬只有大約百分之十二，規則要求超過百分之三十。",
        "晶圓製作時會用化學機械研磨把表面磨平，圖形太少的地方會被磨得比較凹，所以每一層都要有足夠的密度。",
    ], None),
    ("l08_chip_filled.png", "9. 金屬填充", [
        "解法是用 PDK 的填充腳本，在空白的地方自動放上不接任何電路的小方塊。",
        "填完之後，各層覆蓋率都在百分之三十三到四十五之間。射頻電路要注意，填充太靠近電感和傳輸線會影響效能，正式設計要畫禁止填充區。",
    ], None),
    ("t07_fill_signoff.png", "10. 步驟八：最終簽核", [
        "最後對要交出去的那個 GDS 跑全部檢查：主規則、密度、天線，三項都是零違規。",
        "天線規則要特別說明：蝕刻金屬時，長金屬線會累積電荷，如果只接到很薄的閘極，可能把閘極氧化層打穿。",
        "我們的閘極接了 pad 和長長的偏壓線，第一次跑比值是四百九十四，超過上限四百。加上那顆天線二極體，給電荷一條路流到基板，比值降到兩百左右，就通過了。",
    ], None),
    ("g04_chip_top.png", "11. 送廠", [
        "這就是最後的送廠檔 chip top 點 GDS ，六百乘四百四十微米。送出前，再對照文件裡的送廠檢查表：格式、製程選項、晶片尺寸、 seal ring 、填充、 DRC 、 LVS ，以及檔案指紋。",
        "實際送廠或參加共乘晶圓時，主辦單位會有自己的規格，一定要先讀他們的文件。",
    ], None),
    (None, "總結", [
        "今天我們從電路圖一路做到可以送廠的 GDS ：產生電晶體、組裝、 DRC 、 LVS 、加 pad 、 seal ring 、填充、最終簽核。",
        "記住三件事：製程選項要一致； DRC 管做不做得出來， LVS 管對不對，兩個都要過；還有，量測用的 pad 和去嵌入結構，要在畫佈局時就想好。",
        "整個流程可以用 flow 點 sh 一行跑完，練習題請看教學文件。謝謝收看。",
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
        d.text((W // 2, H // 2 + 40), "GF180MCU · gLayout · KLayout · Xschem · WSL Ubuntu", font=font(44), fill=(190, 210, 235), anchor="mm")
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
    (r"run DRC", "run D R C"), (r"run LVS", "run L V S"), (r"LVS CLEAN", "L V S clean"),
    (r"\bDRC\b", "D R C"), (r"\bLVS\b", "L V S"), (r"\bGDS\b", "G D S"), (r"\bGSG\b", "G S G"),
    (r"\bMIM\b", "M I M"), (r"\bPDK\b", "P D K"), (r"\bWSL\b", "W S L"), (r"\bVia\b", "via"),
    (r"CAP MK", "cap M K"), (r"MIM L MK", "M I M L M K"), (r"\bM1 點 1\b", "M 一 點 一"),
    (r"\bM2 點 2a\b", "M 二 點 二 A"), (r"\bF2\b", "F 二"), (r"\bS 參數", "S 參數"), (r"Xschem", "X schem"),
    (r"KLayout", "K layout"), (r"gLayout", "G layout"), (r"FuseTop", "fuse top"),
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
    for keep in ("04_0.png", "12_0.png", "17_0.png"):
        if (WORK / keep).exists():
            shutil.copy(WORK / keep, OUT / f"preview_{keep}")
    shutil.rmtree(WORK, ignore_errors=True)
    print(mp4, f"{t0:.1f} s", mp4.stat().st_size, "bytes", f"{len(items)} subtitles / {len(SCENES)} scenes")


if __name__ == "__main__":
    main()
