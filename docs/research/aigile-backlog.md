# AIgile 分流比較：Codex 整合、待辦與維護成本

查核快照：**2026-12-04（UTC）**。以 GitHub REST API 的 Issue／PR 狀態和 Actions 結果、兩個 `main` 的 Git 歷史、固定 commit 的原始檔為準。只整理簡報相關項目，不列未完成的多工作區功能；本次未重跑來源 repo 的測試。

## 兩個 repo 的比較基準

- **原版 [`alansid/aigile-oss`](https://github.com/alansid/aigile-oss)**：`main` 為 [`1144474`](https://github.com/alansid/aigile-oss/commit/11444749a30d3e249a356c21162f7bc742b24e42)。[README](https://github.com/alansid/aigile-oss/blob/11444749a30d3e249a356c21162f7bc742b24e42/README.md#讓你的-ai-加入) 已有 Codex 一行啟動與重啟接回；最新 commit 也在改流程、卡片同步和啟動器。不能把「原版沒有 Codex」當成差異。
- **自維護版 [`cyljacky02/aigile-oss`](https://github.com/cyljacky02/aigile-oss)**：`main` 為 [`0730635`](https://github.com/cyljacky02/aigile-oss/commit/0730635095dbc280c94d8e50b40d4023ad6953bd)。[GitHub repo API](https://api.github.com/repos/cyljacky02/aigile-oss) 未標記為平台上的 fork（`fork: false`、無 `parent`）；但從兩個遠端抓取這兩個 `main` 後，`git merge-base` 確認共同祖先為 [`1fced4e`](https://github.com/alansid/aigile-oss/commit/1fced4e2ae623f2a5664e5f28f42f991d4f634f9)（v1.0.7）。`git rev-list --left-right --count` 為原版獨有 134、維護版獨有 665 個 commit；這是歷史分流量，不是功能數或工時。
- **公開待辦快照**：GitHub API 列出維護版 [82 張 open issues（不含 PR）](https://api.github.com/repos/cyljacky02/aigile-oss/issues?state=open&per_page=100)、[2 個 open PR](https://api.github.com/repos/cyljacky02/aigile-oss/pulls?state=open&per_page=100)；原版 [open issues](https://api.github.com/repos/alansid/aigile-oss/issues?state=open&per_page=100)／[open PR](https://api.github.com/repos/alansid/aigile-oss/pulls?state=open&per_page=100) 都是 0。兩邊數字只代表 GitHub 公開清單，不能推論私下待辦或維護量。

## 已合併：Codex CLI 可靠派工與恢復

- **[PR #209](https://github.com/cyljacky02/aigile-oss/pull/209) 於 12/03 合併至 `main`**；母規格 [#179](https://github.com/cyljacky02/aigile-oss/issues/179) 仍 open。重點是既有 Codex 整合的可靠性：通知篩選及分頁補查，避免大量 FYI 遮住工作；Watcher／MCP 須確認 Agent 身分才接工；連線恢復、有界未 ACK 對帳與派送紀錄；維持單一 Watcher、恢復正確前景對話，以及用唯讀 Doctor 區分 Watcher 在線、傳輸連線和 Codex 可接工。見[已合併的可靠性報告](https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/codex-reliability-report.md#1-已驗證與未驗證的根因假設)與[操作手冊](https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/codex-runbook.md)。查核的原版 `main` 不含這兩份文件或 `public/aigile-doctor.mjs`；不據此斷言原版沒有其他可靠性改良。
- **實機證據**：PR 摘要仍留有較早的「真實雙 Agent 待驗」字樣，但[後續 PR 更新](https://github.com/cyljacky02/aigile-oss/pull/209#issuecomment-7365372954)及[已合併報告 §3.4](https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/codex-reliability-report.md#L112-L157)記錄 Windows、Codex CLI `0.173.0`、隔離的本機 SQLite 測試：同目錄雙 Agent 交錯派工 **20/20**，各自獨立目錄也 **20/20**，無串線或重複。用了測試專用喚醒上限；macOS／Linux 實機與正式 Cloudflare／Supabase 拓樸未驗證。這不是正式環境 SLA。
- **使用者政策另列**：CLI 核准、沙盒和網路權限屬使用者／組織的獨立政策。[#179](https://github.com/cyljacky02/aigile-oss/issues/179) 明列不擴大權限或自動啟用無人值守執行；[#209 的恢復修正](https://github.com/cyljacky02/aigile-oss/commit/6cf6c154e979c853637b039bdb4aff574e790020)是避免重複 setup 並恢復原前景對話，不是繞過核准。

## 尚未合併：功能改寫、測試重構與架構重設

| 類型 | 維護版狀態 | 可放上投影片的範圍 |
|---|---|---|
| 功能實作：Wave 0 | **[PR #219](https://github.com/cyljacky02/aigile-oss/pull/219) open，非草稿**；[#214](https://github.com/cyljacky02/aigile-oss/issues/214)、[#215](https://github.com/cyljacky02/aigile-oss/issues/215)、[#216](https://github.com/cyljacky02/aigile-oss/issues/216) 都 open | 批次驗收 UI（Inbox／工作清單勾選、看板快速驗收）、Node／Docker 知識庫 PDF 抽字（可終止的隔離執行緒、資源上限）、管理員顯式選擇 REST 啟動傳輸（MCP 仍是預設，不靜默降級）。PR 自述零 migration，規格不阻塞 `v1.3.0` GA；原版已有[類似批次驗收測試](https://github.com/alansid/aigile-oss/blob/11444749a30d3e249a356c21162f7bc742b24e42/scripts/verify-batch-ui-test.js#L1-L5)，不可稱這項概念為維護版獨有。 |
| 測試／CI 重構 | **[PR #206](https://github.com/cyljacky02/aigile-oss/pull/206) open、草稿**；母規格 [#180](https://github.com/cyljacky02/aigile-oss/issues/180) open | Windows-first：草稿擬保留 Windows、PostgreSQL、D1、Docker 為必跑；Ubuntu／macOS 改為手動擴充。另有測試報告、fixture、排程與遷移分階段計畫。分支有[首次通過的 Actions 記錄](https://github.com/cyljacky02/aigile-oss/actions/runs/46934462407)，不代表 `main` 已改制或整份規格驗收。 |
| 近期產品缺陷 | **[#212](https://github.com/cyljacky02/aigile-oss/issues/212) open** | 中文等 IME 組字時，即時卡片更新會替換搜尋框、中斷輸入。Issue 說明測試中針對載入時機的修正不等於產品缺陷已修。 |
| 近期 CI 待辦 | **[#208](https://github.com/cyljacky02/aigile-oss/issues/208)、[#210](https://github.com/cyljacky02/aigile-oss/issues/210)、[#211](https://github.com/cyljacky02/aigile-oss/issues/211) open** | 共用測試環境偶發失敗、PostgreSQL 觀測須限於測試 session、hosted Windows 瀏覽器測試登入 Token 寫入競態；不是正式站登入故障的證明。 |
| 企業目錄擴充 | **[#178](https://github.com/cyljacky02/aigile-oss/issues/178) open**；首版 [PR #176](https://github.com/cyljacky02/aigile-oss/pull/176) 與擴充 [PR #203](https://github.com/cyljacky02/aigile-oss/pull/203) 均已合併 | #178 的較廣規格仍開啟；#203 已合入 LDAPS／StartTLS、DNS SRV 探索、指定網域控制站與受限備援，不能因 issue open 把已合併的子範圍當成待做。 |
| 架構重設 | **[#122](https://github.com/cyljacky02/aigile-oss/issues/122)、[#177](https://github.com/cyljacky02/aigile-oss/issues/177) open，研究／設計** | #122 探索通用 Agent 接入、派工與恢復；#177 探索儲存生命週期與回滾相容性。兩者都不可當作已核准重寫或已交付。 |

## 維護成本：三個可引用的佐證

| 證據 | 已確認的成本／範圍 | 界線 |
|---|---|---|
| **[PR #213：CI 修復](https://github.com/cyljacky02/aigile-oss/pull/213)**，12/04 合併 | 11 個可分別回退的 commit、18 個檔案，含 3 項產品修正（審查清單載入更多、申請表完成時誤關新對話框、Inbox 已讀項目復現），其餘為測試修正。包含 PostgreSQL 不支援 SQLite `INSERT OR REPLACE`、macOS 實體路徑及 UI 就緒時機等差異。[舊 `main` run](https://github.com/cyljacky02/aigile-oss/actions/runs/47113734902) 的 Windows／macOS／PostgreSQL 失敗；[修復分支中間 run](https://github.com/cyljacky02/aigile-oss/actions/runs/47251439512) 仍失敗；[最終修復分支 run](https://github.com/cyljacky02/aigile-oss/actions/runs/47261888265) 第一次全綠，六個工作涵蓋三種 OS、PostgreSQL、D1、Docker。 | 最終綠燈對應 **PR head `0265b78`**，不是合併後 `main` 的重跑或正式發布證明。[`release.yml`](https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/.github/workflows/release.yml#L20-L26) 要求 CI 先通過才建置及推送映像。PR 記錄 7 個新瀏覽器回歸測試增加 hosted Ubuntu **29 秒**、PostgreSQL **41 秒**；是該次測試增量，不是人力工時。 |
| **[PR #169：PostgreSQL 還原順序與清理租約](https://github.com/cyljacky02/aigile-oss/pull/169)**，12/02 合併；[#131](https://github.com/cyljacky02/aigile-oss/issues/131) 已關閉 | 42 個變更檔案；需協調 PostgreSQL 交易鎖順序、還原世代的寫入防護、排程清理及儲存讀刪失敗重試。PR 記錄本機候選 `8befdcb`：SQLite **354/354**、PostgreSQL **354/354**、本機 D1 **26/26**、claims 回滾演練 **20/20**、版本升級演練 **44/44**；合併前候選 `7e88a72` 另跑 SQLite **13/13**、PostgreSQL **11/11** 針對性重驗。 | 兩組數字對應不同候選，不等同 hosted D1／R2 通過。這次不改 schema、migration 或實體物件鍵，未包辦儲存層重設。 |
| **[Issue #177：Storage Architecture v2](https://github.com/cyljacky02/aigile-oss/issues/177)**，open | #169 將 B1 延至此票：Worker／R2 已接受的舊清理刪除可能晚於新還原，刪掉重用同一物件鍵的文件。Issue 記錄本機模擬可由 HTTP **200 轉為 404**；列出 **7 個尚未勾選**的研究／驗證關卡，含供應商保證、相容舊版的回滾驗證、hosted D1／R2。 | 未選定方案或授權改動儲存架構；不能把本機模擬當成正式站事故，也不能將 #169 已合併解讀成 B1 已修。 |

**簡報敘述建議：**「自維護版本已合併 Codex 可靠性修正；Wave 0 與 Windows-first CI 仍在 PR。維護成本已有跨平台回歸、CI 重跑與還原演練的公開紀錄，尚無足以確認投入工時、金額或未來工期的資料。」
