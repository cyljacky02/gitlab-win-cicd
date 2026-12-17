# 三個月試用期工作報告｜現場版

[PowerPoint](probation-brief.pptx) · [PDF](probation-brief.pdf) · [逐頁講稿](speaker-notes.md) · [全頁總覽](overview.png) · [三組前後對照](comparison.png)

共 11 頁。第 1–7 頁介紹工作成果，第 8 頁對照 11/13 與 12/17 的進度，第 9–11 頁說明全景、MailOps 與後續規劃。第 5、6、10 頁採用示意資料。

[設計依據與逐頁調整](../../research/probation-presentation-design.md) · [學術研究摘要](../../research/probation-slide-evidence.md) · [原版](../probation-report/README.md)

## 更新方式

[產生程式](../../../tools/render_probation_brief.py) 包含投影片版面與內文，標題和講者備註來自 `speaker-notes.md`。重建會覆寫同名輸出，直接在 PowerPoint 修改的版本請另存。專案根目錄下執行以下指令即可更新簡報。

```powershell
.\.venv-slides\Scripts\python.exe tools\render_probation_brief.py
```

加上 `--office` 及本機 LibreOffice 的 `soffice.com` 路徑即可自動匯出 PDF、總覽與各頁預覽。`comparison.png` 是這次改版的對照快照。
