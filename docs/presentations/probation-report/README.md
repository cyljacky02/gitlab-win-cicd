# 三個月試用期工作報告

試用期間為 2026/09/29 至 12/28。進度統計截至 12/17，共 12 頁。

[PowerPoint 含逐頁講稿](probation-report.pptx) · [PDF](probation-report.pdf) · [全頁預覽](overview.png) · [講稿](speaker-notes.md)

## 報告重點

第 1–4 頁回看期中目標與實際進度，區分行外驗證、行內建置、Agent 安裝及連線。第 5–6 頁說明雷影地端一鍵換版的工作量與分工。第 7–9 頁介紹日常維運、變更通知自動化與 Aigile 行內試用。第 10–12 頁整理全景、MailOps 與後續時程。

雷影每台約 10–15 分鐘為本次換版執行時間。第 6 頁講者備註另列人工時間估算及後續驗證方式。精誠另外 39 台安裝與 12/21 月會均採預計時程。第 7、11 頁使用示意資料。

## 內容依據

- [期中工作報告](../midterm-report/speaker-notes.md)與[部署 POC 回顧](../poc-implementation-review/README.md)
- [變更審核清單自動化](../change-checklist-automation/speaker-notes.md)、[Aigile OSS 導入](../aigile-oss-adoption/README.md)與[Aigile 階段性回顧](../aigile-milestone-review/speaker-notes.md)
- [WinCD lite](https://github.com/cyljacky02/universal-windows-cd/tree/lite)、[WinCD 發布文件](https://github.com/cyljacky02/wincd)、[Aigile 行內版](https://github.com/cyljacky02/aigile-oss)、[Aigile 協作分支](https://github.com/cyljacky02/aigile-oss-alansid)及 [fumeki](https://github.com/cyljacky02/fumeki)

## 更新簡報

[deck.json](deck.json) 保存簡報文字及講者備註。重建會覆寫同名簡報與講稿，請先保存 PowerPoint 手動修改。從專案根目錄執行，採用原有 Windows 簡報環境與微軟正黑體。

```powershell
.\.venv-slides\Scripts\python.exe tools\render_probation_report.py
```

如需一併從簡報匯出 PDF 及預覽圖，請加上 `--office` 並指定 LibreOffice 的 `soffice.com` 路徑。本次 PDF 與預覽使用 LibreOffice 26.8.3 匯出。
