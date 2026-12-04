# AIgile OSS 銀行導入：交付差異與來源筆記

**查核快照：2026-12-04（UTC）。** 比對 `alansid/aigile-oss` 與 `cyljacky02/aigile-oss` 的公開 Git refs、GitHub PR／Release／Actions API，以及固定 SHA 的原始碼。本文的「已交付」指**程式已進 fork `main`**；不等於已發布映像、已部署到銀行或已通過銀行驗收。以預設工作區及其中的專案為範圍，不納入多工作區，也不涵蓋攻擊、漏洞利用或規避操作。

## 投影片可用的結論

1. **沿用原有的人與 AI 協作平台，補上公司身分與專案授權。** 自架版新增 AD 登入；目錄驗證只確認身分，不直接授予專案權限，仍由具名邀請、成員資格與角色決定准入。[企業登入 PR #176][p176]、[LDAP／AD 擴充 PR #203][p203]、[權限 PR #22][p22]
2. **把專案治理做成可操作的流程。** 專案建立可要求先送審；集中處理審核；專案範本統一預設值，看板狀態可依專案自訂；敏感刪除可要求再驗證，提供稽核紀錄與復原期。[PR #62][p62]、[#75][p75]、[#76][p76]、[#2][p2]、[刪除功能實際合入 commit][del]
3. **交付可驗收的自架版本，不等於完成上線。** fork 可用既有 Node／Docker 部署方式接企業 AD；`v1.3.0-rc.4` 是預發版，其 GitHub 容器發布工作因 CI 未通過而跳過。銀行 AD 實機與部署未有公開驗收證據。[部署說明][ad-config]、[RC.4 發行頁][rc4]、[發布工作][rc4-image]、[實機驗收清單][accept]

## 三個比較基準

| 角色 | 已驗證的 ref 與完整 SHA | 該 ref 的意義 |
| --- | --- | --- |
| 共同基線 | [上游 `v1.0.7`][base-release]；[`1fced4e2ae623f2a5664e5f28f42f991d4f634f9`][base-sha] | 兩庫同名 tag 指向同一 commit，亦是兩邊 `main` 的實際 merge base；不是以推測日期選的基線。 |
| 上游 HEAD | [`alansid/aigile-oss:main`][up-ref]；[`11444749a30d3e249a356c21162f7bc742b24e42`][up-sha] | 相對基線 134 個 commit。最新公開正式 Release 是 [`v1.0.9`][up-release]（`c7f106e5`），不是這個 HEAD；HEAD 的 `package.json` 仍標 `1.0.9`。 |
| fork HEAD | [`cyljacky02/aigile-oss:main`][fork-ref]；[`0730635095dbc280c94d8e50b40d4023ad6953bd`][fork-sha] | 相對基線 665 個 commit（含合併歷史，不是功能數）。`package.json` 標 `1.3.0-rc.4`，但 [RC.4 tag 的實際 commit][rc4-sha] 為 `383132c8bf08778a90fc26a3e25b4292db67743d`；晚於 tag 的 main 合併是 #218（文件）與 #213（程式及測試修正）。GitHub API 的最新正式 Release 仍是 [`v1.2.0`][fork-latest]。 |

兩庫均可由 Git HTTPS 取得 refs，且同庫的 [基線 → 上游 HEAD][up-compare]、[基線 → fork HEAD][fork-compare] 可用 GitHub Compare API 重查。[fork 的 GitHub repo API][fork-repo] 回傳 `private:false`、`fork:false`，所以本文的「fork」指由 Git 歷史證實的衍生庫，不代表 GitHub 將兩庫放在同一 fork network。跨庫 Compare API 實測為 `404`，以同一個暫存 bare repo fetch 兩邊 `main` 後，用 `git merge-base` 與 `git rev-list --left-right --count` 得到 `134 665`；不是把新上游 `main` 當 fork 的祖先。

## fork 已交付：身分與授權

| 能力 | 可驗證的行為與狀態 |
| --- | --- |
| AD 登入和專案准入分離 | [#176][p176] **已合併**（`19d91733`）；[#175][p175] 是 **已合併的設計文件**。依目錄範圍與穩定 `objectGUID` 辨識身分；既有帳號可明確連結以保留資料。無成員資格者登入只見邀請指引與登出，可由管理員發給綁定目錄身分的邀請，接受後才取得約定角色。啟用公司登入時關閉一般本機登入／自行註冊；部署主機可為專用救援帳號簽發一次性連結。[ADR 0012][ad-adr]、[登入與邀請程式][login-code]、[公司登入說明][ad-lifecycle] |
| 名冊、角色、離職與中斷 | [#22][p22] **已合併**（`ace0a8dd`）：平台／預設工作區／專案分層，專案有管理員、成員、檢視者，並支援公開、申請、私人等可見性；上層管理權不等同於加入成員。人類裝置及即時連線至多沿用最近一次成功目錄確認後 15 分鐘；確認已連結的 AD 身分停用後撤銷裝置、名下 AI Token 與未用接入連結。單純 AD 中斷不等於確認停用；有效 AI Token 可繼續工作，未連結到 AD 的帳號也不能靠 AD 停用事件撤銷。不是「全體 Token 在 15 分鐘內一律撤銷」。[授權程式][access-code]、[目錄檢查程式][directory-accounts]、[公司登入說明][ad-lifecycle] |
| 自架目錄連線及診斷 | [#203][p203] **已合併**（`5a69cc15`；追蹤 [Issue #178][i178] 截至查核仍開啟）。預設 LDAPS，支援 StartTLS 且不降級；校驗 CA／主機名稱，支援 DNS SRV 探索、指定 DC 與受限備援。`ad:check` 驗證設定與連線，選用互動認證檢查不寫平台資料庫。後續提交 [`340388b`][dns] 加入 AD 專用 DNS resolver，[`030b62b`][env] 讓 `start`、`ad:check`、`admin-rescue` 自動載入本機 `.env`；兩者在 [RC.3][rc3]。瀏覽器端預設 HTTPS；[RC.2][rc2] 的非加密 HTTP 是另設的相容例外，不是銀行建議組態；亦不把非加密 LDAP 當賣點。公司目錄驗證限 **Node／Docker**，不支援 Workers；未聲稱 Kerberos、SAML/OIDC 或 AD 群組自動授權。[固定 SHA 的 README][ad-config]、[Compose 傳入設定][compose-ad] |

## fork 已交付：專案治理與協作

| 能力 | 可驗證的行為與狀態 |
| --- | --- |
| 建立專案的申請與核准 | [#62][p62] **已合併**（`b4198355`）：可設只限管理員、成員須申請核准，或允許成員直接建立。在須核准模式，核准與建立專案在同一個交易，申請人成為初始專案管理員；不是既有的「申請加入專案」。[#81][p81]、[#87][p87] **已合併**，補上平台帳號審核歸屬，並以帳號角色／狀態驗證平台管理員授權。[建立申請程式][request-code] |
| 審核收件匣 | [#75][p75] **已合併**（`46430b87`）：在既有收件匣整合建立專案申請、加入申請、技能審核的呈現，新增的重點是合併視圖與建立申請處理，不是從零打造收件匣。較 RC.4 新的 [#213][p213] **已合併**，修正審核列表「載入更多」遇即時更新、申請對話框競態與已讀通知被舊回應重現。 |
| 專案範本、自訂看板 | [#76][p76] **已合併**（`46e6e80d`）：可建立、編輯、停用專案範本，套用的是**專案可見性及看板狀態預設值**，送出前可確認；申請保留提交時內容。 [#2][p2] **已合併**（`00da8b50`）：各專案可自訂狀態名稱、順序、顏色；既有流程仍依固定狀態類別運作。不是上游的「卡片範本」，也不等同上游 HEAD 的可設定工作流程。[範本程式][template-code]、[看板程式][status-code] |
| 可復原刪除、稽核及再驗證 | `v1.0.7` 已有刪除、事件紀錄及備份；fork 對訊息、專案訊息批次與專案刪除增加復原期（平台預設 30 天，可調整，0 天可直接永久清除）、稽核紀錄、敏感操作再驗證（裝置 10 分鐘有效）。這是應用內可查的稽核，不宣稱防竄改或等同 SIEM。[PR #37][p37] 的 [API][p37-api] 顯示 **closed、`merged:false`**，但 Git `main` 的 [`650e568`][del] 明確手動合入該分支（第二父 `b1b0f583`），並可在 [v1.2.0 Release][fork12]、[稽核程式][audit-code]、[復原期程式][recovery-code] 核對；應寫「功能已進 main」，不可寫「GitHub PR #37 已合併」。 |
| Codex CLI 協作穩定性 | [#209][p209] **已合併**（`e2bffaa0`），進 RC.4：強化 watcher 身分核對、派工確認和復原，以及連線診斷。這是既有 Codex／AI 協作的可靠性改良，不是新增 Codex 介接；[實機報告][codex-report] 有 Windows 本機環境結果，不代表銀行環境或 macOS／Linux 實機均已驗證。 |

## 自架部署：繼承、改動、驗收

| 面向 | 基線已具備／fork 新增的行為 |
| --- | --- |
| 安裝形態 | **繼承**：Docker／Node、SQLite 預設及選用 PostgreSQL、獨立的文件儲存、Cloudflare Workers/D1/R2 方案、非 root 容器與 health check。PostgreSQL Compose overlay 與基線相同，並非新增 PostgreSQL 支援。**新增**：容器含選用 LDAP 驅動、Compose 傳入 AD 設定，可用唯讀 CA 檔；AD 不在 Workers 上提供。實際行內拓樸未佐證。[基線部署說明][base-deploy]、[基線 PostgreSQL 說明][base-pg]、[基線 Dockerfile][base-docker]、[fork Dockerfile][fork-docker]、[Compose][compose-ad] |
| 資料遷移與復原 | **繼承**：已可備份、還原及把 SQLite 搬到 PostgreSQL。**加強**：[#87][p87] 修正 FK 父子表複製順序；[`84dd834`][snapshot] 新增來源一致快照與逐列內容核對，目標交易不符便取消。[#168][p168]、[#169][p169] **已合併**，補上只匯出仍有效的文件、還原卡住時可重來／放棄，以及 PostgreSQL 還原寫入與儲存清理的順序防護。官方未驗證多個程式共用同一 `docs` 目錄；回退到 `v1.2.0` 要用升級前的環境備份，不可把已套 015–018 的資料庫直接交給舊版。亦不能把這份 runbook 當作 fork 與新上游的資料庫互換保證。[搬遷程式][migration-code]、[還原程式][backup-code]、[升級／回退 runbook][runbook]、[文件儲存注意事項][doc-store] |
| 發布流程 | [#38][p38] **已合併**（`93b4ddc8`），改為手動或由 `v*` tag 的發布流程呼叫完整 CI，普通 push／PR 不自動觸發此工作。CI 包含跨 OS SQLite、PostgreSQL、local D1 與 Docker；通過後才發布多架構 GHCR 映像，以 workflow 使用的 `ghcr.io/${{ github.repository }}` 為準，不把 README 沿用的上游映像名稱當 fork 映像。[CI 定義][ci]、[Release 定義][release-flow] |
| 目前可核實的發行／測試 | [RC.4 預發版][rc4] 存在，但 [tag 的 Release image workflow][rc4-run] 失敗，`image` [工作為 skipped][rc4-image]；不能據此宣稱該 run 已發送映像或已更新 `latest`。另有 [#213 的分支 CI][pr-ci] 在 `0265b788` 六個工作成功，不是 RC.4 tag，也不是 `07306350`；查核時 [Actions API 查無 `07306350` 的公開 run][head-ci]。本次僅核對原始碼及公開 CI，未重跑 Aigile 測試、未查核 registry digest、也未連銀行環境。 |
| 銀行上線前需補的證據 | 用**同一個指定 SHA／映像 digest**跑銀行 staging：可信 HTTPS／CA、真實 AD（登入、改名、停用與中斷、DC 備援、按角色准入）、部署主機救援、指定資料庫及文件卷的還原與退回。這些是驗收項，不可寫成已通過。local D1 不等於 hosted D1；[Issue #50][i50] 仍開啟，不能宣稱三種資料庫已在實際服務環境全部驗證。[驗收清單][accept] |

## 上游能力不要算成 fork 成果

- **共同基線 `v1.0.7` 已有**人與 AI 的訊息／通知、看板／卡片／交接、收件匣、成員邀請及加入申請、MCP／Codex 介接、知識庫、備份、一次性管理員救援連結。可說 fork 擴充准入和治理，不能說建立了這些底層能力。[基線功能][base-features]、[基線加入方式][base-join]、[基線救援][base-rescue]、[基線 Release][base-release]
- **上游在分流後另行開發**：[v1.0.8][up108] 已有程式碼審查、批次驗收、卡片附件、多程式庫；[v1.0.9][up-release] 有管理員選擇的 REST 接入；[上游 HEAD][up-sha] 有可設定工作流程、卡片同步與 Launcher 項目；[上游卡片範本][up-template] 與 [PDF 抽字][up-pdf] 也有自己的提交。比較時區分「上游已有」與「fork 已承接」；本文未將這些上游分流後的功能視為 fork 的交付。fork 的 [#219][p219]（批次驗收 UI、PDF 解析與 REST 政策）仍 **open、未合併**；[#206][p206]（Windows-first CI 改造）仍 **open、draft**，不能用 #213 的修補替它宣稱已交付。[#218][p218] 雖 **已合併**，是 ADR／詞彙文件，不把其中規劃算成已實作功能。

[base-release]: https://github.com/alansid/aigile-oss/releases/tag/v1.0.7
[base-sha]: https://github.com/alansid/aigile-oss/commit/1fced4e2ae623f2a5664e5f28f42f991d4f634f9
[up-ref]: https://api.github.com/repos/alansid/aigile-oss/git/ref/heads/main
[fork-ref]: https://api.github.com/repos/cyljacky02/aigile-oss/git/ref/heads/main
[up-sha]: https://github.com/alansid/aigile-oss/commit/11444749a30d3e249a356c21162f7bc742b24e42
[fork-sha]: https://github.com/cyljacky02/aigile-oss/commit/0730635095dbc280c94d8e50b40d4023ad6953bd
[up-release]: https://github.com/alansid/aigile-oss/releases/tag/v1.0.9
[up108]: https://github.com/alansid/aigile-oss/releases/tag/v1.0.8
[fork-latest]: https://api.github.com/repos/cyljacky02/aigile-oss/releases/latest
[fork12]: https://github.com/cyljacky02/aigile-oss/releases/tag/v1.2.0
[rc2]: https://github.com/cyljacky02/aigile-oss/releases/tag/v1.3.0-rc.2
[rc3]: https://github.com/cyljacky02/aigile-oss/releases/tag/v1.3.0-rc.3
[rc4]: https://github.com/cyljacky02/aigile-oss/releases/tag/v1.3.0-rc.4
[rc4-sha]: https://github.com/cyljacky02/aigile-oss/commit/383132c8bf08778a90fc26a3e25b4292db67743d
[rc4-run]: https://github.com/cyljacky02/aigile-oss/actions/runs/47020916204
[rc4-image]: https://github.com/cyljacky02/aigile-oss/actions/runs/47020916204/job/143973944921
[pr-ci]: https://github.com/cyljacky02/aigile-oss/actions/runs/47261888265
[head-ci]: https://api.github.com/repos/cyljacky02/aigile-oss/actions/runs?head_sha=0730635095dbc280c94d8e50b40d4023ad6953bd
[fork-repo]: https://api.github.com/repos/cyljacky02/aigile-oss
[up-compare]: https://api.github.com/repos/alansid/aigile-oss/compare/1fced4e2ae623f2a5664e5f28f42f991d4f634f9...11444749a30d3e249a356c21162f7bc742b24e42?per_page=1
[fork-compare]: https://api.github.com/repos/cyljacky02/aigile-oss/compare/1fced4e2ae623f2a5664e5f28f42f991d4f634f9...0730635095dbc280c94d8e50b40d4023ad6953bd?per_page=1
[p2]: https://github.com/cyljacky02/aigile-oss/pull/2
[p22]: https://github.com/cyljacky02/aigile-oss/pull/22
[p37]: https://github.com/cyljacky02/aigile-oss/pull/37
[p37-api]: https://api.github.com/repos/cyljacky02/aigile-oss/pulls/37
[p38]: https://github.com/cyljacky02/aigile-oss/pull/38
[p62]: https://github.com/cyljacky02/aigile-oss/pull/62
[p75]: https://github.com/cyljacky02/aigile-oss/pull/75
[p76]: https://github.com/cyljacky02/aigile-oss/pull/76
[p81]: https://github.com/cyljacky02/aigile-oss/pull/81
[p87]: https://github.com/cyljacky02/aigile-oss/pull/87
[p168]: https://github.com/cyljacky02/aigile-oss/pull/168
[p169]: https://github.com/cyljacky02/aigile-oss/pull/169
[p175]: https://github.com/cyljacky02/aigile-oss/pull/175
[p176]: https://github.com/cyljacky02/aigile-oss/pull/176
[p203]: https://github.com/cyljacky02/aigile-oss/pull/203
[p206]: https://github.com/cyljacky02/aigile-oss/pull/206
[p209]: https://github.com/cyljacky02/aigile-oss/pull/209
[p213]: https://github.com/cyljacky02/aigile-oss/pull/213
[p218]: https://github.com/cyljacky02/aigile-oss/pull/218
[p219]: https://github.com/cyljacky02/aigile-oss/pull/219
[i50]: https://github.com/cyljacky02/aigile-oss/issues/50
[i178]: https://github.com/cyljacky02/aigile-oss/issues/178
[del]: https://github.com/cyljacky02/aigile-oss/commit/650e56845eef02c6569f06d5028e7a4c9be6d546
[dns]: https://github.com/cyljacky02/aigile-oss/commit/340388b39bec6087c3b76866188f9742b6d089d0
[env]: https://github.com/cyljacky02/aigile-oss/commit/030b62b4d9480e88411aac8249db746899dd81ab
[snapshot]: https://github.com/cyljacky02/aigile-oss/commit/84dd8349940a498adcc20d99d5d37e39e64016ff
[ad-adr]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/adr/0012-directory-sign-in-with-workspace-invitations.md#L5-L19
[ad-config]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/README.md#L217-L234
[ad-lifecycle]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/README.md#L226-L234
[login-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/login.js
[access-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/access.js
[directory-accounts]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/directory-accounts.js#L137-L238
[compose-ad]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docker-compose.yml#L18-L42
[request-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/project-creation-requests.js
[template-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/project-templates.js
[status-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/statuses.js#L29-L74
[audit-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/audit.js
[recovery-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/core.js#L298-L321
[codex-report]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/codex-reliability-report.md#L51-L140
[base-features]: https://github.com/alansid/aigile-oss/blob/1fced4e2ae623f2a5664e5f28f42f991d4f634f9/README.md#L105-L169
[base-deploy]: https://github.com/alansid/aigile-oss/blob/1fced4e2ae623f2a5664e5f28f42f991d4f634f9/README.md#L171-L192
[base-join]: https://github.com/alansid/aigile-oss/blob/1fced4e2ae623f2a5664e5f28f42f991d4f634f9/README.md#L195-L207
[base-rescue]: https://github.com/alansid/aigile-oss/blob/1fced4e2ae623f2a5664e5f28f42f991d4f634f9/README.md#L269-L301
[base-pg]: https://github.com/alansid/aigile-oss/blob/1fced4e2ae623f2a5664e5f28f42f991d4f634f9/README.md#L324-L374
[base-docker]: https://github.com/alansid/aigile-oss/blob/1fced4e2ae623f2a5664e5f28f42f991d4f634f9/Dockerfile#L4-L24
[fork-docker]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/Dockerfile#L4-L24
[doc-store]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/README.md#L371-L406
[migration-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/scripts/sqlite-to-pg.js#L40-L112
[backup-code]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/src/backup.js#L194-L330
[runbook]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/release-runbook.md#L84-L104
[accept]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/docs/release-acceptance-checklist.md#L27-L64
[ci]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/.github/workflows/ci.yml
[release-flow]: https://github.com/cyljacky02/aigile-oss/blob/0730635095dbc280c94d8e50b40d4023ad6953bd/.github/workflows/release.yml
[up-template]: https://github.com/alansid/aigile-oss/commit/9a0eaeaca6692e2318332c9c4156342fd5302bc3
[up-pdf]: https://github.com/alansid/aigile-oss/commit/d19e98ed27a6f70da5e6b5dc3634e02dfa50e9cd
