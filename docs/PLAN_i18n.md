# 網站英文版計畫 / English edition plan

日期 / Date：2026-12-05

## 目標 / Goals

- 網站可切換中文／English（右上角按鈕，記在 `localStorage.lang`，也可用 `?lang=en`）。
  The site switches between Chinese and English (top-right button, remembered in `localStorage.lang`, or `?lang=en`).
- 每章都有英文教材：`GUIDE_*.en.md`、`.en.html`、`.en.pdf`，和中文版放在同一個資料夾、共用 `img/`。
  Every chapter gets an English guide (`GUIDE_*.en.md/.html/.pdf`) next to the Chinese one, sharing `img/`.
- 主站 `README.md` 中英並列，不切換。
  The repo `README.md` shows Chinese and English side by side (no switch).
- 影片暫不做；之後可能另做英文配音與字幕，放在另一個 YouTube 播放清單。
  Videos are out of scope for now; an English-dubbed playlist may follow later.

## 做法 / How

| 項目 / Item | 內容 / Details | 負責 / Owner |
|---|---|---|
| 翻譯 / Translation | 以 `chapters/<dir>/GUIDE_*.md`（已發佈版）為準翻成英文，數字、程式碼、圖檔路徑不變；開頭註明「由中文原稿翻譯，以中文為準」 | Sonnet 5.5（4 個子代理平行） |
| HTML／PDF | `tools/md2pdf.py GUIDE_x.en.md`：檔名以 `.en` 結尾時輸出 `lang="en"`、英文字型優先 | 子代理 |
| 網站資料 / Site data | `tools/build_site_data.py` 每章加 `title_en`、`short_en`、`label_en`、`tags` 共用；自動填 `html_en`、`pdf_en`、`md_en` | Opus |
| 網頁 / Page | `index.html` 靜態文字用 `.zh`／`.en` 成對元素；動態文字用 `T(zh, en)`；切換時重繪 | Opus |
| 說明文件 / Docs | `README.md` 中英並列；`docs/INSTALL.en.md`、`docs/THIRD_PARTY.en.md` | Opus／Sonnet |
| 檢查 / Review | Opus 抽查每章的標題、規格表與結論數字 | Opus |

## 限制 / Known limits

- 圖片裡的中文標註（例如部分圖表、截圖）暫不重畫，英文說明在圖說（caption）。
  Chinese labels inside figures are not redrawn yet; the English captions explain them.
- `docs/USAGE.md` 的統計表維持中文（由腳本產生）。
  `docs/USAGE.md` (generated) stays in Chinese for now.

## 之後每一章（第八章起）/ From chapter 8 on

1. 中文 `GUIDE_*.md` 定稿後，同一輪就產出 `GUIDE_*.en.md`，跑 `md2pdf.py` 產生兩種語言的 HTML／PDF。
   When the Chinese guide is final, write `GUIDE_*.en.md` in the same pass and build both HTML/PDF.
2. 在 `build_site_data.py` 的 `CH` 加一筆，同時填 `title`／`title_en`、`short`／`short_en`、`label`／`label_en`。
   Add the chapter to `CH` with both language fields.
3. 首頁成果圖的圖說（`G` 陣列）中英各一。
   Gallery captions in both languages.
4. 章節 README 中英並列。Chapter README side by side.
5. 每次更新網站，都在 `build_site_data.py` 的 `UPDATES` 最上面加一行（時間、中文、English），網站的「最後更新」標籤、浮動視窗、完整紀錄表與 `docs/CHANGELOG.md` 都由它產生。
   Every site update adds one line at the top of `UPDATES` in `build_site_data.py` (time, Chinese, English); the last-updated badge, the pop-up panel, the full log table and `docs/CHANGELOG.md` are all generated from it.

## 預設語言 / Default language

2026-12-05 起網站預設英文，使用者可用右上角按鈕切成中文（記在 `localStorage.lang`，或用 `?lang=zh`）。
Since 2026-12-05 the site opens in English; visitors can switch to Chinese with the top-right button (saved in `localStorage.lang`, or `?lang=zh`).
