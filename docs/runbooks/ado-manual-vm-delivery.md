# 先驗 VM，再從 ADO 手動交付 GitLab 檔案

先完成一台 SIT VM 的 Smoke，再設定取碼。兩支 Pipeline 都由 ADO **Run pipeline** 啟動。這條路徑不需要 GitLab Webhook、ADO 排程用 PAT 或 GitLab Runner。既有 webhook 若仍指向舊流程，新增這兩支 Pipeline 不會停掉舊流程。

## 1　依機房配置 Environment

同一 ADO Project 內，若各機房分別維護、核准或查閱部署紀錄，建議以環境加機房命名。先建實際有 VM 的組合即可。

| 階段 | DC1 | DC2 | DC3 |
|---|---|---|---|
| SIT | `SIT-DC1` | `SIT-DC2` | `SIT-DC3` |
| UAT | `UAT-DC1` | `UAT-DC2` | `UAT-DC3` |
| Production | `PROD-DC1` | `PROD-DC2` | `PROD-DC3` |

- 每台目標 VM 通常只安裝一個 Environment Agent，註冊到所屬 Project 和 Environment。例 `SIT-DC1` 下放 `S1-WEB01` 和 `S1-APP01`，tags 分別標 `web`、`app`。同一 Agent 可供 Smoke 與交付共用。跨 Project 或 Environment 註冊同一台主機時，每個註冊使用獨立的 Agent 實例、名稱、服務、安裝及工作目錄。
- 各 DC 若共用核准人、權限與維護時段，可只建 `SIT`、`UAT`、`PROD`，用 `dc1` 等 tags 分組。此時同步調整入口 YAML 的 `environmentName.values` 和 `default`。Smoke 與手動檔案交付都可用 `依標籤篩選` 指定同一機房的 VM。Tags 用於篩選，權限與核准要在 Environment 設定。
- 取碼 Agent 註冊在 Agent pool，能連 GitLab 和 ADO 即可供多個授權專案使用。各 DC 的部署 Agent 從 ADO 下載套件，無須直連 GitLab。正式環境建議在每個 `PROD-*` 設 **Approvals and checks**，限制 Pipeline permissions、可排入 Run 的人員及可執行的 YAML 分支。Smoke 也受相同環境檢查約束。

## 2　第一台 VM 驗收

1. 依[快速指南 B、C、D](gitlab-ado-project-vm-quickstart.md)建立 `azagent-smoke-test`、註冊 VM 並手動執行。此時可跳過快速指南 A。
2. 選 `指定單台 VM`，填 `SIT-DC1`、`S1-APP01`、`D:\AzAgentSmoke`，VM 標籤保留 `-`。服務帳號需能在該目錄讀寫、執行及刪除測試 BAT。PowerShell task 執行 `hostname.exe`、`whoami.exe`、固定內容的短暫 BAT，並將結果寫入 TXT 再讀回。沒有開放輸入任意命令或執行 GitLab 內的腳本。
3. 在 Run 確認 **Succeeded**、`SMOKE PASS`，從 **Artifacts → `smoke-<主機名>-<Agent ID>-<Job Attempt>`** 下載 TXT。核對 `Batch=BAT_OK`、`Host`、`Agent`、`Account`、`Run` 和 VM 上同一份檔案。若企業政策禁止 BAT，保留失敗紀錄並向管理者確認允許的測試方式。

### 同一個 Environment 有 7 台 VM 時

第一台通過後，回 **Run pipeline** 選 `環境內全部 VM`，把 VM 資源名稱和 VM 標籤都設回 `-`。確認 Resources 名單後選 `7` 或 `100%`，讓所有可用的目標同時執行。選 `3` 最多三台一批，選 `1` 逐台跑。`7` 只限制同時執行數量，若環境內有第 8 台，它也在測試範圍內。只想驗收新增的 7 台時，請先為它們加上相同的專用 Tag，再選 `依標籤篩選`。不同 Environment 請分開跑。

驗收時對照 Resources 名單、Jobs 狀態與每台的 TXT。批次失敗可能讓後續主機尚未執行。Retry stage 會重跑整個選取範圍，單台補測請用新 Run 選 `指定單台 VM`。詳見[驗收參數和排查](gitlab-ado-project-vm-quickstart.md)。

## 3　建立手動交付 Pipeline

在[取碼指南步驟 1、2、4](gitlab-ado-from-scratch.md)確認 GitLab `read_repository` Deploy Token、取碼 Agent 和 ADO Library 的 `GITLAB_GIT_USERNAME`、secret `GITLAB_GIT_TOKEN`。已有 Variable Group 可直接沿用。手動交付內含取碼工作，可直接建以下 Pipeline。

使用[雙 Server 發行工具](ado-shared-cicd.md)時，請直接使用產生的 `/pipelines/<應用程式>/file-delivery.yml`。選擇環境後，SIT 使用專案設定的 `master` 或 `main`，UAT 使用 `pre-production`，正式環境使用 `production`。可跳過以下手動複製與編輯入口的步驟，表格中的 GitLab 來源分支欄位只適用於獨立入口。

從 [ado 目錄](../../cicd/gitlab-ado/ado/) 複製以下六個檔案至受控的 Azure Repos 根目錄，保留相對路徑。原有其他流程若共用腳本，先在測試分支驗證。

```text
azure-pipelines-manual-file-delivery.yml
 templates/manual-file-delivery.yml
 templates/select-checkout-git.yml
 scripts/Get-GitLabSource.ps1
 scripts/New-GitLabSourcePackage.ps1
 scripts/Copy-GitLabSourcePackage.ps1
```

1. 編輯[專案入口 YAML](../../cicd/gitlab-ado/ado/azure-pipelines-manual-file-delivery.yml) 最下方的 `repositoryUrl`（GitLab clone URL）、`variableGroup`、`poolName`、`agentName`。若使用 HTTP，在同一層 `parameters` 加入 `allowInsecureHttp: true`。使用發行工具時，請依[雙 Server 指南](ado-shared-cicd.md)在各 Repo 設定 HTTP 選項並確認傳輸風險。保留 `sourceRef` 的參數引用，執行時可輸入 GitLab 分支短名。設定 `destination` 和 `environmentName` 的 `values` 及 `default` 為現場允許的目錄與環境。可使用多份入口對應不同 repo，共用同一份 [Stage Template](../../cicd/gitlab-ado/ado/templates/manual-file-delivery.yml) 及腳本。
2. ADO → Pipelines → New pipeline → Azure Repos Git → Existing Azure Pipelines YAML file，選入口 YAML，Save 為 `Manual-File-Delivery`。在 Library → 對應 Variable Group → Pipeline permissions 加入這支 Pipeline。授權取碼 pool、目標 Environment 和 Azure Repos checkout。若目標機無另外安裝 Git，確認 Agent 內附 Git 可供 `checkout: self` 使用。
3. 按 **Run pipeline**，選 Azure Repos 的受控分支，再填以下欄位。首次選 SIT 和一個容易核對的小檔案。

| 參數 | 首次驗收單檔 | 依標籤交付整個目錄 |
|---|---|---|
| GitLab 來源分支 `gitlabBranch` | `production`（預設） | `release/v1` |
| GitLab 版本 `gitlabCommitSha` | `LATEST`（預設） | `LATEST` 或該分支上的完整 40 碼 SHA |
| GitLab 檔案或目錄 `sourcePath` | `release/docs/readme.txt` | `release/docs` |
| 交付環境與機房 `environmentName` | `SIT-DC1` | `SIT-DC1` |
| 交付範圍 `targetMode` | `指定單台 VM` | `依標籤篩選` |
| VM 資源名稱 `vmName` | `S1-APP01` | `-` |
| VM 標籤 `tags` | `-` | `web,iis`（須同時具備兩個標籤） |
| 同時交付上限 `maxParallel` | `1` | `3` |
| VM 目的目錄 `destination` | `D:\Delivery` | `D:\Delivery` |
| 解壓縮 `extract` | 不勾選 | 勾選 |

使用獨立入口時，GitLab 分支填短名，省略 `refs/heads/`。`LATEST` 以打包階段實際抓到的分支最新提交為準，所有 VM 共用該版本。GitLab 來源分支、Azure Repos 的 YAML 分支和交付環境可分別選擇。使用 `production` 時仍須核對目標環境，預設為 `SIT-DC1`。

若要一次交付給同一環境的 7 台 VM，請先核對 Resources 名單。選 `環境內全部 VM`，VM 資源名稱和 VM 標籤都保留 `-`。同時交付上限可選 `1`、`2`、`3`、`5`、`7` 或 `100%`。上限只控制每批數量，環境內若有第 8 台也會收到。只送指定 7 台請用專屬標籤。每台 VM 的服務帳號都需要目的目錄的寫入權限。

**「GitLab 檔案或目錄」預設為半形句點 `.`，代表整個 Repo。** 若只要交付單一檔案或目錄，請將 `.` 改成對應的相對路徑。ZIP 會保留該版本所有 Git 追蹤的一般檔案及原有目錄結構，不含 `.git` 和歷史紀錄。聯合交付時只會打包勾選的 Repo。若使用舊版腳本，請先更新 Azure Repos 裡的 `scripts/New-GitLabSourcePackage.ps1` 和 `scripts/Copy-GitLabSourcePackage.ps1`。

### 簽出 CICD-Automation 時出現 gitVersion 為空

若「從指定版本建立一份 ZIP」在 `git version` 後顯示 `error launching git`，請先查看 Build Agent。此時尚未執行 GitLab 取碼。更新 Azure Repos 的 `templates/select-checkout-git.yml` 以及使用中的 `templates/manual-file-delivery.yml` 或 `templates/system-delivery.yml`，從更新後的分支開新 Run。

「簽出 Azure Repos 前檢查並選擇 Git」依序測試 Program Files、Agent 服務帳號的 PATH 和 Agent 內附 Git。確認 `Selected checkout Git` 路徑與版本。若顯示 `No working Git for Windows 2.31+`，請在該 Build Agent 主機修復內附 Git 或安裝 Git for Windows 2.31 以上，確認服務帳號可以執行。若變更系統 PATH，重啟對應的 Agent 服務再開新 Run。

## 4　核對結果與重跑

- **Package** 在取碼 Agent 抓取指定分支、驗證 SHA 並 checkout。`sourcePath` 限制 ZIP 內容，取碼仍會下載該分支歷史。使用 repo 相對路徑、大小寫相符、斜線 `/`、結尾不加 `/`。資料夾會保留本身名稱及其下所有 Git 追蹤的普通檔案與子目錄。找不到檔案、遇到 symlink、submodule 或 LFS pointer 時會失敗。
- **Run → Artifacts → selected-files** 應有一份 ZIP、`source-package.json` 和 `source-provenance.json`。核對 `selectedPath`、`fileCount`、SHA、Run ID 和 `zipSha256`。單檔範例 ZIP 內只有 `readme.txt`。
- **Deliver** 在指定 VM checkout ADO 腳本，下載同一 Run 的 Artifact，驗證來源、路徑、大小與 SHA-256。`extract=false` 在目的目錄留下 `Delivery-<RunID>-<SHA>.zip`。`extract=true` 只在目的目錄產生 `Delivery-<RunID>\docs\...`，包含 `docs\readme.txt`，保留 ZIP 在 ADO。不會啟動應用程式或執行交付的檔案。
- 每次 Run 只打包一次，所有目標 VM 下載同一份 ZIP。批次失敗可能使後續 VM 尚未執行。請對照 Jobs 逐台確認結果。Retry stage 會再次對原範圍派送，內容相同的 ZIP 可重用，既有解壓目錄會阻止覆寫。只補送一台時請開新 Run，沿用相同分支和來源路徑，將前一次 `source-provenance.json` 的 `gitlabCommitSha` 填入 GitLab 版本，選 `指定單台 VM`。若保留 `LATEST`，新 Run 可能取得較新的提交。新 Run 會重新打包並取得新 ID。
