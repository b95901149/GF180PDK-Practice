# GF180PDK 實作練習：Git repo 計畫

參考原內網專案 `clin/GF180MCU`（Gitea）的佈置：根目錄放 README／INSTALL，`docs/` 放文件，一章一個資料夾，大型成品不進版控。這裡改成對外公開版。

## 決定
| 項目 | 決定 | 原因 |
|---|---|---|
| Repo 名稱 | `GF180PDK-Practice`（顯示名稱「GF180PDK 實作練習」） | GitHub repo 名稱只接受英數與 `-_.`，中文與空白會被轉掉，網址也難看 |
| 帳號 | github.com/b95901149，public | 使用者指定 |
| 網頁 | GitHub Pages，由 Actions 直接部署根目錄 | 教材 HTML 與 `img/` 相對路徑原封不動可用 |
| 影片 | YouTube 內嵌，mp4 不進版控 | 單檔 15–30 MB，6 支共約 130 MB，且 git 不適合放二進位 |
| 內部資料 | 不帶：內網 Gitea 位址、`PUSH_TEST.txt`、`GIT_PUBLISHING.md`、大型 `.lvsdb`／`.lyrdb`／語音樣本 | 與公開無關或太大 |
| 授權 | 程式 MIT、文字與圖 CC BY 4.0 | 常見的教材組合；可改 |

## 內容來源對照
| 本 repo | 來源（openPDK） |
|---|---|
| chapters/00 | docs/ngspice_tutorial ＋ projects/rx5g_student/export/ads_lna/consistency |
| chapters/01–05 | docs/xschem_pdk_tutorial、layout_drc_tutorial、lna_design_tutorial、rx5g_system_tutorial、rx5g_improve_tutorial |
| docs/ | INSTALL.md、GF180-ngspice模型與製程檔.md、handoff_lna |

## 發佈步驟
1. 在 GitHub 建空 repo `GF180PDK-Practice`（public，不要勾 README／license）。
2. 本機：`git add -A && git commit -m "Initial release"`，`git remote add origin https://github.com/b95901149/GF180PDK-Practice.git`，`git push -u origin main`。
3. Settings → Pages → Source 選 **GitHub Actions**。幾分鐘後網址：`https://b95901149.github.io/GF180PDK-Practice/`。
4. 上傳 YouTube（見 `youtube/uploader.html`），把 6 個影片 ID 填進 `tools/build_site_data.py` 的 `YT_IDS`，執行 `python3 tools/build_site_data.py`，commit、push；網頁自動換成內嵌播放。
5. 每次 push 前先確認沒有金鑰、密碼、內網位址。

## 待你確認
- ch0 的定義：我把「起點報告」當成 ngspice 教學 ＋ ADS 一致性比對報告。若你指的是別份文件，替換 `chapters/00-*`。
- 授權是否要改。
- ch0 與早期 RX-5G 的 Claude 用量需在原機器統計後補進 `docs/USAGE.md`。
