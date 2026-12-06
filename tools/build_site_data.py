"""Generate site-data.js, docs/USAGE.md and youtube/upload/*/ text files from one source of truth.
Run:  python3 tools/build_site_data.py        (edit YT_IDS after uploading videos, then re-run)"""
import json, os, pathlib
R = pathlib.Path(__file__).resolve().parents[1]
USER, REPO = "b95901149", "GF180PDK-Practice"
REPO_URL = f"https://github.com/{USER}/{REPO}"
PAGES = f"https://{USER}.github.io/{REPO}/"
FEED = PAGES + "feed.xml"   # RSS built from UPDATES below; every UPDATES line becomes a feed item
# ---- email subscriptions: after creating the feed on follow.it (follow.it/publisher/create), paste its
#      subscribe-page link here and re-run. Empty = the site points readers to Blogtrottr instead.
FOLLOW_IT_URL = ""
# ---- fill these after each upload: the 11-character ID in https://youtu.be/<ID> ----
YT_IDS = {"08": "AtzMF6UnqPo","B": "GtPaLKm3qR8", "A": "9OikLILZyog", "07": "yA4LhjQ0ZEA", "06": "KklO-6KZdfg", "00": "Z3XDuYYxHmo", "01": "1cRDTIwkcOw", "02": "N-MNAevWBaY", "03": "4gvlmiyZvYQ", "04": "UiMsoICPFAQ", "05": "5IbNAnoHK3Y"}

CH = [
 dict(n="00", label="ngspice×ADS 報告", dir="00-ngspice-ads-report", guide="GUIDE_ngspice_LNA", video="ngspice_LNA_tutorial",
  title="ch0：起點報告——ngspice 模擬與 ADS 一致性比對",
  short="以開源 ngspice + GF180 PDK 模擬 RX-5G LNA，並和商用 ADS 比對，說明開源工具的結果可不可信。",
  label_en="ngspice×ADS report", title_en="ch0: Starting report — ngspice simulation vs. ADS consistency check",
  short_en="Simulate the RX-5G LNA with open-source ngspice and the GF180 PDK, compare it with commercial ADS, and see whether open-source results can be trusted.",
  tags=["ngspice","ADS","LNA","GF180MCU"]),
 dict(n="01", label="PDK＋Xschem", dir="01-pdk-xschem", guide="GUIDE_PDK_Xschem_WSL", video="PDK_Xschem_tutorial",
  title="ch1：GF180 PDK 元件導覽與 Xschem 繪圖",
  short="60 個 PDK 元件的目錄、快速查電晶體參數、用 Xschem 畫電路圖並跑 ngspice。",
  label_en="PDK + Xschem", title_en="ch1: GF180 PDK device tour and Xschem schematics",
  short_en="A catalog of 60 PDK devices, quick transistor parameter lookups, and drawing schematics in Xschem that run in ngspice.",
  tags=["Xschem","PDK","GF180MCU","ngspice"]),
 dict(n="02", label="佈局 DRC/LVS", dir="02-layout-drc-lvs", guide="GUIDE_Layout_DRC_WSL", video="Layout_DRC_tutorial",
  title="ch2：從電路圖到送廠 GDS——佈局、DRC 與 LVS",
  short="KLayout 佈局一級共源極放大器，加 GSG pad、seal ring、金屬填充，DRC 與 LVS 全過。",
  label_en="Layout DRC/LVS", title_en="ch2: From schematic to tape-out GDS — layout, DRC and LVS",
  short_en="Lay out a common-source amplifier in KLayout, add GSG pads, a seal ring and metal fill, and pass both DRC and LVS.",
  tags=["KLayout","DRC","LVS","GDS"]),
 dict(n="03", label="LNA 設計", dir="03-lna-design", guide="GUIDE_LNA_Design", video="LNA_Design_tutorial",
  title="ch3：RX-5G LNA 設計實戰——從學理、PDK 到最佳化",
  short="手算起點、偏壓、輸入匹配、雜訊預算、疊接與穩定度、螺旋電感與數值最佳化。",
  label_en="LNA design", title_en="ch3: RX-5G LNA design in practice — from theory and the PDK to optimization",
  short_en="Hand-calculated starting point, bias, input matching, noise budget, cascode and stability, spiral inductors and numerical optimization.",
  tags=["LNA","RF design","spiral inductor","optimization"]),
 dict(n="04", label="RX-5G 系統", dir="04-rx5g-system", guide="GUIDE_RX5G_System", video="RX5G_System_tutorial",
  title="ch4：RX-5G 接收前端系統專案 step by step",
  short="n78 接收前端：LNA、混頻器、VCO、LO 緩衝器、濾波器，從規格到全晶片 GDS 的 12 個步驟。",
  label_en="RX-5G system", title_en="ch4: The RX-5G receiver front-end project, step by step",
  short_en="An n78 receiver front end: LNA, mixer, VCO, LO buffer and filter, from specs to a full-chip GDS in 12 steps.",
  tags=["receiver","mixer","VCO","system design"]),
 dict(n="05", label="改善計畫 v2", dir="05-rx5g-improve", guide="GUIDE_RX5G_Improve", video="RX5G_Improve_tutorial",
  title="ch5：RX-5G 改善計畫——從七個問題到 v2 晶片",
  short="製程角、頻寬、完整 LVS、ESD、I/Q 鏡像抑制、線性度與電感 Q 最佳化，整合成 v2 全晶片。",
  label_en="Improvements v2", title_en="ch5: RX-5G improvement plan — from seven issues to the v2 chip",
  short_en="Process corners, bandwidth, full LVS, ESD, I/Q image rejection, linearity and inductor Q optimization, merged into the v2 full chip.",
  tags=["process corners","ESD","LVS","linearity"]),
 dict(n="06", label="v3 縮面積", dir="06-rx5g-v3", guide="GUIDE_RX5G_v3", video="RX5G_v3_tutorial",
  title="ch6：RX-5G v3——補增益、算雜訊、加箝位、縮面積",
  short="R_DEG 取捨補回系統增益、含鏡像摺疊的系統 NF、RC 觸發電源箝位，並把晶粒從 2.79 縮到 2.19 mm²（計畫與佈局經 Fable 審核）。",
  label_en="v3 area", title_en="ch6: RX-5G v3 — recover gain, compute noise, add a clamp, shrink the die",
  short_en="Trade off R_DEG to recover system gain, compute system NF including image folding, add an RC-triggered power clamp, and shrink the die from 2.79 to 2.19 mm² (plan and layout reviewed by Fable).",
  tags=["floorplan","area","ESD clamp","noise figure"]),
 dict(n="07", label="v3.1 2.0 mm²", dir="07-rx5g-v31", guide="GUIDE_RX5G_v31", video="RX5G_v31_tutorial",
  title="ch7：RX-5G v3.1——2.0 mm²、把箝位畫進佈局、量 LO 輸出",
  short="上排焊墊下移把晶粒縮到 1.993 mm²；gLayout 畫出 VDD18 電源箝位並通過 LVS；依實際走線電阻重跑 HBM，誠實列出沒過關的 9 V 與 15 V（計畫與佈局經 Fable 審核）。",
  label_en="v3.1 2.0 mm²", title_en="ch7: RX-5G v3.1 — 2.0 mm², the clamp in the layout, LO output measured",
  short_en="Moving the top pad row down shrinks the die to 1.993 mm²; the VDD18 power clamp is drawn with gLayout and passes LVS; HBM rerun with the real route resistance honestly reports the failing 9 V and 15 V (plan and layout reviewed by Fable).",
  tags=["ESD clamp","layout","HBM","area"]),
 dict(n="08", label="v4 I/Q＋DRC 全清", dir="08-rx5g-v4", guide="GUIDE_RX5G_v4", video="RX5G_v4_tutorial",
  title="ch8：RX-5G v4——I/Q 混頻器、ESD 收尾、電感互耦、DRC 全清與密度填充",
  short="I/Q 雙混頻器（RC-CR 移相）、20 顆焊墊全有放電路徑（RF 焊墊 HBM 8.9 → 4.8 V）、自寫部分電感萃取算互感（LO 洩漏改善 11.7 dB）、主 DRC 0 錯誤並加密度填充、更正第六章的 NF 結論；佈局後掉 2 dB 的原因與補償，沒達標的逐條列出（計畫與佈局經 Fable 審核）。",
  label_en="v4 I/Q + clean DRC", title_en="ch8: RX-5G v4 — I/Q mixer, ESD finished, inductor coupling, clean DRC and density fill",
  short_en="I/Q dual mixers (RC-CR phase shift), a discharge path at all 20 pads (RF pad HBM 8.9 → 4.8 V), a home-made partial-inductance extractor for mutual coupling (LO leakage 11.7 dB better), main DRC at 0 errors plus density fill, and a correction to chapter 6's NF result; why the layout cost 2 dB and how it was compensated, with every missed spec listed (plan and layout reviewed by Fable).",
  tags=["I/Q mixer","ESD","inductor coupling","density fill"]),
]
# Appendices: tools that are not (yet) mainstream. Not in the usage tables; an appendix with video= gets a YouTube kit like a chapter.
APPX = [
 dict(n="A", label="附錄 A：VACASK×Xyce", dir="A-vacask-xyce", guide="GUIDE_Simulators", video="VACASK_Xyce_tutorial",
  title="附錄 A：VACASK 與 Xyce——用第 0 章的數據驗證另外兩個開源模擬器",
  short="在 WSL 安裝 VACASK、從原始碼編譯 Xyce，轉換 GF180 模型，把第 0 章的電晶體與 LNA 和 ngspice、ADS 逐項比對，並比較速度；找出 BSIM4 4.5／4.8 版本差異造成的 0.08 % 電流與 0.33 dB NF 差，修好 PDK Xyce 模型卡的兩個問題；200 ns 暫態 VACASK 比 ngspice 快 1.7 倍。",
  label_en="Appx A: VACASK×Xyce", title_en="Appendix A: VACASK and Xyce — checking two more open-source simulators against chapter 0",
  short_en="Install VACASK in WSL, build Xyce from source, convert the GF180 models, compare chapter 0's transistor and LNA with ngspice and ADS item by item, and benchmark speed; the 0.08 % current and 0.33 dB NF gaps trace back to BSIM4 4.5 vs 4.8, two problems in the PDK's Xyce cards are fixed, and VACASK runs a 200 ns transient 1.7x faster than ngspice.",
  tags=["VACASK","Xyce","ngspice","BSIM4"]),
 dict(n="B", label="附錄 B：VACASK HB×openEMS", dir="B-vacask-rf", guide="GUIDE_VACASK_RF", video="VACASK_RF_tutorial",
  title="附錄 B：VACASK 的諧波平衡與 openEMS 電感驗證",
  short="用 VACASK 的諧波平衡（HB）算第 0 章 LNA 的 P1dB、諧波與 IIP3，和暫態 + FFT 比對到 0.004 dB，同精度快兩百倍以上；用 GPU 版 openEMS 依 PDK 疊層模擬 LG 螺旋電感（另從晶片 GDS 匯入一次），Q 只有解析模型的六成；換回 LNA 後 NF 多 0.9 dB。",
  label_en="Appx B: VACASK HB×openEMS", title_en="Appendix B: VACASK harmonic balance and an openEMS inductor check",
  short_en="VACASK harmonic balance (HB) gives chapter 0's LNA P1dB, harmonics and IIP3, matching transient + FFT to 0.004 dB at over 200x the speed; the LG spiral is simulated in openEMS on the GPU with the PDK stack (and once imported from the chip GDS), with Q only about 60 % of the analytic model; back in the LNA, NF rises by 0.9 dB.",
  tags=["VACASK","HB","openEMS","inductor"]),
]
APPX = [a for a in APPX if (R/"chapters"/a["dir"]).exists()]   # show an appendix only once its folder is in chapters/

# ---- update log (newest first; Taiwan time UTC+8). Add one line per site update: (time, 中文, English).
UPDATES = [
 ("2026-12-06 19:30", "第 8 章影片上架 YouTube（中文配音與字幕）；第 8 章頁面內嵌影片",
                      "Chapter 8 video is on YouTube (Chinese narration and subtitles) and embedded on its page"),
 ("2026-12-06 18:40", "第 8 章影片完成（約 13 分鐘，中文配音與字幕）：上傳資料夾加入 ch08",
                      "Chapter 8 video done (about 13 minutes, Chinese narration and subtitles); the upload folder now includes ch08"),
 ("2026-12-06 21:00", "新增第 8 章：RX-5G v4——I/Q 混頻器、20 顆焊墊的 ESD、電感互耦萃取、主 DRC 0 錯誤與密度填充、最終完整版圖；更正第 6 章的 NF 結論（中英文、PDF）",
                      "Added chapter 8: RX-5G v4 — I/Q mixer, ESD at all 20 pads, inductor coupling extraction, main DRC at 0 errors with density fill, the final full layout; chapter 6's NF result corrected (Chinese and English, PDF)"),
 ("2026-12-06 03:00", "附錄 B 影片上架 YouTube（VACASK 諧波平衡與 openEMS 電感，中文配音與字幕）；附錄 B 頁面內嵌影片",
                      "Appendix B video is on YouTube (VACASK harmonic balance and an openEMS inductor, Chinese narration and subtitles) and embedded on its page"),
 ("2026-12-06 02:30", "附錄 B 影片完成（約 8 分鐘，中文配音與字幕）：上傳頁面與檢查清單加入附錄 B",
                      "Appendix B video done (about 8 minutes, Chinese narration and subtitles); the upload page and checklist now include appendix B"),
 ("2026-12-06 01:30", "新增附錄 B：VACASK 的諧波平衡（P1dB、IIP3）與 openEMS（GPU）的螺旋電感驗證，含從晶片 GDS 匯入的電磁模擬",
                      "New appendix B: VACASK harmonic balance (P1dB, IIP3) and an openEMS (GPU) spiral-inductor check, including an EM run imported from the chip GDS"),
 ("2026-12-05 20:30", "附錄 A 影片上架 YouTube（VACASK 與 Xyce，中文配音與字幕）；附錄 A 頁面內嵌影片；修正附錄 A：VACASK 0.3.4 有 HB、HBAC、PSS，但還沒有週期雜訊（PNOISE）",
                      "Appendix A video is on YouTube (VACASK and Xyce, Chinese narration and subtitles) and embedded on its page; appendix A corrected: VACASK 0.3.4 has HB, HBAC and PSS but no periodic noise (PNOISE) yet"),
 ("2026-12-05 20:10", "修正訂閱視窗：改放在標題列正下方、不再被遮擋；「複製 RSS 網址」按鈕修好，複製後會跳出提示",
                      "Subscribe pop-up fixed: it now opens just below the top bar and is never covered; the Copy RSS address button works and shows a confirmation"),
 ("2026-12-05 19:40", "標題列新增「訂閱」按鈕：滑鼠移過去就跳出訂閱視窗（Email／RSS）；拿掉多餘的「首頁」分頁，點左上角網站圖示即回首頁；手機上章節列改成獨立一列",
                      "A Subscribe button in the top bar: hover it for a pop-up with email and RSS options; the redundant Home tab is gone (the site logo at the top left goes home); on phones the chapter bar gets its own row"),
 ("2026-12-05 19:10", "新增訂閱更新：RSS（feed.xml，由更新紀錄自動產生）與 Email 通知（目前經 Blogtrottr，之後可換成 follow.it 表單）",
                      "Subscribe to updates: an RSS feed (feed.xml, built from this log) and email alerts (via Blogtrottr for now; a follow.it form can replace it)"),
 ("2026-12-05 18:40", "上方章節列可左右捲動：滑鼠移到兩側箭頭自動滑動、點箭頭翻頁、滾輪橫向捲動，目前章節自動置中",
                      "The chapter bar now scrolls sideways: hover the side arrows to glide, click them to page, use the mouse wheel; the current chapter is centred"),
 ("2026-12-05 18:10", "新增附錄 A：VACASK 與 Xyce——在 WSL 建好環境，和 ngspice、ADS 逐項比對第 0 章的電晶體與 LNA，並比較速度",
                      "Added appendix A: VACASK and Xyce — set up in WSL, compared item by item with ngspice and ADS on chapter 0's transistor and LNA, plus a speed benchmark"),
 ("2026-12-05 17:30", "網站預設改為英文（右上角可切換中文）；新增「最後更新」標籤、浮動更新視窗與完整更新紀錄",
                      "English is now the default (switch to Chinese at the top right); added a last-updated badge, a pop-up update panel and this full update log"),
 ("2026-12-05 16:54", "ch6、ch7 影片上架 YouTube；兩章拿掉 beta 標示",
                      "ch6 and ch7 videos are on YouTube; the beta label is removed from both chapters"),
 ("2026-12-05 16:32", "英文版上線：語言切換、ch0–ch7 英文教材（md／html／pdf）、README 中英並列",
                      "English edition: language switch, English guides (md/html/pdf) for ch0–ch7, bilingual READMEs"),
 ("2026-12-05 16:22", "ch6、ch7 配音影片與字幕完成；YouTube 說明加上 PDF 報告下載連結",
                      "Narrated videos and subtitles for ch6 and ch7; PDF report links in the YouTube descriptions"),
 ("2026-12-05 15:52", "網站預設淺色主題，深色改由右上角按鈕切換",
                      "Light theme by default; dark theme only through the button at the top right"),
 ("2026-12-05 15:47", "新增第 7 章：RX-5G v3.1——1.993 mm²、箝位畫進佈局、HBM、LO 輸出",
                      "Added chapter 7: RX-5G v3.1 — 1.993 mm², the clamp in the layout, HBM, LO output"),
 ("2026-12-05 14:55", "新增第 6 章：RX-5G v3——補增益、系統 NF、電源箝位、面積 2.79 → 2.19 mm²",
                      "Added chapter 6: RX-5G v3 — gain recovery, system NF, power clamp, area 2.79 → 2.19 mm²"),
 ("2026-12-05 12:04", "Claude 資源耗用表：API 等值、推估實際花費（USD／NT$）與 5 小時視窗檢查",
                      "Claude usage table: API-equivalent cost, estimated real cost (USD/NT$) and a 5-hour window check"),
 ("2026-12-05 11:57", "網站改版：章節分頁、響應式版面、淺色／深色主題",
                      "Site redesign: chapter tabs, responsive layout, light/dark themes"),
 ("2026-12-05 11:50", "首次發佈：ch0–ch5 教材、課程網站、YouTube 上傳工具",
                      "First release: guides for ch0–ch5, the course site and the YouTube upload kit"),
]
UPDATES_JS = [dict(date=d, zh=z, en=e) for d, z, e in UPDATES]

u = json.load(open(R/"docs"/"data_usage.json"))
rows = u["rows"]
opus = {r["chapter"]: r for r in rows if "opus" in r["model"]}
sonnet = [r for r in rows if "sonnet" in r["model"]]
def f(x): return f"{x:,}"
# Claude Opus 5.5 list prices, USD per million tokens (platform.claude.com/docs/en/about-claude/pricing, checked 2026-12-05)
PRICE = dict(inp=4.0, out=20.0, cache_write_1h=8.0, cache_write_5m=5.0, cache_read=0.20)
PLAN_USD = 100.0
WEEKLY_END = 71   # weekly "all models" meter at the end of ch6 (started at 69%)
WEEKLY_END7 = 72  # end of ch7 (started at 71%)
FX = 32.0   # NT$ per US$ (assumed; Oct-2026 market range ~31.5-32.4) -- edit and re-run
VALUE_LO, VALUE_HI = 35, 40   # author-measured: subscription delivers ~35-40x its fee in API-equivalent value
WINDOWS = [dict(start="12-04 20:14", end="12-05 01:14", calls=425, usd=59.30), dict(start="12-05 01:16", end="12-05 03:48", calls=329, usd=27.01), dict(start="12-05 10:52", end="12-05 10:57", calls=17, usd=1.05)]  # tools/claude_windows.py
def cost(r, w="cache_write_1h"):
    return (r["in"]*PRICE["inp"] + r["out"]*PRICE["out"] + r["cache_write"]*PRICE[w] + r["cache_read"]*PRICE["cache_read"]) / 1e6
for c in CH:
    c["usage"] = opus.get(int(c["n"]))
# ch6 onwards: several models (Opus main + Fable / Sonnet / Haiku subagents), see tools/ch_usage_models.py
U6 = json.load(open(R/"docs"/"data_usage_ch6.json"))
CH6 = {k: sum(r[k] for r in U6["rows"]) for k in ("calls","in","out","cache_write","cache_read")}
CH6["by_model"] = U6["rows"]
U7 = json.load(open(R/"docs"/"data_usage_ch7.json"))
CH7 = {k: sum(r[k] for r in U7["rows"]) for k in ("calls","in","out","cache_write","cache_read")}
CH7["by_model"] = U7["rows"]
# Future chapters: add a dict to CH above (and copy its folder into chapters/) -- the page picks it up automatically.
PLANNED = [dict(n="09", title="ch9：（規劃中）最終設計的完整驗證與流片流程", title_en="ch9: (planned) full verification of the final design and the tape-out flow")]
for c in CH:
    if c["usage"]: c["usage"]["cost"] = round(cost(c["usage"]), 2); c["usage"]["cost_5m"] = round(cost(c["usage"], "cache_write_5m"), 2)
CH[6]["usage"] = dict(CH6, cost=U6["total_usd"], cost_5m=U6["total_usd"])
CH[7]["usage"] = dict(CH7, cost=U7["total_usd"], cost_5m=U7["total_usd"])
_t = {k: sum(r[k] for r in opus.values()) for k in ("calls","in","out","cache_write","cache_read")}
COST = dict(price=PRICE, plan=PLAN_USD, fx=FX, lo=VALUE_LO, hi=VALUE_HI, windows=WINDOWS, total=round(cost(_t) + U6["total_usd"] + U7["total_usd"], 2), total_5m=round(cost(_t, "cache_write_5m") + U6["total_usd"] + U7["total_usd"], 2))
COST["ch6_models"] = U6["rows"]
COST["ch7_models"] = U7["rows"]
COST["rx5g_est"] = CH[4]["usage"]["cost"]          # user's estimate: earlier RX-5G design ~ one ch4 session
COST["grand"] = round(COST["total"] + COST["rx5g_est"], 2)
COST["grand_5m"] = round(COST["total_5m"] + CH[4]["usage"]["cost_5m"], 2)
# English guide files (GUIDE_x.en.md/.html/.pdf) are picked up when they exist in chapters/<dir>/
for c in CH + APPX:
    for k in ("html", "pdf", "md"):
        p = f"chapters/{c['dir']}/{c['guide']}.en.{k}"
        if (R/p).exists(): c[f"{k}_en"] = p
(R/"docs"/"CHANGELOG.md").write_text("# 更新紀錄 · Update log\n\n時間為台灣時間（UTC+8），最新在上。Taiwan time (UTC+8), newest first. Generated by `tools/build_site_data.py`.\n\n"
    "| 時間 Time | 更新內容 | What changed |\n|---|---|---|\n" + "".join(f"| {d} | {z} | {e} |\n" for d, z, e in UPDATES), encoding="utf-8")
# ---- feed.xml (RSS 2.0): one item per UPDATES line, English title, Chinese + English body
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from xml.sax.saxutils import escape as xe
TW = timezone(timedelta(hours=8))
def rfc822(d): return format_datetime(datetime.strptime(d, "%Y-%m-%d %H:%M").replace(tzinfo=TW))
items = "".join(f"""  <item>
   <title>{xe(e)}</title>
   <link>{PAGES}#updates</link>
   <guid isPermaLink="false">gf180pdk-practice-{d.replace(' ', 'T')}</guid>
   <pubDate>{rfc822(d)}</pubDate>
   <description>{xe(e + ' / ' + z)}</description>
  </item>
""" for d, z, e in UPDATES)
(R/"feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
 <channel>
  <title>GF180PDK Practice — updates</title>
  <link>{PAGES}</link>
  <atom:link href="{FEED}" rel="self" type="application/rss+xml"/>
  <description>New chapters and site changes of GF180PDK Practice, an RF chip flow with open-source tools. GF180PDK 實作練習的新章節與網站更新。</description>
  <language>en</language>
  <lastBuildDate>{rfc822(UPDATES[0][0])}</lastBuildDate>
{items} </channel>
</rss>
""", encoding="utf-8")
site = dict(repo=REPO_URL, pages=PAGES, feed=FEED, follow_it=FOLLOW_IT_URL, planned=PLANNED, updates=UPDATES_JS, last_update=UPDATES[0][0], chapters=[
  dict(c, yt=YT_IDS.get(c["n"]), html=f"chapters/{c['dir']}/{c['guide']}.html", pdf=f"chapters/{c['dir']}/{c['guide']}.pdf",
       md=f"chapters/{c['dir']}/{c['guide']}.md", video_file=f"youtube/videos/ch{c['n']}_{c['video']}.mp4", folder=f"{REPO_URL}/tree/main/chapters/{c['dir']}") for c in CH]
  + [dict(c, yt=YT_IDS.get(c["n"]), usage=None, appendix=True, html=f"chapters/{c['dir']}/{c['guide']}.html", pdf=f"chapters/{c['dir']}/{c['guide']}.pdf",
          md=f"chapters/{c['dir']}/{c['guide']}.md", folder=f"{REPO_URL}/tree/main/chapters/{c['dir']}",
          **({"video_file": f"youtube/videos/ch{c['n']}_{c['video']}.mp4"} if c.get("video") else {}),
          **{f"{k}_en": f"chapters/{c['dir']}/{c['guide']}.en.{k}" for k in ("html", "pdf", "md") if (R/f"chapters/{c['dir']}/{c['guide']}.en.{k}").exists()})
     for c in APPX],
  usage=dict(cost=COST, total_opus={k: sum(r[k] for r in opus.values()) + CH6[k] + CH7[k] for k in ("calls","in","out","cache_write","cache_read")},
             publishing=[r for r in sonnet]))
(R/"site-data.js").write_text("window.SITE = " + json.dumps(site, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")

# ---- USAGE.md
L = ["# Claude 資源耗用紀錄", "",
"資料來源：本機 Claude Code 的對話紀錄（`~/.claude/projects/.../*.jsonl`）中每則回覆的 `usage` 欄位，由 [`tools/claude_usage.py`](../tools/claude_usage.py) 統計（只讀數字，不讀對話內容）。原始統計：[`data_usage.json`](data_usage.json)。", "",
"## ch1–ch5 教材（Claude Opus 5.5，Medium 推理強度）", "",
"一個連續對話，2026-12-04 20:14 至 2026-12-05 10:57（UTC+8）。依各章教材的完成時間切成五段。", "",
"| 章 | 模型呼叫次數 | 輸出 tokens | 新寫入快取 tokens | 讀取快取 tokens | 新輸入 tokens |", "|---|--:|--:|--:|--:|--:|"]
for c in CH[1:6]:
    r = c["usage"]; L.append(f"| {c['n']} | {f(r['calls'])} | {f(r['out'])} | {f(r['cache_write'])} | {f(r['cache_read'])} | {f(r['in'])} |")
t = _t
L.append(f"| **合計** | **{f(t['calls'])}** | **{f(t['out'])}** | **{f(t['cache_write'])}** | **{f(t['cache_read'])}** | **{f(t['in'])}** |")
L += ["", "## 換算成 Claude API 等值金額與推估實際花費", "",
f"以 Claude Opus 5.5 API 牌價（每百萬 tokens：輸入 ${PRICE['inp']:g}、輸出 ${PRICE['out']:g}、快取寫入 1 小時 ${PRICE['cache_write_1h']:g}／5 分鐘 ${PRICE['cache_write_5m']:g}、快取讀取 ${PRICE['cache_read']:g}；來源 [Pricing](https://platform.claude.com/docs/en/about-claude/pricing)）算出「API 等值」。Claude Code 預設用 1 小時快取，故以 1 小時寫入價計算，括號內為 5 分鐘價。", "",
f"新台幣以 1 USD ≈ NT${FX:g} 換算（假設匯率，市場約 31.5–32.4，請依當日匯率調整 `FX` 後重跑）。作者實測：Claude 訂閱方案提供的價值約為月費的 {VALUE_LO}–{VALUE_HI} 倍，所以**推估實際花費 ≈ API 等值 ÷ {VALUE_HI} 到 ÷ {VALUE_LO}**；占 $100 月費的比例由此算出。", "",
"| 章 | API 等值（USD） | 推估實際花費（USD／NT$） | 占 $100 月費 |", "|---|--:|--:|--:|"]
def real(v): return f"${v/VALUE_HI:,.2f}–${v/VALUE_LO:,.2f}（NT${v/VALUE_HI*FX:,.0f}–{v/VALUE_LO*FX:,.0f}）", f"{v/VALUE_HI/PLAN_USD:.1%}–{v/VALUE_LO/PLAN_USD:.1%}"
for c in CH[1:]:
    if not c.get("usage"): continue   # ch8+: usage not tallied yet
    r = c["usage"]; a_, b_ = real(r["cost"]); L.append(f"| {c['n']} | ${r['cost']:,.2f}" + ("（多模型，見下）" if c["n"] in ("06", "07") else f"（${r['cost_5m']:,.2f}）") + f" | {a_} | {b_} |")
a_, b_ = real(COST["total"]); L.append(f"| **ch1–ch7 合計** | **${COST['total']:,.2f}（${COST['total_5m']:,.2f}）** | **{a_}** | **{b_}** |")
a_, b_ = real(COST["rx5g_est"]); L.append(f"| RX-5G 前置設計（**估算**，依作者體感約等於一次 ch4） | ${COST['rx5g_est']:,.2f} | {a_} | {b_} |")
a_, b_ = real(COST["grand"]); L.append(f"| **含 RX-5G 估算總計** | **${COST['grand']:,.2f}** | **{a_}** | **{b_}** |")
L += ["", "> 「API 等值」是若改用 API 付費的金額；「推估實際花費」是用作者實測倍率反推的訂閱成本，兩者都是估計。RX-5G 前置設計沒有紀錄，為估算值。", "",
"## ch6 的模型分工（含子代理）", "",
"ch6 起依使用者要求分工：Opus 5.5 主筆（計畫、佈局、報告、網頁）；Fable 5.2 medium 審核計畫書、初版平面圖、初版佈局；Sonnet 5.5 撰寫並執行模擬自動化與出圖；Haiku 5.5 批次執行佈局後驗證。各模型依其牌價計算（Fable $8／$40、Sonnet $2／$10、Haiku $0.10／$0.50，快取寫入以 1 小時＝2 倍輸入價計）。", "",
"| 模型 | 角色 | 呼叫 | 輸出 tokens | 寫入快取 | 讀取快取 | API 等值 |", "|---|---|--:|--:|--:|--:|--:|"]
for r in U6["rows"]:
    L.append(f"| {r['model']} | {'主對話' if r['who']=='main' else '子代理'} | {f(r['calls'])} | {f(r['out'])} | {f(r['cache_write'])} | {f(r['cache_read'])} | ${r['usd']:.2f} |")
L += ["", f"ch6 合計 ${U6['total_usd']:.2f} API 等值。實測：做 ch6 期間，帳號的「每週用量（所有模型）」由 69% 升到 {WEEKLY_END}%。", "",
"## ch7 的模型分工（含子代理）", "",
"分工同 ch6：Opus 主筆；Fable 審核計畫書與初版佈局；Sonnet 寫 LO 輸出測試平台與出圖；Haiku 跑角落與佈局後驗證。", "",
"| 模型 | 角色 | 呼叫 | 輸出 tokens | 寫入快取 | 讀取快取 | API 等值 |", "|---|---|--:|--:|--:|--:|--:|"]
for r in U7["rows"]:
    L.append(f"| {r['model']} | {'主對話' if r['who']=='main' else '子代理'} | {f(r['calls'])} | {f(r['out'])} | {f(r['cache_write'])} | {f(r['cache_read'])} | ${r['usd']:.2f} |")
L += ["", f"ch7 合計 ${U7['total_usd']:.2f} API 等值（統計到網站更新前）。實測：做 ch7 期間，每週用量由 71% 升到 {WEEKLY_END7}%。", "",
"## 5 小時視窗檢查", "",
"用 [`tools/claude_windows.py`](../tools/claude_windows.py) 把每次呼叫依時間分進 5 小時視窗（UTC+8）：", "",
"| 視窗 | 時間 | 呼叫 | API 等值 |", "|---|---|--:|--:|"]
for i, w in enumerate(WINDOWS, 1): L.append(f"| {i} | {w['start']} → {w['end']} | {w['calls']} | ${w['usd']:.2f} |")
L += ["", f"ch1–ch5 實際只占 3 個視窗（第 3 個只是 5 分鐘的收尾），最重的一個視窗約 ${WINDOWS[0]['usd']:.0f} 的 API 等值。若月費 $100 對應約 ${PLAN_USD*VALUE_LO:,.0f}–${PLAN_USD*VALUE_HI:,.0f} 的月價值（每週約 ${PLAN_USD*VALUE_LO/4.33:,.0f}–${PLAN_USD*VALUE_HI/4.33:,.0f}），單一視窗約占每週價值的 {WINDOWS[0]['usd']/(PLAN_USD*VALUE_HI/4.33):.0%}–{WINDOWS[0]['usd']/(PLAN_USD*VALUE_LO/4.33):.0%}，在合理範圍內。**實際有沒有撞到 5 小時上限，要看作者當時的體感**，紀錄裡沒有限流事件。", ""]
L += ["", "## 其他階段", "", "| 階段 | 狀態 |", "|---|---|",
"| ch0（ngspice 教學 + ADS 一致性比對）與更早的 RX-5G 專案（設計、佈局、報告） | **無法統計**：這些是在另一台電腦、更早的對話完成的，這台機器沒有那份對話紀錄。要補的話，在原機器執行 `tools/claude_usage.py` 後把結果貼進此表。 |"]
for r in sonnet:
    L.append(f"| 本 repo 的整理與發佈（Claude Sonnet 5.5，截至統計時） | {f(r['calls'])} 次呼叫、輸出 {f(r['out'])}、寫入快取 {f(r['cache_write'])}、讀取快取 {f(r['cache_read'])} tokens |")
L += ["", "## 怎麼看這張表", "",
"- **輸出 tokens**：模型實際「寫出」的文字、程式碼與工具指令，最能代表工作量。",
f"- **讀取快取 tokens**：每次呼叫都會重讀整段對話前文（快取命中時成本遠低於新輸入），所以數字很大（約 {t['cache_read']/1e6:,.0f} M），代表對話長，不代表重複產出。",

"- 計畫額度占比：統計當下，該週「所有模型」額度已用 69%（含這個專案以外的使用），無法單獨拆出本專案。",
"- 次數與 tokens 以「每個 message id 算一次」去重；若 Claude Code 版本不同，欄位可能略有差異。", ""]
(R/"docs"/"USAGE.md").write_text("\n".join(L), encoding="utf-8")

# ---- YouTube upload kit
common = f"""\n\n📚 完整圖文教材（Markdown/PDF/HTML）與原始碼：{REPO_URL}\n🌐 課程網頁：{PAGES}\n\n⚠️ 關於這支影片：本系列由作者在 Claude Code（Claude Opus 5.5，Medium 推理強度）協助下完成；作者本身沒有太多電路與佈局設計經驗，角色是審核 AI 產出的內容。目標是熟悉整套開源工具鏈（GF180MCU PDK、Xschem、ngspice、KLayout、Magic/Netgen），不是做出高性能的晶片，數據請當作學習範例。\n🔊 旁白為 AI 合成語音（Microsoft Edge neural TTS，zh-TW），字幕為內嵌字幕，另附 .srt。\n\n#GF180MCU #開源EDA #Xschem #ngspice #KLayout #RFIC #AI輔助設計"""
for c in CH + [a for a in APPX if a.get("video")]:
    d = R/"youtube"/"upload"/f"ch{c['n']}"; d.mkdir(parents=True, exist_ok=True)
    title = f"[GF180PDK 實作練習] {c['title']}"
    (d/"title.txt").write_text(title[:100], encoding="utf-8")
    (d/"description.txt").write_text(f"{c['short']}\n\n📄 PDF 報告下載：{PAGES}chapters/{c['dir']}/{c['guide']}.pdf\n" + (f"📄 English PDF: {PAGES}{c['pdf_en']}\n" if c.get('pdf_en') else "") + f"教材本文：{REPO_URL}/tree/main/chapters/{c['dir']}{common}", encoding="utf-8")
    (d/"tags.txt").write_text(", ".join(c["tags"] + ["GF180MCU","open source EDA","Claude Code","analog IC","tutorial"]), encoding="utf-8")
print("ok")

# embed the generated YouTube texts so youtube/uploader.html works from file:// too
for sc in site["chapters"]:
    if sc.get("appendix") and not sc.get("video"): continue          # appendix without a video
    d = R/"youtube"/"upload"/f"ch{sc['n']}"
    sc["yt_title"] = (d/"title.txt").read_text(encoding="utf-8")
    sc["yt_desc"] = (d/"description.txt").read_text(encoding="utf-8")
    sc["yt_tags"] = (d/"tags.txt").read_text(encoding="utf-8")
(R/"site-data.js").write_text("window.SITE = " + json.dumps(site, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")

# upload mapping table (CSV for Excel + embedded in uploader.html)
import csv
with open(R/"youtube"/"upload_table.csv","w",encoding="utf-8-sig",newline="") as fh:
    w=csv.writer(fh); w.writerow(["章","影片檔(youtube/videos/)","大小MB","YouTube標題","字幕檔","縮圖","YouTube影片ID(上傳後填)"])
    for sc in site["chapters"]:
        if sc.get("appendix") and not sc.get("video"): continue
        vf=R/sc["video_file"]; mb=round(vf.stat().st_size/1e6,1) if vf.exists() else ""
        w.writerow([sc["n"],vf.name,mb,sc["yt_title"],f"youtube/upload/ch{sc['n']}/subtitles.srt",f"youtube/upload/ch{sc['n']}/thumbnail.png",sc["yt"]])
