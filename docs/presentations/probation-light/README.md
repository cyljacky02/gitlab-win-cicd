# 三個月試用期工作報告｜淺底版

[PowerPoint](probation-light.pptx) · [PDF](probation-light.pdf) · [全頁總覽](overview.png) · [與原現場版並排比較](comparison.png) · [灰階檢查](grayscale.png)

本版採用[淺底版講稿](speaker-notes.md)，共 11 頁。[第 3 頁](preview-03.png)上半部以單列時間軸回顧四項已完成的里程碑，並以藍色時鐘標示各系統 VM 正在分批安裝 AZAGENT，下半部呈現已完成的 CI/CD 架構規劃。第 8 頁總結階段成果，第 9–11 頁說明後續計畫與開發中的工作。五個專案在封面等重呈現。

綠色勾號標記已完成的項目，藍色箭頭代表下一步，藍色時鐘代表進行中，琥珀色暫停符號指出待滿足的前提。第 4 頁和第 11 頁可用來預演不同進度的說明。

[設計取捨、逐頁修改與對比檢查](../../research/probation-theme-and-status.md) · [投影與螢幕閱讀研究](../../research/probation-background-evidence.md)

## 重建

從專案根目錄執行下列命令會覆寫淺底版簡報。手動修改的 PowerPoint 請另存。

```powershell
.\.venv-slides\Scripts\python.exe tools\render_probation_light.py
```

加上 `--office` 並指定 LibreOffice 的 `soffice.com` 路徑即可匯出 PDF、預覽及兩張對照圖。對照圖使用原現場版的 `preview-*.png`。
