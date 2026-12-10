# Aigile 平台階段性回顧｜講者備註

資料基準：2026-12-10｜上游 alansid/aigile-oss v2.0.7 (17dd66c)；行內凍版 cyljacky02/aigile-oss v1.3.0-rc.4 (0730635)；協作分支 cyljacky02/aigile-oss-alansid。

## 01｜Aigile 平台階段性回顧

這份報告整理 Aigile 平台從行內測試落地、企業功能擴充到近期與上游同步後的最新進展，以及下一階段的平台與維運方向。

前一次 2026-12-04 的報告聚焦於和原版 maintainer（Alan）對齊 AD／RBAC、專案治理、Codex 修正與架構重整建議；本次階段性回顧則向上同步：
1. 三個 GitHub Repository 的最新分工與整合現況；
2. 行內測試環境落地 POC（開發面四人多 AI 實測＋維運面看板應用＋與專案開發部對齊）；
3. 我們補齊的企業功能與底層修正，已查核確認多數順利回流上游 v2.0.x；
4. 後續方向涵蓋治理與擴散（雙向迭代與部門獨立工作區）、平台架構（React 重構切版與單一 DB 收斂）以及維運應用（看板追蹤與 123 客訴自動開卡）。

來源：資料基準：2026-12-10 GitHub 三庫現況核對與行內 POC 實測紀錄。

## 02｜三庫分工明確：行內版已凍版，改由新分支回饋上游

這頁先釐清三個 Repo 的關係，避免團隊或跨部門混淆目前跑的版本與未來開發路線：

1. 主 Upstream Repo（https://github.com/alansid/aigile-oss）：由 Alan 主責，目前最新為 v2.0.7（commit 17dd66c，2026-12-10）。經查核 migrations 031–045 與 src/ 程式碼，12/04 同步討論後，我們在 Private Fork 開發的 AD、RBAC/多管理員、建案政策、自訂看板與專案範本、多工作區與准入、稽核軌跡、清除復原及 Codex 可靠性修正皆已納入主線；同時主線也已完成 React 重寫（v2.0.0–v2.0.7）並於 v2.0.3 移除舊版 Vanilla JS UI。
2. 行內 Private Fork（https://github.com/cyljacky02/aigile-oss）：從 v1.0.7 拆出，目前最新 Release 為 v1.3.0-rc.4（main 停在 12/04 commit 0730635），現正運行於行內測試機做 POC，已先凍版不再另開功能。
3. 新協作 Fork（https://github.com/cyljacky02/aigile-oss-alansid）：Fork 自最新 upstream，採取 sync upstream + fix / build on top + 回開 PR 模式。目前已對上游送出 PR #1（已關閉整併）與 PR #2（開啟中，修補 v2.0.7 的 12 處 React API 對應、卡片快取與私訊預覽競態並補上 E2E 測試）。

來源：核對基準（2026-12-10）：alansid/aigile-oss@17dd66c、cyljacky02/aigile-oss@0730635、上游 PR #2。

## 03｜行內測試環境已落地，同步展開開發與維運雙軌 POC

說明目前落地環境與驗證範圍：
- 環境規格：部署於行內測試環境的一台 Windows Server，直接使用 Node.js（npm start）搭配內建 SQLite 完成輕量級 POC 部署，跑的是我們 Private Fork 最新凍版釋出（v1.3.0-rc.4）。
- 部門內 POC 分成兩個面向：
  1. 開發面：找部門內 4 位同仁扮演不同角色，搭配各自 AI 跑完一個小功能開發閉環（下一頁細講並展示截圖）。
  2. 維運面：因為維運是我們部門的主要職責，開始引導同仁在日常專案追蹤上把 Aigile 當作 Trello / Jira 看板使用。
- 跨部門交流：已找專案開發部同步目前落地進度，討論系統架構與標準化規範，向架構師請教後續正式落地的建議；也請專案開發部的同仁申請帳號、拿小專案實際試用並回饋意見，後續會持續推廣與追蹤使用狀況。

來源：來源：行內測試環境部署現況與專案開發部跨部門討論紀錄。

## 04｜四人分角搭配多 AI 跑通小功能開發與自動驗測閉環

這頁專門用來展示開發面 POC 的實際成果，右側兩個虛線框皆為原生可編輯預留區，簡報前可直接貼入實際截圖或照片：
- 實驗設計：邀請部門內 4 位同仁擔任不同角色，嘗試在 Aigile 上以「登入頁面優化」這個小任務，體驗多人多 AI 協作開發流程。
- 亮點過程：功能開發完成後，交給 UX Agent 進行驗測；驗測過程中 UX Agent 主動發現行動端（Mobile）的 UI 提示異常，並主動呼叫 PG Agent 進行修復，最後順利完成這張登入頁面優化 TASK。
- 講解時可搭配右側放置的成品畫面截圖與平台協作對話截圖，讓聽眾直觀感受到多 AI 角色自動交接的效果。

來源：來源：部門內 4 人多 AI 開發面 POC 實測紀錄（登入頁面優化 TASK）；右側預留實機截圖。

## 05｜補齊六大企業導入功能，多數已整合回主 Upstream Repo

這頁回應「功能加了哪些（功能面）」並向主管確認回流查核結果：
我們在行內落地過程中，針對企業治理需求陸續補齊了六大面向的功能：
1. 串接 AD（上游已有 migrations/041_directory_identities.sql、035_device_reauth.sql、src/directory-auth.js / config / ldaps）
2. RBAC 與多管理員（上游已有 migrations/032_members_access.sql、v2.0.2/v2.0.7 多位管理員支援）
3. 不同建專案方式（上游已有 migrations/039_project_creation_requests.sql、src/approvals.js、src/project-approval-rules.js）
4. 自訂看板與範本（上游已有 migrations/031_project_statuses.sql、033_access_defaults_and_templates.sql、src/project-board.js、src/project-templates.js）
5. 多工作區（上游已有 migrations/043–044 workspace attachments/admission、src/workspace-*.js、web 工作區管理頁）
6. 更多稽核軌跡與可復原刪除（上游已有 migrations/034_audit_log.sql、036–038、045 recovery/purge、web admin-audit-system）

結論：上週與 Alan 討論後，Private Fork 的主要功能確實皆已整合進主 upstream repo！

來源：核對來源：alansid/aigile-oss migrations/031–045、src/directory-*、src/approvals.js、src/recovery.js。

## 06｜底層同步強化 AI 派工可靠性、資料保護與新版 API 對應

這頁補充「底層加了哪些」：
1. Codex CLI 派工與診斷：修正先前導入時遇到的知會遮擋漏派工、斷線重複執行、重連多餘核准提示，以及 Doctor 假在線誤判；相關修正與實測報告已進入上游。
2. 還原保護與企業目錄連線：補強 PostgreSQL／SQLite 備份還原的寫入鎖定與文件一致性（src/restore-write-guard.js、src/restore-doc-storage.js），並提供 LDAPS／DNS 連線與 ad:check 診斷指令。
3. 新版 React API 契約驗證：上游剛從 Vanilla JS 全面改寫為 React（v2.0.0–v2.0.7），我們透過新協作分支 cyljacky02/aigile-oss-alansid 即時協助驗測，已提 PR #2 修補 12 處呼叫路由／欄位不符、卡片局部快取覆蓋與私訊合併列競態，並補上 12 個 Playwright E2E 測試案例。

來源：核對來源：alansid/aigile-oss src/restore-*.js、docs/codex-*、PR #2；cyljacky02/aigile-oss PR #209／#203／#169。

## 07｜切版後建立雙向迭代，邁向「一部門一工作區」自治

這頁說明切出行內版之後的運作模式與組織擴散藍圖：
- 維護運作模式（左）：切出行內版後，由我們團隊負責後續開發與維護——包含回應同仁的新功能需求、修補行內 Bug，同時也會持續關注 Alan 主 Repo 的新功能並評估引入，形成良性雙向迭代。
- 多工作區落地發展（右）：隨著更多部門加入，未來規劃發展成「每個部門一個獨立工作區」，並指派對應的「工作區管理員」，由各部門自行管理所屬專案、成員名單與存取權限，資料與看板彼此隔離，平台維運團隊則專注共用底座與 AD／安全維護。

來源：來源：行內平台後續演進規劃；多工作區與權限隔離能力已於上游主線具備基礎。

## 08｜導入 React 架構重構並收斂單一 DB，降低長期維護成本

這頁說明平台技術面為什麼現在暫不急著切行內版，以及接下來的兩個關鍵架構決策：
1. 前端與專案架構重構：我們先前提出平台功能越來越多，原生 Vanilla JS 維護困難；與 Alan 討論後，Alan 已主導轉往 React 框架並進行專案架構重構（目前已發布 v2.0.0–v2.0.7，實際採用了 React 19、React Router、Radix UI、TanStack Query 與 Playwright E2E，並移除舊版前端）。目前仍在快速收斂與除錯階段。
2. DB 收斂與切版策略：上游為了開源通用性同時支援 SQLite、PostgreSQL 與 Cloudflare D1，但對行內來說維護多套 DB 相容性負擔太重。等行內正式環境確認 DB 選型後，我們切出的行內版會果斷砍掉其他 DB 支援；時機點則定在 Alan 這邊 React 轉型差不多完成並穩定之後，再切出一版行內版由我們主導後續開發與維護。

來源：核對來源：alansid/aigile-oss package.json（v2.0.7）、docs/presentations/aigile-oss-adoption 維護分析。

## 09｜本部聚焦維運應用：日常看板管理並嘗試 123 客訴自動開卡

這頁聚焦本部門未來最核心的應用價值——維運面：
1. 日常看板：我們部門負責的主要是維運工作，因此日常專案追蹤與任務分工，會引導同仁將 Aigile 當作 Trello 或 Jira 看板使用。
2. 123 服務部客訴／問題信件自動化（嘗試導入中）：目前正在評估與嘗試串接從 123 服務部寄來的客訴／問題信件，串起五個自動化環節——收信 → 自動開卡 → 案件分類 → 通知對應系統負責人 → 看板追蹤結案，藉此改善部門內日常維運作業效率與案件追蹤完整度。

來源：來源：本部門維運面應用規劃（123 服務部信件整合為嘗試導入中的規劃方向）。

## 10｜四階段演進路徑：從測試機 POC 邁向部門自治維運平台

最後用四階段路徑作收尾，呼應整體導入脈絡：
- 01 已完成：行內測試機（Windows Server + Node.js + SQLite）已部署 Private Fork v1.3.0-rc.4，完成 4 人多 AI 開發與 UX/PG 自動驗測修復閉環，且 AD／RBAC／建案／自訂看板／多工作區／稽核復原等主要功能皆已回流上游主線。
- 02 進行中：持續追蹤專案開發部的架構建議與小專案試用回饋，並透過新協作分支以 PR 模式協助穩固上游 React 新架構。
- 03 近期規劃：確定行內正式 DB 選型以裁減多 DB 負擔，待 Alan 端 React 轉型趨穩後切出行內版，建立承接需求與吸納上游的雙向迭代維護機制。
- 04 中長期願景：建構一部門一工作區的分權自治運作，並將 123 客訴／問題信件自動開卡、分類與通知系統負責人落實到部門日常維運中。

來源：來源：2026-12-10 階段性盤點整理；第 03–04 階段時程依架構評估與上游進度滾動確認。
