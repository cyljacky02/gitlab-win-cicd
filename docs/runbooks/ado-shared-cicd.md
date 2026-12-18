# 兩台 ADO Server 共用一套 CI/CD 工具

應用程式原始碼留在 GitLab。維護端只改一份共用 YAML 與 PowerShell，從同一個已審查的版本產生兩份發行目錄，各自提交到對應 Server 的 Azure Repos。兩台 Server 可以分別安排升級時間，無須互連。

| 項目 | SIT / UAT Server | 正式 Server |
|---|---|---|
| ADO Project / Repo | `CICD` / `CICD-Automation` | `CICD` / `CICD-Automation` |
| 維護端設定 | [configs/nonprod/project-a.yml](../../cicd/gitlab-ado/ado/configs/nonprod/project-a.yml) | [configs/prod/project-a.yml](../../cicd/gitlab-ado/ado/configs/prod/project-a.yml) |
| 發行來源 | `dist/nonprod/` | `dist/prod/` |
| GitLab 分支 | SIT 用 `master` 或 `main`，UAT 固定 `pre-production` | 固定 `production` |
| GitLab 版本 | `LATEST` 或 40 碼 SHA | `LATEST` 或 40 碼 SHA |

## 1　首次設定與新增應用程式

1. 在每台 Server 選定各自的 Project、Azure Repos、取碼 Agent 和 Environment。已註冊 7 台 VM 的 Project 可沿用原名，保留原有資源與授權。新建同名 Project 不會搬移 Agent。
2. 從本 repo 的 [ado 目錄](../../cicd/gitlab-ado/ado/) 開始。將表中的 `project-a.yml` 範例替換成現場值。新增 B 時在適用的 `configs/nonprod/` 或 `configs/prod/` 複製成 `project-b.yml`。檔名決定入口路徑，請用英文、數字、連字號或底線。若不使用範例，請移除範例設定以免產生多餘入口。
3. 每份設定填入 GitLab clone URL `repositoryUrl`、ADO Library 名稱 `variableGroup`、取碼用 `poolName` 和 `agentName`。各 Server 分別建立 `GITLAB_GIT_USERNAME` 和 secret `GITLAB_GIT_TOKEN`，使用各自的唯讀 Deploy Token。機密值留在 Library。
4. 在 NONPROD 設定檔填 `sitBranch: main` 或 `sitBranch: master`，依該 GitLab repo 的實際 SIT 分支選一個。將 ADO 環境名稱分別列入 `environments.sit` 和 `environments.uat`。PROD 設定檔只填 `environments.prod`。原有的 `branch`、`allowedBranches` 欄位請移除。

產生的入口會依「交付環境與機房」自動選取 GitLab 分支。`LATEST` 取該分支最新提交，指定 SHA 時會確認它屬於該分支的提交歷史。Azure Repos 的分支選單仍用來選擇 YAML 版本。

環境清單預設先列 SIT，再列 UAT。`destinations` 的第一項為預設目錄，清單內每個目錄都可搭配同份設定內任一環境。請按實際主機歸屬核對分組，工具不會依名稱猜測機房或環境。

### GitLab 只提供 HTTP 時

測試和正式端需分別設定。單一 Repo 在設定檔最外層加入以下兩行。多 Repo 系統則在 `repositories` 清單內每個使用 HTTP 的項目中加入這兩行，與 `variableGroup` 對齊。

```yaml
repositoryUrl: http://gitlab.example/team/project-a.git
allowInsecureHttp: true
```

請用 GitLab 實際的 HTTP clone URL，保留連接埠和 `.git` 結尾。`true` 是布林值，請勿加引號。URL 內禁止放帳密。HTTP 預設關閉。改完後重新產生並發行對應的入口、共用範本及腳本。

**HTTP 傳輸沒有加密或伺服器身分驗證。** Build Agent 到 GitLab 之間的 Token 和原始碼可能被讀取，取碼內容也可能遭竄改。ADO Secret、部署核准和打包後的 SHA-256 都無法保護這段連線。建議先確認正式端的網路防護與公司政策，為兩端分設有到期日的唯讀 Token，並規劃啟用 HTTPS。

## 同一系統有多個 GitLab Repo 時

同一批 VM 可以共用 `System-B-SIT-DC1` 這類 Environment。參考 [NONPROD 系統設定](../../cicd/gitlab-ado/ado/configs/nonprod/system-b.yml) 和 [PROD 系統設定](../../cicd/gitlab-ado/ado/configs/prod/system-b.yml)。每個系統共用 `poolName`、`agentName` 和 `environments`。`repositories` 清單內每個 Repo 各填 `name`、`repositoryUrl`、`variableGroup`、`destinations`，測試端另填各自的 `sitBranch`。每個 Repo 使用不同的目的目錄，避免同一 Run 解壓到同名資料夾。既有單一 Repo 設定可繼續使用。

產生後，System-B 範例會有四個入口。在 ADO 的 `System-B` 資料夾中，按需將各入口建立為獨立的 Pipeline 定義。

| 用途 | Azure Repos YAML 路徑 |
|---|---|
| 單獨交付 Web | `/pipelines/system-b/B-Web/file-delivery.yml` |
| 單獨交付 API | `/pipelines/system-b/B-API/file-delivery.yml` |
| 單獨交付 Batch | `/pipelines/system-b/B-Batch/file-delivery.yml` |
| 勾選多個 Repo 一起交付 | `/pipelines/system-b/system-delivery.yml` |

各 Repo 的 Variable Group 分別授權給自己的獨立入口及聯合入口。另核對聯合入口的執行人員、取碼 pool 和 Environment 授權。正式端的核准設定仍由 Environment 管理。

### 在 SIT 驗收 Web 和 API 聯合交付

1. 執行聯合入口，選 `System-B-SIT-DC1`、`指定單台 VM` 和共同接收兩份套件的 VM。第一次先不勾解壓縮。
2. 勾選 `交付 B-Web` 和 `交付 B-API`。每個 Repo 的來源路徑預設為 `.`，代表打包整個 Repo。只交付部分內容時，改填檔案或目錄的相對路徑。版本可各自選 `LATEST` 或輸入完整 SHA。`B-Batch` 保持未勾選，來源路徑會被忽略。未選任何 Repo 時範本會拒絕執行。
3. 核對 Package 有 Web 和 API 兩個 Job。對照範例，Web 取 `main`，API 取 `master`。在 `selected-files-B_Web` 和 `selected-files-B_API` 分別核對 `source-provenance.json`、`source-package.json` 和 ZIP。兩個 Repo 的 `LATEST` 會各自在取碼時確定。需要固定發布組合時請逐一指定 SHA。
4. 全部所選 Repo 打包成功後才進入 Deliver。每台目標 VM 先下載所選套件，再依設定檔順序逐份驗證與交付。檢查 Web 和 API 各自的目的目錄，並確認 Batch 未收到本次 Run 的檔案。

**一次聯合交付共用同一批 VM、平行上限和解壓縮選項。** 如 Web 和 API 要送往不同 VM，請用各自的入口。交付中途出錯時，先前已寫入的檔案會保留，沒有自動復原。請逐台比對 Jobs、Run ID 和檔案，使用獨立入口和原 SHA 補送缺少的套件。已存在的解壓目錄會阻止原 Run 直接覆寫。

## 2　產生與驗證發行目錄

在維護機的 `cicd/gitlab-ado/ado/` 目錄執行。維護機需 Python 3.9 以上，首次執行可用 `python -m pip install PyYAML` 安裝依賴。兩台 ADO 和 VM 執行 Pipeline 時無須安裝產生工具。

```powershell
python tools/build_entries.py
python tools/build_entries.py --check
```

只更新測試版可執行 `python tools/build_entries.py --profile nonprod`。只產生正式版則選 `--profile prod`。單獨驗證時加上相同的 `--profile`。`--check` 逐檔比對維護端預期輸出，不連線 ADO。

```text
dist/
├── nonprod/
└── prod/
```

每個發行目錄都包含 `azure-pipelines-azagent-smoke.yml`、`azure-pipelines-windows-services.yml`、`pipelines/<應用程式>/file-delivery.yml`、`templates/manual-file-delivery.yml`、`templates/system-delivery.yml`、`templates/select-checkout-git.yml`、`templates/windows-services.yml`、`templates/windows-services-report.yml`、五支共用 PS1、該環境的 `configs/` 和 `release.json`。`release.json` 記錄 profile 及各檔 SHA-256，可比對兩份輸出的共用範本和腳本。請保留維護端的 Git commit 作為版本紀錄。雜湊清單本身不提供簽章或授權。

`dist/` 為本機產物。修改來源設定後重新產生，已移除的應用程式會從對應發行目錄移除。若輸出內有手動變更，工具會停止覆寫。先將該目錄移到 `dist/` 外保留，核對並將需要的變更移回來源後再產生。

## 3　兩台 ADO 分別發行

1. 核對 `release.json` 的 `profile`。先把 `dist/nonprod/` **裡面的內容**放到 SIT/UAT Azure Repos 根目錄，保留各層相對路徑。確認差異，特別注意已退休的入口是否仍留在 Azure Repos。透過 PR 提交，保留現有無關檔案。
2. 首次進入 **Pipelines → New pipeline → Azure Repos Git → Existing Azure Pipelines YAML file**。共用驗測選 `/azure-pipelines-azagent-smoke.yml`，每個應用程式另選 `/pipelines/project-a/file-delivery.yml` 等入口。以後 Repo 和 YAML 路徑維持不變即可沿用既有定義。若舊定義指向根目錄的 `/azure-pipelines-manual-file-delivery.yml`，首次需改到應用程式入口。
3. 在 Library、取碼 pool 及 Environment 只授權對應 Pipeline。依[手動交付與 VM 驗收](ado-manual-vm-delivery.md)先測 SIT 單台，再驗 UAT。共用主機時注意「環境內全部 VM」會涵蓋其他應用程式的主機，標籤只提供篩選功能。
4. 測試通過後，核對同版 `dist/prod/` 的共用檔案雜湊，將其內容透過正式端 PR 發行。正式環境請在 **Pipelines → Environments → 目標環境 → Approvals and checks** 設置核准群組並禁止自行核准。另確認 Pipeline permissions、允許執行的 Azure Repos 分支、Agent 服務帳號與目錄權限。正式端若無 Smoke 需求，無須授權 Smoke 使用正式 Environment。
5. 正式交付前核對本次 `selected-files` 的來源 SHA、套件與目標範圍。兩台 Server 各自抓取 GitLab 並打包，工具版本相同也無法保證不同 GitLab 分支的應用程式內容相同。

## 4　管理 Windows 服務

### 從 config 產生專案專用入口

在維護端 `configs/nonprod/<系統>.yml` 或 `configs/prod/<系統>.yml` 最外層加入 `windowsServices`，與 `environments` 同層。多 Repo 系統共用一條服務管線。省略此欄位就不產生服務入口。

所有環境及 VM 共用同一份啟動順序時，直接填清單。

```yaml
windowsServices: [ERP-Core, ERP-API, ERP-Worker]
```

若不同機房或 VM 執行的服務不同，改用下列格式。環境名稱須已列在 `environments`。請用 Windows 服務的 `Name` 與 ADO Environment 內的 VM 資源名稱替換範例值。

```yaml
windowsServices:
  System-B-SIT-DC1:
    default: [SystemB-Core, SystemB-API]
    vms:
      B-WORKER01: [SystemB-Core, SystemB-Worker]
  System-B-UAT-DC1: [SystemB-Core, SystemB-API, SystemB-Worker]
```

- 下拉選單只列出 `windowsServices` 指定的環境。範例中 B-WORKER01 使用 Core、Worker，該 SIT 機房其餘 VM 使用 Core、API。VM 清單會完整取代 `default`。
- 只填 `vms` 並省略 `default` 時，未列名的 VM 會在變更服務前失敗。選全部或標籤時仍會派送到符合條件的 VM，其他 VM 可能已執行。
- 依第 2 節重新執行 `build_entries.py` 及 `--check`，發行對應 `dist` 內容。首次用 Existing Azure Pipelines YAML file 選 `/pipelines/<系統>/windows-services.yml`。日後調整順序也要重新產生並發行。
- 首次選單台 VM 與「僅檢查服務狀態」，從記錄核對啟動順序。專用入口不提供手填服務名稱。若需限制可操作的服務，只授權專用入口使用該 Environment，並保護 YAML 分支與服務帳號權限。

### 通用手動入口

用 Existing Azure Pipelines YAML file 建立 `/azure-pipelines-windows-services.yml`，授權目標 Environment。每台 VM 會簽出 CICD-Automation，使用 `templates/windows-services.yml`、`scripts/Invoke-WindowsServices.ps1` 產生逐台服務報告。後續彙整 Job 使用 `templates/windows-services-report.yml`、`scripts/New-WindowsServicesHtmlReport.ps1`，並使用執行時指定的 Windows Build Agent Pool 和選填的 Agent 名稱。全程無須連 GitLab。

先選 SIT 單台 VM，使用 `Get-Service | Select-Object Name, DisplayName, Status` 查詢。填入 **Name** 欄，永遠按啟動順序排列，例如 `WAS,W3SVC`。每台 VM 都使用同一份清單。

### 兩種入口共用的操作模式

每台 VM 各自預檢，預設逐台執行。並行中的其他 VM 不會因某台失敗立即停止。

| 操作模式 | 每台 VM 的處理方式 |
|---|---|
| 僅檢查服務狀態（預設） | 檢查整份清單，任一服務未運行就回報失敗 |
| 確保服務全部啟動 | 跳過運行中的服務，依序啟動已停止的服務 |
| 重新啟動全部服務 | 反向停止運行中的服務，再正向啟動全部服務 |
| 僅重新啟動原本運行中的服務 | 反向停止、正向啟動，原先停止的維持停止 |
| 停止全部服務 | 反向停止，跳過已停止的服務 |

停止或重啟須勾選中斷確認。變更前會檢查 Windows 已知相依關係與服務狀態。遇到暫停或轉換中的服務，待狀態穩定後再操作。操作逾時預設每次 60 秒，每次啟動後預設再觀察 5 秒。`Running` 只代表 Windows 回報的狀態，應用程式可用性需另行驗證。

### 查看多台 VM 的離線報告

請先授權服務 Pipeline 使用對應的 Windows Build Agent Pool。專案入口沿用 config 的 `poolName` 和 `agentName`。`WindowsServicesReport` Job 會在服務操作結束後嘗試執行，包含操作失敗時。從該次 Pipeline 的 Artifacts 下載 `windows-services-report`，解壓後用瀏覽器開啟 `index.html`。逐台 `service-report.json` 已改為包含 `Metadata` 和 `Services` 的物件，原本讀取陣列的工具請改讀 `Services`。

```text
windows-services-report/
├── index.html       # 可搜尋、篩選、展開 VM 詳細資料的離線報告
├── summary.csv      # 每台 VM 的彙總
└── summary.json     # 完整彙總資料
```

HTML 報告會顯示環境、操作模式、VM 報告數、服務統計、成功／警告／失敗／未回報狀態，以及每台 VM 的服務明細。點開 VM 可查看執行前後狀態、操作、錯誤和 `Recovery` 提示；可用搜尋框尋找 VM 或服務，也能列印或另存 PDF。報告不載入外部 CSS、JavaScript 或字型。

指定單台 VM 時，彙整 Job 能判定該 VM 是否未回報。選擇整個 Environment 或標籤時，ADO 不會把完整匹配 VM 清單提供給報告 Job，因此即使已回報 VM 全部成功，整體結果仍標示 `UNVERIFIED`，不能解讀為已確認所有目標 VM 都成功。請從 ADO Deployment Job 確認目標 VM 是否都有執行；服務失敗或報告遺漏仍會優先顯示 `FAIL` 或 `MISSING`。

正式環境請把 `windows-services-report` Artifact 與原始 VM Artifact 一起保留，作為核准和事後稽核依據。

找不到服務預設失敗。選「警告並跳過」仍會在整台都找不到指定服務時失敗。執行中途失敗會中止該台後續操作，不自動復原。請在 ADO 工作紀錄或 HTML 報告的 `Recovery` 提示核對原始狀態，再決定是否恢復服務。

正式環境應限制排程及分支權限，透過 Windows 服務 ACL 只授予 azagent 帳號管理指定服務的權限。審核時請核對模式、主機範圍、服務順序與並行數。逐台重啟仍可能中斷流量。
