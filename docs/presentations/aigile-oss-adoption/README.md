# Aigile OSS 行內導入回顧

**[可編輯 PowerPoint](aigile-oss-adoption.pptx)** · [PDF](aigile-oss-adoption.pdf) · [逐頁總覽](overview.png) · [講者備註](speaker-notes.md)

2026-12-04 與原版 maintainer 同步用，共 14 頁。前 10 頁維持 AD／RBAC、專案治理與 Codex 導入回顧；最後 4 頁說明維護成本，並對照自研機制與可採用的框架／套件。不展開自架與發布。

| 頁次 | 主題 |
| --- | --- |
| 1–3 | 封面、AD 登入／敏感操作再驗證／停用後撤銷、專案 RBAC |
| 4–5 | 三種建案政策；自訂看板排卡與專案範本 |
| 6–7 | 專案／聊天／單則訊息清除與復原、稽核 |
| 8–10 | Codex 漏派工與重送、重連與診斷，以及行內受控命令的人工核准 |
| 11–12 | `app.js` 三版行數圖、三套 DB 與測試維護圖 |
| 13–14 | 對照自研機制與候選工具：前端框架、測試、後端路由及資料庫遷移 |

## 證據與版型

- [兩庫與交付差異](../../research/aigile-delivery.md) · [Codex 與待辦](../../research/aigile-backlog.md) · [DB、升退版與測試維護證據](../../research/aigile-maintenance.md)。比較核對共同祖先 v1.0.7 `1fced4e`、原版 `1144474`、行內版 `0730635`。未重跑 Aigile 或登入行內環境；Codex 結果以公開的 Windows 本機實測報告為準。人工核准的描述是行內導入回報，不是公開程式結論。
- [期中報告](../midterm-report/overview.png) 提供封面、暖白／深墨、章節籤與結論列；[POC 審查](../poc-implementation-review/overview.png) 提供三欄對照、來源頁尾與藍（基礎）、青綠（交付）、橙（門檻或未定）的功能用色。版面保留原生文字、圖形與流程線，不使用整頁圖片。新增頁由舊版期中報告的數字對照與 POC 分流圖延伸為等尺度長條圖、DB 分流與按提交數比例繪製的修正圖。

## 重建

用既有簡報的 Python 環境及桌面 PowerPoint。所有內容與講者備註以 [deck.json](deck.json) 為來源；手改 PPTX 後重建會覆寫。

```powershell
.\.venv-slides\Scripts\python.exe tools/render_aigile_adoption.py
```

可加 `--pptx-only` 跳過 PDF 和總覽；也可用 `--output-dir` 指向新目錄。PDF 從實際 PPTX 匯出，生成時逐頁比對可見文字及頁數。PPTX 使用 Microsoft JhengHei，未嵌入字型。
