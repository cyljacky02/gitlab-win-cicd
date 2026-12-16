# 多專案快速設定與驗收｜GitLab、Azure DevOps Server Express、Windows VM

新專案跑 A、B，再逐台跑 C、D。既有專案加機器直接從 C 開始。只驗收已安裝的 azagent，跳到 D。VM 驗收可獨立進行，無需等 GitLab 串接完成。

| 工作 | 做幾次 | 通過證據 |
|---|---|---|
| A 雙向串接 | 每組 GitLab repo／來源分支與 ADO 取碼 pipeline | 真 push 的 run ID 和完整 SHA 對得上 |
| B 建立 Smoke Pipeline | 每個 ADO Project 一支，可跨該專案已授權的 Environment 使用 | Run pipeline 可填環境、VM、D 槽路徑 |
| C 註冊 azagent | 每個 Project／Environment／VM 組合 | 指定環境的 Resources 顯示 Online |
| D 驗收 VM | 每次安裝或重裝後 | 指定 VM 的主機、帳號正確，D 槽檔案讀回成功 |

開工前先複製文末兩張表到工單，填入預期的專案、環境、主機和帳號。請勿填入 PAT、Token、Authorization 值或註冊腳本。

## A　每個 GitLab 專案接上 ADO

以下沿用 [從零設定指南](gitlab-ado-from-scratch.md) 的步驟編號。已有 GitLab repo、ADO Project、Azure Repos 和可用的取碼 Agent 可直接沿用。先確認 GitLab Server 能連 ADO，取碼 Agent 能連 ADO 與 GitLab 並能使用 Git 2.31 以上（可用 Windows Agent 內附版本）。初次架站見[離線安裝指南](ado-server-express-offline-install.md)。

- [ ] **記下兩個分支**。GitLab 的來源分支決定讀哪份程式碼。Azure Repos 的分支決定執行哪份 YAML。複製 GitLab HTTPS clone URL、來源分支最新完整 SHA 和 ADO collection URL，保留 port 與 `/tfs` 等路徑。
- [ ] **準備取碼**（步驟 1–4）。GitLab → Settings → Repository → Deploy tokens 建立 `read_repository` 憑證。ADO → Pipelines → Library 建 variable group，填 `GITLAB_GIT_USERNAME` 與設為 secret 的 `GITLAB_GIT_TOKEN`。同一 ADO Project 接多個 repo 時，分開命名，例如 `orders-source-readonly`，同步修改 YAML 的 `group`，只授權對應取碼 pipeline。
- [ ] **放入 Azure Repos**。將[取碼 YAML](../../cicd/gitlab-ado/ado/azure-pipelines-gitlab-source.yml) 和 [Get-GitLabSource.ps1](../../cicd/gitlab-ado/ado/scripts/Get-GitLabSource.ps1) 分別放到 `/azure-pipelines.yml` 和 `/scripts/Get-GitLabSource.ps1`。如已有同名 YAML，另取檔名並在建 pipeline 時選它。依步驟 3 替換範例的 `pool.name`、`Agent.Name`、`SOURCE_REPOSITORY_URL`、`SOURCE_REF`（如 `refs/heads/main`）。使用 Agent 內附 Git 時省略 `System.PreferGitFromPath`。這裡選的是取碼 Agent。
- [ ] **先測 ADO → GitLab**（步驟 4–5）。Pipelines → New pipeline → Azure Repos Git → 選 repo → Existing Azure Pipelines YAML file → 選分支與取碼 YAML → Save。記下 `definitionId`。手動 Run，`gitlabCommitSha` 填來源分支完整 40 碼 SHA。確認 Succeeded，`source-provenance` 裡的 `gitlabCommitSha` 相符。
- [ ] **再接 GitLab → ADO**（[步驟 6–7，含完整 header 設定與 JSON 範本](gitlab-ado-from-scratch.md#6-建立-gitlab-用來觸發-ado-的-pat)）。給 webhook 身分對該取碼 pipeline 的 Queue builds 權限，使用 Build (Read & execute) PAT。GitLab → Settings → Webhooks 設 Push events、來源分支短名、Authorization 和 Custom webhook template。`self.refName` 填 ADO 完整分支 ref，`gitlabCommitSha` 傳 `{{checkout_sha}}`。URL 指向**取碼 pipeline**，不要指到 VM Smoke。改 URL 後重新確認 Custom headers。

```text
<collection URL>/<ADO project URL segment>/_apis/pipelines/<definitionId>/runs?api-version=7.0
```

- [ ] **驗收真 push**。依專案流程送一筆允許的變更或合併 MR。GitLab → Webhooks → Recent events 找到該 push，回應 `id` 應等於 ADO 新 run 的 ID。確認該 run Succeeded，log 的 `Checked out exact GitLab commit` 與該次 push 的完整 SHA 一致。記錄自動 run 連結，避免誤用上一步的手動 run。

## B　每個 ADO Project 建一次 VM Smoke Pipeline

1. 將 [azure-pipelines-azagent-smoke.yml](../../cicd/gitlab-ado/ado/azure-pipelines-azagent-smoke.yml) 放進該專案受控的 Azure Repos 分支，例如 `/azure-pipelines-azagent-smoke.yml`。不需要額外腳本或 GitLab variable group。
2. **Pipelines → New pipeline → Azure Repos Git → 選 repo → Existing Azure Pipelines YAML file**。選剛存的分支和 YAML，從 Run 旁下拉選 **Save**，命名 `azagent-smoke-test`。限制可改 YAML、排程執行及使用目標環境的人員。
3. 開 **Run pipeline**，確認有 D 節的六個欄位。等目標 VM Online 再送出。

## C　到每台 Windows VM 註冊 azagent

- [ ] **確認目標**。在 VM 開系統管理員 Windows PowerShell，執行下列指令。核對主機名、D 槽和現有 Agent 安裝目錄。確認 VM 可連到 ADO collection 且信任其憑證。預先安排 Windows 服務帳號對測試目錄的建立、寫入與讀取權限，或預建該目錄再授權。

```powershell
hostname.exe
Test-Path -LiteralPath 'D:\' -PathType Container
Get-CimInstance -ClassName Win32_Service -Filter "Name LIKE 'vstsagent.%'" |
    Select-Object Name, State, StartName, PathName
```

- [ ] **選對專案和環境**。ADO → 核對 collection 和 Project → **Pipelines → Environments**。新環境選 **New environment → 填名稱 → Virtual machines → Next**。已有環境選該環境 → **Resources → Add resource → Virtual machines**。若該 VM 已註冊且 Online，直接跑 D。這裡使用 Environment 的註冊頁，Agent pools 的 New agent 用於 A 節取碼。
- [ ] **取得腳本**。選 **Windows**，複製 PowerShell 註冊腳本。核對腳本指向的 Server、Project 和 Environment。腳本含短效 PAT，Microsoft 文件列出有效期為 3 小時。過期回原環境重新複製，切換專案或環境也要重新取得。
- [ ] **安裝**。在目標 VM 的系統管理員 Windows PowerShell 執行剛複製的腳本，依提示使用 Windows 服務模式與預定服務帳號。若同機已有其他 Agent，新實例使用獨立安裝目錄、工作目錄與唯一 Agent 名稱，保留原服務。記下實際安裝目錄。D 槽限制適用於 smoke 測試檔，安裝位置以註冊腳本為準。
- [ ] **確認歸屬**。重跑上方服務查詢，核對新服務為 `Running`、`StartName` 及 `PathName` 正確。回原 Project → Environment → **Resources**，確認 VM Online，複製畫面上的 **resource name**。自訂名稱時可能與 `hostname` 不同。

## D　單台或多台 VM 執行 Smoke Run

ADO → **Pipelines → azagent-smoke-test → Run pipeline**，選 B 節存放 YAML 的分支。第一次建議先跑單台，再依下表調整範圍。

| 畫面欄位 | 範例 | 從哪裡取得 |
|---|---|---|
| Environment name | `test-deploy-agent` | 目前 Project 的 Environment 名稱 |
| Target mode | `SingleVM` | 單台 `SingleVM`、整個環境 `AllVMs` 或依標籤 `ByTags` |
| VM resource name | `SECSVR4-80` | `SingleVM` 填 Resources 的單一 VM 名稱，其餘模式填 `-` |
| VM tags | `-` | `ByTags` 填 `web` 或 `web,iis`，多個標籤須全部符合。其他模式填 `-` |
| Maximum parallel VMs | `3` | `1` 逐台執行，也可選 `2`、`3`、`5`、`7` 或 `100%`。單台模式只會派一台 |
| Local smoke test directory on D: | `D:\AzAgentSmoke` | 預設值，或已授權的 D 槽測試目錄 |

- [ ] 送出前再對照工單的 Project、Environment、VM。首次出現 **Waiting → Permit** 時核對資源後授權這支 pipeline。環境有 Approvals and checks 時依既有流程核准。
- [ ] 開啟 `Check Windows identity and verify file contents` log。`Host` 對照 VM 的 `hostname`，`Account` 對照服務身分，`Agent` 對照註冊名稱。這三項需人工核對，跑錯機器也可能顯示綠燈。
- [ ] 確認 run **Succeeded** 且有 `SMOKE PASS - verified`。複製該行完整路徑，在 VM 執行下列指令，核對 `Run` 與本次 ADO run ID。每次會保留一份 `smoke-<RunID>-<GUID>.txt`，可依現場保留政策清理。

```powershell
$smokeFile = Read-Host 'Paste the full verified file path'
Get-Content -LiteralPath $smokeFile
```

- [ ] 從 **Artifacts** 逐台下載 `smoke-<主機名>-<Agent ID>-<Job Attempt>`，確認 `Batch=BAT_OK`、`Resource`、`Run` 與目標相符。對照 Resources 清單逐台記錄成功、失敗或未執行，失敗的探測可能沒有 TXT。批次中斷後可用 `SingleVM` 補測。這次驗收涵蓋指令執行和指定目錄讀寫。需要驗證實際套件交付時，另跑 [ZIP 交付](gitlab-ado-file-delivery.md) 或[帶核准的交付](gitlab-ado-approval-delivery.md)。

## 快速排查

| 卡在哪裡 | 優先檢查 |
|---|---|
| 手動取碼失敗 | 取碼 pool、Agent demand、Git PATH、variable group 權限、Deploy Token 到期日、來源 URL 和 ref |
| 手動成功，push 沒有新 run | GitLab Recent events、分支過濾、collection／Project／definitionId、改 URL 後的 header。詳見[取碼排錯表](gitlab-ado-from-scratch.md#從哪個畫面查錯) |
| 註冊失敗或離線 | 檢查部署集區與專案註冊權限、腳本時效、VM 到 ADO 的連線與 CA、新服務狀態及該實例的 `_diag` |
| 找不到 VM 或一直 Waiting | 比對目前 Project、Environment、resource name、Online 狀態、Pipeline permissions 和核准進度 |
| D 槽不存在或 Access denied | 確認 VM 有本機 D 槽。依 log 的 `Account` 核對目錄權限，互動登入者可能使用不同帳號 |
| 裝錯專案或環境 | 停止驗收。核對服務 `PathName`，確認該實例無工作執行後，在該實例安裝目錄用系統管理員 PowerShell 執行 `.\config.cmd remove`，再從正確環境重做 C、D。保留同機其他實例 |

[Microsoft 官方 Windows VM 註冊、權限與移除說明](https://learn.microsoft.com/en-us/azure/devops/pipelines/process/environments-virtual-machines?view=azure-devops-server&tabs=windows)

## 驗收紀錄範本

每個來源與 pipeline 的對應關係填一列。狀態可填待辦、通過或卡關原因。

| GitLab repo／分支 | ADO collection／Project／YAML 分支 | definitionId | 手動 run | push SHA | webhook 回應 id／自動 run 連結 | 日期／驗收人／狀態 |
|---|---|---|---|---|---|---|
| | | | | | | |

同一台 VM 加入不同環境時分列記錄。

| ADO collection／Project | Environment | VM resource | 預期 Host／Account | 安裝目錄 | Online | 實測 Host／Account | Smoke run 連結／D 槽檔案 | 日期／驗收人／狀態 |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |
