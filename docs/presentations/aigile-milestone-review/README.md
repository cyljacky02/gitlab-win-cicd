# Aigile 平台階段性回顧

**[可編輯 PowerPoint](aigile-milestone-review.pptx)** · [PDF 預覽](aigile-milestone-review.pdf) · [逐頁總覽](overview.png) · [講者備註](speaker-notes.md)

2026-12-10 階段性報告與回顧簡報，共 10 頁。整理 Aigile 行內測試落地 POC、企業功能擴充與上游回流現況，以及後續治理擴散、平台架構與部門維運規劃。

| 頁次 | 章節 | 主題 |
| --- | --- | --- |
| 01 | 階段性報告 | 封面：行內測試落地、功能回流上游與後續演進方向 |
| 02 | 01｜版本與協作脈絡 | 三庫分工：主上游 `alansid/aigile-oss`（v2.0.7）、行內凍版 `cyljacky02/aigile-oss`（v1.3.0-rc.4）、協作分支 `cyljacky02/aigile-oss-alansid` |
| 03 | 02｜落地場景說明 | 行內測試機（Windows Server + Node.js + SQLite）落地、開發／維運雙軌 POC 與專案開發部對齊 |
| 04 | 02｜開發面實測與展示 | 四人多 AI 跑通「登入頁面優化」與 UX／PG Agent 主動驗測修復（**右側預留兩格截圖展示區**） |
| 05 | 03｜功能擴充：功能面 | AD、RBAC 多管理員、三種建案方式、自訂看板範本、多工作區、稽核與復原期（已查核皆回流主線） |
| 06 | 03｜功能擴充：底層面 | Codex 派工可靠度、還原保護與 LDAPS 診斷、新分支 React API 契約修正（上游 PR #2） |
| 07 | 04｜後續方向：治理與擴散 | 切版後雙向迭代維護模式，並邁向「一部門一工作區」與工作區管理員分權自治 |
| 08 | 04｜後續方向：平台架構 | Alan 主導 Vanilla JS → React 重構、行內選定單一 DB 後裁減相容層、待 React 穩定再切行內版 |
| 09 | 04｜後續方向：維運應用 | 部門日常看板化（類 Trello／Jira），並規劃導入 123 服務部客訴／問題信件自動開卡分類與通知 |
| 10 | 05｜階段總結與下一步 | Journey 曲線四階段演進路徑：已完成 → 進行中 → 近期規劃 → 中長期願景 |

## 風格與工具

- 沿用本庫 [過程簡報](../journey/overview.png)、[期中報告](../midterm-report/overview.png) 與 [Aigile 行內導入回顧](../aigile-oss-adoption/overview.png) 的統一視覺系統：暖白底（`#FCFBF7`）、深墨字（`#18394B`）、藍／青綠／橙功能語意色、章節籤、底部結論列、Journey 曲線路徑與虛線截圖預留框。
- 全頁使用 **PowerPoint 原生可編輯文字、圖形與箭頭**（`Microsoft JhengHei`），無整頁截圖；第 4 頁右側為可直接替換的虛線截圖預留區。

## 重建與測試

所有內容與講者備註以 [deck.json](deck.json) 為單一來源；手改 PPTX 後重建會覆寫。

```powershell
# 執行自動化版面、重疊與對比測試
.\.venv-slides\Scripts\python.exe -m unittest tests/test_aigile_milestone.py

# 重新建置 PPTX、講者備註、預覽圖與 PDF（有桌面 PowerPoint 時自動由 PowerPoint 匯出 PDF）
.\.venv-slides\Scripts\python.exe tools/render_aigile_milestone.py
```

可加 `--pptx-only` 只輸出 PPTX 與講者備註，或加 `--scene-preview` 直接由場景渲染預覽圖與 PDF（本機未安裝桌面 PowerPoint 時亦會自動退回場景預覽）。
