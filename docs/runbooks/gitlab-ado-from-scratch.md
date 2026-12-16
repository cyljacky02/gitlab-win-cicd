# 從零設定 GitLab → Azure DevOps Server 自動取碼

完成後，在 GitLab 私有 repo 的 `main` 提交一筆變更，GitLab 就會呼叫 Azure DevOps（ADO）的 Runs API，由 Windows Agent 拉取這次 push 的完整 commit SHA。這份指南的驗收停在取碼與 `source-provenance` 紀錄，不需要 GitLab Runner、VM2、編譯或部署。

```text
GitLab Server ── Push webhook ──→ ADO Server Runs API
Windows Agent ── 唯讀 Git fetch ──→ GitLab 私有 repo
```

範例名稱可原樣使用。所有 `.example` 網址請換成你的新環境網址。

| 項目 | 範例 |
|---|---|
| GitLab 專案／來源分支 | `ado-source-demo`／`main` |
| GitLab HTTPS clone URL | `https://gitlab.example/my-group/ado-source-demo.git` |
| ADO collection URL | `https://ado.example/DefaultCollection` |
| ADO 專案／Azure Repos repo | `GitLabIntegration`／`GitLabIntegration` |
| ADO YAML 分支／路徑 | `main`／`/azure-pipelines.yml` |
| Agent pool／Windows Agent 名稱 | `Default`／`gitlab-fetch-win01` |
| ADO pipeline／variable group | `GitLab-Source-Read`／`gitlab-source-readonly` |

GitLab 和 ADO 各有自己的 `main`。GitLab 的分支決定**讀哪個應用來源**，ADO 的分支決定**執行哪份 YAML 與腳本**。若任一平台初始化成 `master` 或其他名稱，請使用該平台實際建立的分支。

## 0. 先讓兩個網站能登入

1. **ADO Server 尚未安裝時**，依 [Microsoft 單機安裝](https://learn.microsoft.com/en-us/azure/devops/server/install/single-server?view=azure-devops-server) 或本 repo 的[離線安裝 runbook](ado-server-express-offline-install.md#6-azure-devops-server-express) 安裝 SQL 和 ADO，跑完 **New Deployment** 設定，建立或選定 collection。
2. **GitLab 尚未安裝時**，依主機的 Linux 發行版與安裝方式走 [GitLab Self-Managed 安裝文件](https://docs.gitlab.com/install/install_methods/)。設定使用者可登入的 HTTPS 網址。
3. 在瀏覽器開啟 GitLab 首頁與 ADO **collection 首頁**，確認兩邊都能登入。ADO URL 請直接從 collection 首頁複製，保留現場的 port 或 `/tfs` 路徑。Windows Agent 要能存取 ADO 與 GitLab，GitLab Server 的 webhook 程序要能連到 ADO。如果用公司 CA，讓對應主機信任 CA 憑證。若 GitLab 擋內部 URL，請 GitLab 管理員在 **Admin → Settings → Network → Outbound requests** 依站點政策允許指定 ADO 目的地。

**過關標準**　你手上有新 GitLab URL 和 ADO collection URL，兩個網站均已可登入。[GitLab 出站設定](https://docs.gitlab.com/security/webhooks/)

## 1. GitLab 建立私有 repo 和取碼憑證

1. 登入 GitLab，點 **New project/repository → Create blank project**。Project name 填 `ado-source-demo`，Visibility 選 **Private**，勾 **Initialize repository with a README**，按 **Create project**。
2. 在專案首頁點 **Code → Clone with HTTPS**，記下 `.git` 結尾的完整 URL。確認頁面分支選單顯示的預設分支，例如 `main`。在 **Code → Commits** 使用複製按鈕取得 README 初始 commit 的完整 SHA，供第 5 步使用。
3. 左欄 **Settings → Repository → Deploy tokens**。按 **Add token**，名稱填 `ado-source-read`，設定到期日，scope 只選 **`read_repository`**。建立後保留畫面顯示的 **Username 和 Token**，第 4 步會輸入 ADO Library。

**過關標準**　GitLab `main` 顯示 `README.md`，你已取得 HTTPS clone URL、完整 SHA 和 deploy token 的 Username／Token。[建立 GitLab 專案](https://docs.gitlab.com/user/project/) · [GitLab Deploy Tokens](https://docs.gitlab.com/user/project/deploy_tokens/)

## 2. Azure DevOps 建立專案、repo 與 Windows Agent

1. 開啟 ADO **collection 首頁 → New project**。名稱填 `GitLabIntegration`，選 **Private**，Version control 選 **Git**（若有此欄位），按 **Create**。
2. 進專案的 **Repos → Files**。使用預設 repo `GitLabIntegration`，選 **Initialize** 建立 README 與預設分支。點 **Clone**，複製 Azure Repos 的 HTTPS clone URL。
3. 取碼腳本需要 **Git 2.31 以上**。Windows Agent 可使用內附的 Git。
4. 回 ADO **collection 首頁 → Collection settings → Agent pools → Default → Agents → New agent → Windows → x64**，下載同一個 ADO 提供的 Agent 套件。在 Windows Agent 主機解壓到新的資料夾，例如 `C:\ADOAgent`。用系統管理員 Windows PowerShell 在該目錄執行 `.\externals\git\cmd\git.exe --version`。如果沒有內附 Git 或版本太舊，可另裝 Git for Windows 2.31 以上並加入系統 `PATH`，再開新的 PowerShell。接著在 Agent 安裝目錄執行 `.\config.cmd`。以畫面提示為準，填以下值。

| Agent 提示 | 填入 |
|---|---|
| Server URL | 實際的 ADO **collection URL** |
| Authentication type | Server 支援且目前 Windows 帳號有註冊權限時選 `Integrated`。現場若使用 `PAT` 註冊，使用有該 pool 管理權的帳號開具 **Agent Pools (Read & manage)** 註冊 token。|
| Agent pool | `Default` |
| Agent name | `gitlab-fetch-win01` |
| Work folder | `_work` |
| Run agent as service | `Y`，依現場設定選 Windows 服務帳號 |

**過關標準**　回 **Collection settings → Agent pools → Default → Agents**，看到 `gitlab-fetch-win01` 顯示 **Online**。能登入網站與 Agent Online 表示 Agent 能和 ADO 溝通。GitLab 取碼會在第 5 步驗證。[Windows Agent 安裝與註冊](https://learn.microsoft.com/en-us/azure/devops/pipelines/agents/windows-agent?view=azure-devops-server)

## 3. 在 Azure Repos 放入 YAML 與取碼腳本

把本 repo 的兩個檔案複製到**新 Azure Repos**。可以先從 ADO **Repos → Files → Clone** 複製 URL，再用 Git 在本機 clone 新 Azure Repos、放入檔案，最後 commit / push 到 ADO 的預設分支。

| 從本 repo 複製 | 在新 Azure Repos 存成 |
|---|---|
| [azure-pipelines-gitlab-source.yml](../../cicd/gitlab-ado/ado/azure-pipelines-gitlab-source.yml) | `/azure-pipelines.yml` |
| [Get-GitLabSource.ps1](../../cicd/gitlab-ado/ado/scripts/Get-GitLabSource.ps1) | `/scripts/Get-GitLabSource.ps1` |

在新 `azure-pipelines.yml` 核對以下三段。同一檔內只有一個 `variables:` 區塊。`SOURCE_REPOSITORY_URL` 使用第 1 步的 HTTPS URL，`SOURCE_REF` 和 `Agent.Name` 使用現場值。

```yaml
variables:
  - group: gitlab-source-readonly

pool:
  name: Default
  demands:
    - Agent.Name -equals gitlab-fetch-win01
```

使用 Agent 內附 Git 時省略 `System.PreferGitFromPath`。只有另裝 Git 且希望 `checkout: self` 優先使用系統 PATH 的 Git 時，才在 `variables:` 清單加入 `- name: System.PreferGitFromPath`，下一行縮排寫 `value: 'true'`。

在 PowerShell task 原有的 `env:` 內改下面兩行，保留其中的 SHA、token 和其他變數。`allowInsecureHttpLab` 保持預設 `false`。

```yaml
SOURCE_REPOSITORY_URL: 'https://gitlab.example/my-group/ado-source-demo.git'
SOURCE_REF: refs/heads/main
```

如果用 PowerShell 複製，先從這份指南所在的工作區 repo 根目錄開始，輸入 ADO clone URL，再執行下列命令。先確認 `git clone` 成功才往下執行。若你已 clone Azure Repos，直接把 `$adoRepo` 指向那個工作目錄並跳過 clone。

```powershell
$adoCloneUrl = Read-Host 'Azure Repos HTTPS clone URL'
$adoRepo = Join-Path (Split-Path -Parent (Get-Location).Path) 'GitLabIntegration-ado'
git clone $adoCloneUrl $adoRepo
```

```powershell
New-Item -ItemType Directory -Force (Join-Path $adoRepo 'scripts') | Out-Null
Copy-Item '.\cicd\gitlab-ado\ado\azure-pipelines-gitlab-source.yml' (Join-Path $adoRepo 'azure-pipelines.yml')
Copy-Item '.\cicd\gitlab-ado\ado\scripts\Get-GitLabSource.ps1' (Join-Path $adoRepo 'scripts\Get-GitLabSource.ps1')
```

存好 YAML 的編輯後，執行以下三行，回 ADO 的 Repos 網頁確認檔案在預期分支。

```powershell
git -C $adoRepo add -- azure-pipelines.yml scripts/Get-GitLabSource.ps1
git -C $adoRepo commit -m 'Add GitLab source read pipeline'
git -C $adoRepo push
```

**過關標準**　ADO 的 `main` 可以看到兩個檔案，`azure-pipelines.yml` 中的 URL 是新 GitLab 主機、Agent 名稱是第 2 步註冊的名稱。[ADO checkout 使用 PATH 上的 Git](https://learn.microsoft.com/en-us/azure/devops/pipelines/repos/azure-repos-git?view=azure-devops-server#preferred-version-of-git)

## 4. 建立 variable group 與 pipeline

1. ADO 專案左欄 **Pipelines → Library → + Variable group**，名稱填 `gitlab-source-readonly`。
2. 新增 `GITLAB_GIT_USERNAME` 與 `GITLAB_GIT_TOKEN`。依序填入第 1 步的 **GitLab Deploy Token Username** 和 **GitLab Deploy Token 值**。點 `GITLAB_GIT_TOKEN` 的鎖頭設為 secret，再按 **Save**。
3. 到 **Pipelines → New pipeline → Azure Repos Git → GitLabIntegration → Existing Azure Pipelines YAML file**。選 **ADO** 的 `main`，Path 選 `/azure-pipelines.yml`。若辨識後直接進預覽畫面，先核對來源與路徑。用 **Run** 旁的下拉選 **Save**，名稱可改為 `GitLab-Source-Read`。開啟該 pipeline 頁面，記下網址 `definitionId=` 後面的數字，第 7 步會用到。
4. 回 **Pipelines → Library → `gitlab-source-readonly` → Pipeline permissions → `+`**，只加入新建的 `GitLab-Source-Read`。若 run 另提示 pool 授權，對這支 pipeline 核准 `Default` pool。

**過關標準**　ADO 顯示一支指向 `/azure-pipelines.yml` 的 pipeline，variable group 的權限清單含這支 pipeline。[設定 Variable Group 與 pipeline 權限](https://learn.microsoft.com/en-us/azure/devops/pipelines/library/variable-groups?view=azure-devops-server)

## 5. 手動跑一次，驗證 ADO 能讀私有 GitLab repo

1. ADO **Pipelines → GitLab-Source-Read → Run pipeline**。Branch 選 **ADO** 的 `main`。
2. `gitlabCommitSha` 填第 1 步複製的 **GitLab 完整 40 碼 SHA**，按 **Run**。
3. 點開 `Read fixed GitLab repo and verify exact detached commit` 的 log。確認出現 `Checked out exact GitLab commit <SHA>`，SHA 和你貼入的內容一致。Run 的 **Artifacts** 中可找到 `source-provenance`，裡面的 `source-provenance.json` 有實際取碼的 `gitlabCommitSha`。

**過關標準**　run 是 **Succeeded**，log 和來源紀錄都顯示預期 SHA。此時已驗證 ADO → GitLab 取碼路徑。

## 6. 建立 GitLab 用來觸發 ADO 的 PAT

1. 以 ADO 管理者身分開啟 **Project settings → Permissions → Readers → Members**，加入用於 webhook 的 ADO 帳號。到 **Pipelines → GitLab-Source-Read → ⋯ → Manage security**，對該帳號設定 **Queue builds → Allow**。建立 PAT 時再切換成該帳號。
2. 右上角 **User settings → Personal access tokens → + New Token**。名稱填 `gitlab-queue-source-read`，選新環境的 collection，設定到期日，scope 選 **Build (Read & execute)**。
3. 在 Windows PowerShell 貼入下列指令。出現提示後輸入剛建立的 **ADO PAT**。指令把下一步要貼入 GitLab 的完整 `Basic …` 值放到剪貼簿。

```powershell
$secret = Read-Host 'ADO PAT' -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $pat = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
    $bytes = [Text.Encoding]::UTF8.GetBytes(':' + $pat)
    Set-Clipboard -Value ('Basic ' + [Convert]::ToBase64String($bytes))
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
    if ($bytes) { [Array]::Clear($bytes, 0, $bytes.Length) }
    Remove-Variable pat, secret, bytes -ErrorAction SilentlyContinue
}
```

**過關標準**　你已準備好 `Authorization` header 值。它和原始 PAT 一樣要保密。第 1 步的 GitLab deploy token 用於 Windows Agent 讀 GitLab，這裡的 ADO PAT 用於 GitLab 排入 ADO run。若新帳號連 Pipelines 都看不到，先在 collection 的 **Access levels** 確認它有 **Basic** 存取層級，再核對專案 Readers 與 pipeline 權限。[Microsoft PAT 設定與 HTTP Basic 格式](https://learn.microsoft.com/en-us/azure/devops/organizations/accounts/use-personal-access-tokens-to-authenticate?view=azure-devops-server) · [ADO pipeline 權限](https://learn.microsoft.com/en-us/azure/devops/pipelines/policies/permissions?view=azure-devops-server)

## 7. 設定 GitLab webhook，做一次真 push

1. 進 **GitLab → `ado-source-demo` → Settings → Webhooks → Add new webhook**。用第 0 步的新 ADO collection URL、第 2 步的 ADO 專案名稱、第 4 步的 pipeline ID 組合 URL。下例的 `42` 請換成新環境的 `definitionId`。Server 2022 基線可用 `7.0`。若已確認安裝版本支援 `7.1`，也可用 `7.1`。

```text
https://ado.example/DefaultCollection/GitLabIntegration/_apis/pipelines/42/runs?api-version=7.0
```

2. 依下表設定 webhook。貼好 `Authorization` 後，可用 `Set-Clipboard -Value ''` 清掉目前剪貼簿的值。

| GitLab 欄位 | 設定 |
|---|---|
| Trigger | **Push events** |
| Push events branch filter | 選 **Wildcard pattern**，填 GitLab 分支短名，例如 `main` |
| Custom headers | 新增 `Authorization`，值貼上第 6 步產生的完整 `Basic …`。GitLab 自動送出 `Content-Type: application/json`。 |
| Secret token／Signing token | 留空。這個 Runs API 使用上面的 `Authorization`。 |
| Enable SSL verification | 保持啟用 |
| Custom webhook template | 貼下面的 JSON。如果 **ADO** 分支不是 `main`，改 `self.refName`。 |

```json
{
  "resources": {
    "repositories": {
      "self": { "refName": "refs/heads/main" }
    }
  },
  "templateParameters": {
    "gitlabCommitSha": "{{checkout_sha}}"
  }
}
```

3. 儲存 webhook。回 **GitLab → Code → Repository**，確認選的是測試 repo 的 `main`。開 `README.md` → **Edit → Edit single file**，加一行文字，按 **Commit changes**，直接 commit 到該測試分支。若分支保護規則要求 merge request，依專案規則合併到 `main` 後驗收。到 **Code → Commits** 複製這次新 commit 的完整 SHA。
4. 回 **GitLab → Settings → Webhooks → 該 webhook 的 Edit → Recent events → View details**，確認這次 push 的回應成功，記下回應內的 `id`。再到 **ADO → Pipelines → GitLab-Source-Read → Runs** 開對應 run。比對日誌的 `Checked out exact GitLab commit <SHA>` 與 GitLab 新 commit。

**過關標準**　GitLab 此次 push 自動建立一筆新的 ADO run，回應的 run ID 能在 ADO 找到，run 成功且取碼 SHA 與 push 相同。第 5 步的手動 run 是獨立的取碼測試。[GitLab Webhooks](https://docs.gitlab.com/user/project/integrations/webhooks/) · [Push payload](https://docs.gitlab.com/user/project/integrations/webhook_events/#push-events) · [ADO Server Runs API 7.0](https://learn.microsoft.com/en-us/rest/api/azure/devops/pipelines/runs/run-pipeline?view=azure-devops-server-rest-7.0)

## 選用：單獨驗證原生 Incoming WebHook

如果你要驗的是 **ADO 的 Incoming WebHook service connection**，可在隔離的測試環境用以下 agentless pipeline 確認 GitLab 送來的通知能排入 run。上面的取碼流程使用另一個入口，也就是有認證的 Runs API。

1. ADO **Project settings → Service connections → New service connection → Incoming WebHook**。`WebHook Name` 和 `Service connection name` 都填 `gitlab-smoke`。這個隔離探針的 `Secret`／`Http Header` 留空。
2. 在 Azure Repos 的 ADO `main` 保存 `/azure-pipelines-webhook-smoke.yml`（下方 YAML），依第 4 步選 **Existing Azure Pipelines YAML file**，建立獨立的 `GitLab-Webhook-Smoke` pipeline。要核對預設分支時，進該 pipeline 的 **Edit → ⋯ → Triggers → YAML → Get sources → Default branch for manual and scheduled builds**，選存放此 YAML 的 ADO 分支。手動 Run 一次，若出現權限提示，只授權這支 pipeline 使用 `gitlab-smoke` connection。
3. 在測試 GitLab 專案新增一筆獨立 webhook，URL 為 `https://ado.example/DefaultCollection/_apis/public/distributedtask/webhooks/gitlab-smoke?api-version=6.0-preview`。換成現場的 collection URL。勾 **Push events**，保留 GitLab 預設 JSON payload，儲存後按 **Test → Push events**。
4. 到 `GitLab-Webhook-Smoke` 的 **Runs** 確認新出現一筆自動 run 且 `Delay@1` 成功。這個 endpoint 在未設定 Secret 時可由能連到它的呼叫者觸發，供隔離測試使用。ADO 的原生 HMAC-SHA1 格式與 GitLab 的 token／簽章不同。[Microsoft Incoming WebHook 文件](https://learn.microsoft.com/en-us/azure/devops/pipelines/yaml-schema/resources-webhooks-webhook?view=azure-pipelines-server)

```yaml
trigger: none
pr: none

resources:
  webhooks:
    - webhook: WebHook
      connection: gitlab-smoke
      filters:
        - path: object_kind
          value: push

jobs:
  - job: WebhookReceived
    pool: server
    steps:
      - task: Delay@1
        inputs:
          delayForMinutes: '0'
```

## 從哪個畫面查錯

| 現象 | 先檢查 |
|---|---|
| ADO 一直等 Agent | Agent **Online**、pool、YAML 的 `Agent.Name` 及 pipeline 是否有 pool 權限。 |
| `gitVersion` 為空／Git 啟動失敗 | 確認 Agent 工作中可找到 Git 2.31 以上。取碼腳本先查 PATH，再找 Agent 安裝目錄的 `externals\git\cmd\git.exe`。若變更系統 PATH，重啟 Agent 服務。 |
| ADO manual run 的 Git 操作回 401／403 | 檢查 GitLab deploy token 的 Username、到期日、專案、`read_repository` 與 ADO variable group 權限。 |
| GitLab Webhooks 中沒有 Custom headers 或 Custom webhook template | 確認 GitLab 版本與你在測試專案的 Maintainer／Owner 權限。若該版本缺功能，需先升級或用能驗證請求並轉送 Runs API 的接收器。 |
| GitLab webhook 顯示 blocked／timeout／TLS 錯誤 | 檢查 **GitLab Server → ADO** 的出站路由、allowlist 與 CA 信任。網頁 **Test** 由 Rails 發送，真事件多由 Sidekiq 發送，兩邊的網路路徑都要能通。 |
| GitLab webhook 回 401／403 | 檢查 `Authorization` 是否存在、PAT 是否到期、帳號有沒有該 pipeline 的 Queue builds，並確認 ADO Server 的 IIS Basic Authentication 維持停用。若曾改 webhook URL，重開編輯頁確認 Custom headers 仍存在。 |
| GitLab webhook 回 400／404 | 核對 collection 路徑、ADO project、`definitionId`、API 版本及 JSON 的 `self.refName`。`self.refName` 填的是 **ADO** 分支。 |
| ADO 已有新 run，但 SHA 不對／取碼失敗 | 對照 GitLab 的新 commit、template 的 `{{checkout_sha}}`、YAML `SOURCE_REF` 和 ADO run log。 |
