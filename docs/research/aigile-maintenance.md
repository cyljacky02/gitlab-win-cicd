# AIgile 維護證據｜三張簡報的來源筆記

查核快照為 **2026-12-04（UTC）**，程式基準為自維護版 `07306350`。本次查核採用固定 SHA 的原始碼、GitHub PR／Issue 與公開 Actions 紀錄。 [固定 commit][pin]、[既有待辦筆記](aigile-backlog.md)

## 1｜跨平台修復與發布門檻

- **#213 已於 12/04 合併至 `07306350`。** 11 個可個別回退的 commit、18 個變更檔案、3 項產品修正（審查清單載入更多、申請完成誤關新對話框、已讀通知重現）。其餘是測試修正，例如 PostgreSQL 無法執行測試原用的 SQLite `INSERT OR REPLACE`、macOS 實體路徑差異、瀏覽器測試等畫面真正就緒。7 個新增瀏覽器回歸測試在該次 hosted run 增加 Ubuntu **29 秒**、PostgreSQL **41 秒**測試時間。 [PR #213][p213]、[PR API][p213api]
- **六個 CI 工作首次全綠的對象是 PR head `0265b788`。** 舊 `main` 的 run 在 Windows、macOS、PostgreSQL 失敗，修復分支中途仍有 Ubuntu、PostgreSQL 失敗。最終 run 為第 1 次嘗試，三個 OS 的 SQLite 工作與 PostgreSQL 工作各回報 **377/377**，local D1 與 Docker 也通過。簡報上的「全綠」應連同 run 和 SHA 標示。 [舊 `main` run][ci-old]、[中途 run][ci-mid]、[最終 run][ci-green]、[run API][ci-green-api]、[CI 定義][ci]
- 發布工作由 `v*` tag 觸發，須先通過 CI 才建置及推送映像。公開 Actions API 對合併 SHA `07306350` 回傳 **0 個 run**。`v1.3.0-rc.4` 的發布 run 使用較早的 `383132c8`，CI 失敗後 `image` 工作跳過。29／41 秒的指標只適合標成該次測試增量，工時、金額與未來工期無公開估算依據。 [發布工作定義][release]、[`07306350` 的 Actions API][ci-pin]、[RC.4 的 image 工作][rc4-image]、[PR #213][p213]

## 2｜共用升級 SQL，各資料庫分開驗證

- **共用的是 migration 編號、規劃與 SQL 來源。** 全新站以 `src/schema.sql` 建表並登記現有升級，舊站依 `schema_migrations` 按編號補套。SQLite 與 D1 使用 `migrations/` 的共用 SQL。PostgreSQL 共用相同檔名與順序，預設由 `ddlToPg` 轉換，必要時用 `migrations/pg/` 的同名檔取代。現有例子 `018_account_review_actors.sql` 的 PostgreSQL 版在重建表前加專用表鎖。 [共用規劃與 SQLite runner][sqlite]、[D1 runner][d1]、[PostgreSQL runner][pg]、[共用 018][m18]、[PostgreSQL 018][m18pg]
- **套用方式依資料庫而異。** SQLite 隨 Node／Docker 啟動，每個升級一個交易。PostgreSQL 也在啟動時執行，先取得升級用 advisory lock，再將待套升級置於同一交易。D1 由 Wrangler 逐批執行，已成功的步驟有紀錄，修正後可重跑。升級演練在 SQLite、PostgreSQL、local D1 分別檢查全新安裝、從舊版帶資料升級、結構一致性、備份還原與舊版能否再開啟。正式 Cloudflare D1／R2 另有 staging 驗收。 [升級 runbook][runbook-up]、[演練範圍][rehearsal]、[staging 驗收][accept]
- **回退看指定版本的相容性與備份。** 這個 SHA 相對 `edc10175` 的升級 SQL（含 PG 替代檔）和 `src/schema.sql` 完全相同，最後一號仍為 `018`，由 F-01 核對。新增 `019+` 或修改 `src/schema.sql` 須先完成新版相容性底線的三端演練並經維護者核准。符合 runbook 條件的單一工作區站點可用相同資料回退至 `edc10175`，無需執行降版 SQL。從 `v1.2.0` 升級會套用 `015–018`，舊版遇到未知升級紀錄會拒絕啟動。退回 `v1.2.0` 要還原升級前的平台備份，且會失去升級後的寫入。升級前應同時保留含附件與文件的應用備份，以及 SQLite 資料目錄／volume、PostgreSQL dump 或 D1 Time Travel 書籤等平台備份。D1 的 Time Travel 只涵蓋資料庫，R2 文件需另行保全。 [版本比較][floor-compare]、[F-01][f01]、[升級前備份][runbook-up]、[回退條件][runbook-down]、[現行 migration 限制][migration-readme]
- **#169 已於 12/02 合併，變更 42 個檔案。** 工作包括 PostgreSQL 還原交易鎖順序、還原世代寫入防護、清理租約與讀刪失敗重試。Schema、migration 和實體物件鍵維持原樣。PR 記錄候選 `8befdcb` 的本機 SQLite **354/354**、PostgreSQL **354/354**、local D1 **26/26**、識別碼回退演練 **20/20**、版本升級演練 **44/44**。候選 `7e88a72` 的 SQLite **13/13**、PostgreSQL **11/11** 是另一輪針對性重驗。 [PR #169][p169]、[PR API][p169api]
- **#177 仍開啟，屬研究與設計。** #169 將舊清理刪除晚於還原的文件儲存風險（B1）留給 #177，本機模擬記錄文件下載由 **200 變 404**。Issue 列出 **0/7** 研究與驗證關卡，涵蓋供應商保證、實際回退版本相容性、hosted D1／R2。投影片可標為「本機模擬、方案待選」。 [Issue #177][i177]、[PR #169][p169]

## 3｜偶發失敗的修復與驗收分開追蹤

三張 Issue 都開啟。下列進度來自 [PR #206][p206] 的整合分支，該 PR 仍為 draft。

- **#208，共用環境的測試隔離。** 分支已修正成功日誌的時間戳被誤判為 HTTP 401、PostgreSQL 鎖等待讀到別的 session，以及開機測試過早取得裝置 Token。每案例在適用的資料庫均有 **30/30 單跑、30/30 並行**。完整 PostgreSQL suite 另記錄 `plat388-ui-test` 首次失敗，應保留該紀錄。 [#208 進度][i208]、[分支重複驗證與完整 suite][r208]
- **#210，PostgreSQL 觀測隔離與殘餘失敗。** 將鎖等待／活動觀測限於測試自己的連線或資料表，並以受控回歸驗證。已修部分 UI 就緒問題，其他案例如 `fetch failed`、通知等待超時僅補診斷。該輪最終程式 head `5c2608c` 的預設 hosted CI 只有 **1/3** 首次全綠，後續登入問題轉至 #211。 [#210 進度][i210]、[分支 hosted 驗證][r210]
- **#211，hosted Windows 測試登入。** `46955873485` 的診斷顯示測試 Token 寫入約 **0.1 秒**後自瀏覽器儲存移除，同一 Token 的 `/api/me` 回 **200**，實際移除來源尚未確認。測試登入修正在 `c92756a` 對 SQLite 與 PostgreSQL 各有修前 **3/3 失敗**、修後 **3/3 通過**的受控回歸。含修正的不同 head 共 **13 次 hosted run** 無登入逾時，仍有其他 CI 紅燈，且 hosted 最終驗收待 #202。這組數字只描述測試樣本，無法估算正式站登入故障率或宣告偶發問題已根除。 [Windows 失敗工作][win-fail]、[現場診斷][win-report]、[#211 進度][i211]、[分支驗證明細][r211]、[最終驗收 #202][i202]

[pin]: https://github.com/cyljacky02/aigile-oss/commit/0730635095dbc280c94d8e50b40d4023ad6953bd
[p213]: https://github.com/cyljacky02/aigile-oss/pull/213
[p213api]: https://api.github.com/repos/cyljacky02/aigile-oss/pulls/213
[ci-old]: https://github.com/cyljacky02/aigile-oss/actions/runs/47113734902
[ci-mid]: https://github.com/cyljacky02/aigile-oss/actions/runs/47251439512
[ci-green]: https://github.com/cyljacky02/aigile-oss/actions/runs/47261888265
[ci-green-api]: https://api.github.com/repos/cyljacky02/aigile-oss/actions/runs/47261888265
[ci]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/.github/workflows/ci.yml
[release]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/.github/workflows/release.yml#L8-L26
[ci-pin]: https://api.github.com/repos/cyljacky02/aigile-oss/actions/runs?head_sha=0730635095dbc280c94d8e50b40d4023ad6953bd
[rc4-image]: https://github.com/cyljacky02/aigile-oss/actions/runs/47020916204/job/143973944921
[sqlite]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/migrations.js#L13-L69
[d1]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/scripts/migrate.js#L15-L47
[pg]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/db-pg.js#L174-L218
[m18]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/migrations/018_account_review_actors.sql
[m18pg]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/migrations/pg/018_account_review_actors.sql
[runbook-up]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/release-runbook.md#L26-L82
[rehearsal]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/release-runbook.md#L205-L213
[accept]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/release-acceptance-checklist.md#L66-L77
[floor-compare]: https://github.com/cyljacky02/aigile-oss/compare/edc10175a99269b27c079d4a7b8c5a33fd62d517...0730635095dbc280c94d8e50b40d4023ad6953bd
[f01]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/scripts/claim-rollback-rehearsal.mjs#L156-L193
[runbook-down]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/release-runbook.md#L84-L105
[migration-readme]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/migrations/README.md#L3-L10
[p169]: https://github.com/cyljacky02/aigile-oss/pull/169
[p169api]: https://api.github.com/repos/cyljacky02/aigile-oss/pulls/169
[i177]: https://github.com/cyljacky02/aigile-oss/issues/177
[p206]: https://github.com/cyljacky02/aigile-oss/pull/206
[i208]: https://github.com/cyljacky02/aigile-oss/issues/208#issuecomment-7344428489
[r208]: https://github.com/cyljacky02/aigile-oss/blob/fc56ec3999d998e93dad3391b266dc9a4a517b38/docs/testing/shared-environment-isolation-208.md#L37-L63
[i210]: https://github.com/cyljacky02/aigile-oss/issues/210#issuecomment-7358034492
[r210]: https://github.com/cyljacky02/aigile-oss/blob/fc56ec3999d998e93dad3391b266dc9a4a517b38/docs/testing/residual-ci-flakes-210.md#L246-L266
[win-fail]: https://github.com/cyljacky02/aigile-oss/actions/runs/46955873485/job/143729898213
[win-report]: https://github.com/cyljacky02/aigile-oss/blob/fc56ec3999d998e93dad3391b266dc9a4a517b38/docs/testing/residual-ci-flakes-210.md#L158-L175
[i211]: https://github.com/cyljacky02/aigile-oss/issues/211#issuecomment-7380455499
[r211]: https://github.com/cyljacky02/aigile-oss/blob/fc56ec3999d998e93dad3391b266dc9a4a517b38/docs/testing/kit-login-token-race-211.md#L88-L163
[i202]: https://github.com/cyljacky02/aigile-oss/issues/202
