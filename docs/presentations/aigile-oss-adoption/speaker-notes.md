# Aigile OSS 行內導入回顧｜講者備註

資料基準：2026-12-04｜共同祖先 v1.0.7 `1fced4e`；原版 main `1144474`；行內版 main `0730635`。

## 01｜Aigile OSS 行內導入回顧

先感謝原版提供人與 AI 的協作起點。今天第一個重點是 AD 與 RBAC；接著用實際操作說明建案、排卡、清除／復原及稽核；最後拆解 Codex 為何接不穩、修了什麼，以及行內核准還有哪些限制。原版原已有看板、邀請、通知、事件與 Codex；不是把這些能力全部重算成行內新增。比較基準由兩個 main 的 Git merge-base 確認；已合入是公開程式狀態，不宣稱正式行內驗收。

https://github.com/alansid/aigile-oss/commit/11444749a30d3e249a356c21162f7bc742b24e42
https://github.com/cyljacky02/aigile-oss/commit/0730635095dbc280c94d8e50b40d4023ad6953bd

來源：比較基準：v1.0.7（1fced4e）；原版 main 1144474；行內版 main 0730635。

## 02｜AD 不只管登入，也管再驗證與撤銷存取

#176 加入企業目錄身分驗證。已連結員工保留原本帳號及成員資格；具名邀請綁定目錄身分，以穩定識別碼辨識同一人。啟用 AD 模式時關閉一般本機密碼登入與自助註冊；特殊救援有獨立機制。不宣稱 AD 群組自動對映專案角色。敏感操作先檢查應用權限；若沒有同一裝置 10 分鐘內的有效再驗證，AD 登入者須由 AD 再驗證，並非另稱多因子驗證。Aigile 啟動後每分鐘在背景檢查：用唯讀服務帳號和已連結的固定識別碼（objectGUID），向 AD 查詢仍有登入或 AI 存取的帳號，讀取 AD 回傳的停用標記；確認該身分在目錄查詢範圍內已不存在時也會撤銷。查詢逾時或結果不確定，不判定停用。這是查詢週期，不是保證一分鐘內撤銷。

https://github.com/cyljacky02/aigile-oss/pull/176
https://github.com/cyljacky02/aigile-oss/blob/07306350/README.md#L217-L234
https://github.com/cyljacky02/aigile-oss/blob/07306350/src/login.js
https://github.com/cyljacky02/aigile-oss/blob/07306350/src/directory-accounts.js
https://github.com/cyljacky02/aigile-oss/blob/07306350/src/directory-ldaps.js
https://github.com/cyljacky02/aigile-oss/blob/07306350/server.js

來源：來源：PR #176、ADR 0012、行內版公司登入說明與再驗證程式。

## 03｜同一個專案，管理、協作、查看分權

原版共同基線 v1.0.7 與查核時的原版 main（11444749）均只選取一位群組管理員，移交時先清除舊管理員標記，再指定接任者。原版每個專案本來就可設多位專案負責人（leader），兩者不是同一層權限。行內版 #22 將管理權拆為平台、工作區與專案；平台與工作區支援多位管理員，可以任免，而最後一位管理員受保護。RBAC（角色權限控管）亦分開判斷專案可見性、成員資格與角色；上層有效管理權可能具有隱含的專案管理權，但這不等於加入該專案，且有效權限取較高者。例：同一人可以管理 A 專案，但在 B 專案只有檢視權，或根本不可見。

https://github.com/alansid/aigile-oss/blob/11444749/src/core.js
https://github.com/alansid/aigile-oss/blob/1fced4e/src/core.js
https://github.com/cyljacky02/aigile-oss/pull/22
https://github.com/cyljacky02/aigile-oss/blob/07306350/src/access.js

來源：來源：原版 src/core.js（單一群組管理員、可有多位專案負責人）；行內版 PR #22、src/access.js。

## 04｜管理員可選擇三種建案政策

三個模式為只限管理員、成員須申請核准、成員可直接建立。須申請時核准與建立專案在同一交易，避免有核准結果卻沒專案；申請人成為初始專案管理員。原版的加入申請是能不能進既有專案，兩者不混淆。

https://github.com/cyljacky02/aigile-oss/pull/62
https://github.com/cyljacky02/aigile-oss/blob/07306350/src/project-creation-requests.js

來源：來源：PR #62（建案政策與申請）；PR #75（審核收件匣）。

## 05｜看板欄位與排卡方式，可依專案流程調整

排卡這裡指專案的狀態欄安排，不是主張行內版首創拖曳卡片或卡片看板。欄位命名例子是示意，非產品固定預設。#76 是專案可見性與狀態的範本，不是原版的卡片範本，也不等同原版後續獨立發展的自訂工作流程。

https://github.com/cyljacky02/aigile-oss/pull/2
https://github.com/cyljacky02/aigile-oss/pull/76

來源：來源：PR #2（自訂看板狀態）、PR #76（專案範本）。

## 06｜原版已有封存；行內版讓刪除後也能復原

共同基線和原版 main 都有可逆的專案封存／解除封存，以及永久刪除；行內版新增的是可復原刪除。專案先用「封存專案」留存歷史，再從封存狀態刪除。可從「已刪除的專案」復原到封存狀態；專屬 AI 在復原期暫停。聊天用「清空專案訊息」整批移除該專案群聊與附件，復原用「可復原的清空」，不涉及私訊、卡片、決策或跨專案訊息。單則訊息須為人類非唯讀且符合政策，AI 不可刪除；刪除占位保留引用。期限在刪除當下確定，既有備份不會因應用清理而同步抹除。650e568 手動進 main，GitHub PR #37 本身不是 merged。

https://github.com/alansid/aigile-oss/blob/11444749/src/core.js#L3031-L3155
https://github.com/cyljacky02/aigile-oss/blob/07306350/docs/flows.md#L54-L58
https://github.com/cyljacky02/aigile-oss/blob/07306350/docs/adr/0003-delete-with-recovery-window-and-audit-log.md
https://github.com/cyljacky02/aigile-oss/commit/650e56845eef02c6569f06d5028e7a4c9be6d546

來源：來源：原版 src/core.js；行內版 docs/flows.md、ADR 0003、合入 commit 650e568。

## 07｜敏感操作做完後，要能查到誰做了什麼

管理稽核由應用層追加，按權限查詢：記錄操作人、時間、範圍、對象、動作及適用的摘要數量，不複製訊息原文；沒有真的改動不寫。批次清空及復原有事件，永久清理不宣稱有獨立的批次清空事件。實際動作列在 AUDIT_ACTION；不是全站活動、合規認證或不可竄改紀錄。

https://github.com/cyljacky02/aigile-oss/blob/07306350/src/audit.js
https://github.com/cyljacky02/aigile-oss/commit/650e56845eef02c6569f06d5028e7a4c9be6d546

來源：來源：行內版 src/audit.js、合入 commit 650e568。

## 08｜Codex 接入後，派工仍可能漏掉或重送

B2 對照測到知會遮擋時舊版 delivered=false、修後 delivered=true；B3 對照由未 ACK 後無限靜默改為有限補查再標記待檢視；B8 用同一情境驗證送出次數從 2 次變 1 次。區分接收通知、回合受理與平台 ACK。連線心跳靜默亦加入逾時偵測與重連；身分未核對不接工，避免把任務交給錯的 Agent。不保證所有現場事故同一根因。

https://github.com/cyljacky02/aigile-oss/pull/209
https://github.com/cyljacky02/aigile-oss/issues/179
https://github.com/cyljacky02/aigile-oss/blob/07306350/docs/codex-reliability-report.md

來源：來源：PR #209、Issue #179、Codex 可靠性報告 B2／B3／B8。

## 09｜修掉重連時的多餘步驟，也能看出為何接不了工

L-FIX-01：遠端恢復不重複傳 CLI 不允許的覆寫；原執行端政策未被移除。L-FIX-02：啟動器已做完接入，重連不再提醒模型重跑接入設定。L-FIX-03：既有 MCP 工具是操作入口，不請模型自行讀憑證。單輪實測約從 123 秒降到 28–39 秒；降低憑證暴露，不代表每種任務都能加速。L-FIX-04：Doctor 不沿用舊狀態誤判，分清背景 Watcher、傳輸與前景可接工。20/20 × 2 是 Windows、Codex CLI 0.173.0、隔離的本機 SQLite，使用測試專用喚醒上限；macOS／Linux 實機與行內正式拓樸未驗證。

https://github.com/cyljacky02/aigile-oss/pull/209
https://github.com/cyljacky02/aigile-oss/blob/07306350/docs/codex-reliability-report.md#L85-L157

來源：來源：PR #209 與 Codex 可靠性報告 §3.3–3.4（本機實測，不是正式環境結果）。

## 10｜Codex 接得到工作，但受控命令仍要等人核准

不要把本機測試沒有額外接入核准，誤讀成行內任務可無人核准。近期值得同步：產品應能清楚呈現未接工、已接工但等待授權、接工後失聯等不同狀態。導入回顧到這裡；接下來先看維護負擔，再看哪些通用機制可交給現成工具。

來源：來源：行內導入回報；沒有逐次耗時數據，不外推至其他環境。

## 11｜前端變大，改功能也常得改底層機制

以 2026-12-04 稽核固定 SHA 為準，直接取三份 GitHub raw 檔案數換行（均以換行結尾，含空白與註解）。共同祖先 v1.0.7 為 10,731 行，行內版 12,533 行，增加 1,802 行、16.8%；該日原版 main 19,231 行。兩邊功能集合不同，沒有以行數直接比較品質或技術債。單檔容納的責任才是觀察重點：行內版 app.js 中可見 API 請求與取消、前端路由、彈窗管理、通知與分頁同步。原版低依賴、快速啟動的選擇符合當時目標；產品規模擴大後，我們要重新評估行內版哪些通用機制值得繼續自行維護。

https://github.com/alansid/aigile-oss/blob/1fced4e2/public/app.js
https://github.com/cyljacky02/aigile-oss/blob/07306350/public/app.js
https://github.com/alansid/aigile-oss/blob/11444749/public/app.js

來源：來源：三版固定 SHA 的 public/app.js 實際計數；行內版功能位置見講者備註。

## 12｜一個功能要跨三套 DB 驗證，測試本身也要維護

三套資料庫是既有的支援範圍,不是行內 fork 新增。沿用部分共用 migration SQL,也有個別引擎的轉譯與套用方式;不等於維護三套完全獨立的 SQL 檔。仍須對支援的引擎逐一確認 SQL、交易鎖定、升級與還原,尤其是版本或資料格式不相容時的退版;不能把套過新版 schema 的 DB 直接交給舊版,也不假設有通用 down migration。例如本次基準要退回 v1.2.0，須還原升級前備份，升級後寫入不會保留。#169 涉及 42 個變更檔與還原一致性，另有 #177 追蹤儲存生命週期。#213 分類是該 PR 的 11 筆修正提交,不是全庫比率、測試失敗率或工時占比,也不表示 8 筆都是 flaky tests。偶發案例另見 #208、#211;其中 Windows 登入憑證時序為測試案例,不是正式站事故。原本自研的 browser-kit 和 run-all 也需維護等待、隔離與執行流程;產品測試本身仍要保留。

https://github.com/cyljacky02/aigile-oss/pull/213
https://github.com/cyljacky02/aigile-oss/pull/169
https://github.com/cyljacky02/aigile-oss/issues/177
https://github.com/cyljacky02/aigile-oss/issues/208
https://github.com/cyljacky02/aigile-oss/issues/211
https://github.com/cyljacky02/aigile-oss/blob/07306350/docs/release-runbook.md

來源：來源：fork PR #213、#169、Issue #208／#211，以及升級與退版 runbook。

## 13｜我們在 app.js 裡手刻了半套前端框架

原版低依賴、快速啟動的取捨在當時合理。現在 app.js 一邊承載產品功能，一邊維護通用前端能力。建議用 React 作前端候選基礎，遇到實際需要再採用對應套件，不是一次全加，也不預設全面重寫。React 能隔離元件狀態，但仍需設計重置與資料界線；Radix 不會自動修復舊表單誤關新彈窗；TanStack Query 提供快取、查詢取消和分頁工具，但 SSE 如何觸發更新、何時局部更新及如何合併資料仍由我們決定。以 #213 的已讀復現、彈窗競態與載入更多作為同等行為的驗收案例。

https://github.com/cyljacky02/aigile-oss/blob/07306350/public/app.js
https://github.com/cyljacky02/aigile-oss/pull/213
https://react.dev/learn/preserving-and-resetting-state
https://reactrouter.com/start/declarative/routing
https://www.radix-ui.com/primitives/docs/components/dialog
https://tanstack.com/query/latest/docs/framework/react/overview

來源：來源：行內版 public/app.js、PR #213、各工具官方文件；方向提案，尚未導入。

## 14｜測試工具、HTTP 路由和遷移也不必自己寫

建議從反覆出問題的等待與隔離先試 Playwright；自動等待能處理元素可操作性，不保證後端資料已就緒，也不會消除所有 flaky tests。對非瀏覽器測試，Node Test Runner 可承擔測試發現、併發、逾時與報告；DB fixture 與跨平台 CI 設定仍需保留。Hono 可承擔通用路由與 middleware，不替換身份、權限、產品行為。DB 先確認行內是否可以 PostgreSQL 為唯一長期支援目標，再評估 Drizzle ORM／Kit；縮小 DB 範圍才會移除跨方言成本，ORM 不會自動消除差異，也不能替我們做資料回填、還原及退版演練。採用順序依減少的維護負擔決定，不把候選視為既定堆疊。

https://github.com/cyljacky02/aigile-oss/blob/07306350/scripts/browser-kit.js
https://github.com/cyljacky02/aigile-oss/blob/07306350/scripts/run-all.js
https://github.com/cyljacky02/aigile-oss/blob/07306350/src/core.js
https://github.com/cyljacky02/aigile-oss/tree/07306350/migrations
https://playwright.dev/docs/actionability
https://playwright.dev/docs/browser-contexts
https://nodejs.org/api/test.html
https://hono.dev/docs/api/routing
https://orm.drizzle.team/docs/migrations

來源：來源：行內版 browser-kit.js、run-all.js、core.js、migrations 與各工具官方文件。
