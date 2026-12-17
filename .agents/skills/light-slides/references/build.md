# 建置 LIGHT 簡報

將技能資料夾視為唯讀模板。從專案工作目錄執行，傳入已解析的技能路徑。所有內容寫進專案的 UTF-8 `deck.json`，保留它作為重建來源。

## 環境與輸出

沿用有相依套件的 Python 3.10 以上環境，例如專案的 `.venv-slides`。缺少套件時，在虛擬環境執行以下命令。以下 PowerShell 範例從 repo 根目錄執行。若技能安裝在個人目錄，將 `$skill` 設為當次載入的技能根目錄。

```powershell
$skill = Resolve-Path '.agents/skills/light-slides'
python -m pip install -r "$skill/scripts/requirements.txt"
```

預設讀取 Windows 微軟正黑體。換字型時，將環境變數 `LIGHT_FONT` 設為已安裝的中文字型家族名稱，`LIGHT_REGULAR` 和 `LIGHT_BOLD` 分別指向常規和粗體字型檔案，確保量字和實際顯示一致。

```powershell
python "$skill/scripts/render.py" ./deck.json ./output-v1
```

完整匯出需要 LibreOffice。可執行檔未在 PATH 時加上 `--office` 和 `soffice.com` 或 `soffice` 的完整路徑。只製作可編輯簡報及講稿時加 `--pptx-only`。另有桌面 PowerPoint 時也可用它匯出 PDF，再逐頁核對。資料留在本機。

使用新的輸出資料夾。產生程式會保護已有檔案的目錄，並在單行過長時指出頁次與文字。修改來源後重新建置。完整輸出包含 `slides.pptx`、`slides.pdf`、`speaker-notes.md`、`overview.png`、`grayscale.png` 與各頁 `preview-NN.png`。匯出時會比對頁數及可見字元，另外依技能指引檢查圖面。

## 內容檔

參照 [example.json](../assets/example.json) 中的欄位順序。要查看可編輯的原生圖形與備註，可開啟[範例 PowerPoint](../assets/example.pptx)。每頁提供 `layout`、`title`、`subtitle` 和口語 `notes`。內頁再加 `chapter`，可選 `status` 和 `footer`。狀態鍵採用 `done`、`active`、`next`、`wait`，緊接一段直接說明進度的短文字。版型可自由重複或跳過。

| 版型 | 適用內容 | 需注意的輸入 |
|---|---|---|
| cover | 工作範圍 | 1–5 個同等重要的主題，context 放期間或簡報者 |
| evidence | 有範圍與單位的數字 | 提供 status，搭配 2–3 個同狀態的支持事實 |
| timeline | 里程碑與流程分工 | 2–5 個節點，下方 2–4 步流程 |
| progress | 同一母體的兩組數量 | 兩組互斥且合計為母體，數量填非負整數，unit 放共同單位 |
| summary | 前後對照、選項比較 | 三欄、2–5 筆，最右欄留給最重要的結果 |
| roadmap | 後續行動 | 2–4 筆，逐行寫明狀態、負責對象與可核對的行動 |

遇到特殊分支圖、截圖或既有範本，可在專案內另建產生程式，沿用相同的標題、色票、狀態圖示及講稿流程。
