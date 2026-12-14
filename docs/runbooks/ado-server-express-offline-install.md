# 離線安裝：Azure DevOps Server Express＋SQL Server 2025 Express＋Build／Deploy Agent

> **查核日期：2026-11（官方頁面 2026-11-03／CU11 2026-11-12 版）。**本文依官方文件與既有 POC 整理，**尚未在完全斷網的測試機上整套演練**。標記「⚠ 待實測」的步驟，正式機前必須先在同規格測試 VM 跑過一次並記錄結果。
>
> **VM1 操作入口：**先核對 §2 的磁碟配置與 §3 的離線媒體，再從 [§4.1 主機檢查](#41-主機檢查唯讀) 開始執行。§4 通過才進 §5 安裝 SQL。§5.4 通過後進 §6 安裝與設定 ADO。VM2 Deploy Agent 的檢查不擋 VM1，排在 §9。

## 0. 版本結論（先回答「有沒有更新的版本」）

| 元件 | 你們的計畫 | 官方目前狀態 | 建議 |
|---|---|---|---|
| Azure DevOps Server | 「Express 25H2」＋Patch 9 | 官方名稱就是 **Azure DevOps Server**（無年份；「25H2」只是非正式稱呼）。RTW 2025-12-09，**2026-03-13 重新發佈**安裝媒體。**Patch 9（2026-10-13）仍是最新**，官方頁面到 2026-11-03 都還沒有 Patch 10。另有 **26H2 RC（2026-10-27）**，只是 RC 版。 | 用目前下載頁的 Express ISO＋**Patch 9**。**不要用 26H2 RC 上正式環境。** |
| SQL Server | 「SQL Server Express 25H2」＋CU10 | 沒有「25H2」這個名稱，正確是 **SQL Server 2025 (17.x) Express**。CU10 = KB5125471／17.0.5035.5（2026-10-22）。**已有更新的 CU11 = KB5129223／17.0.5065.9（2026-11-12）**。 | 改用 **CU11**。CU 是累積更新，CU11 已包含 CU10 的修正。 |
| Pipelines Agent | — | 目前版 Server 用 **4.x agent**；5.x 官方尚未列為 Server 支援。POC 裝 Patch 9 後，Server 指定的版本是 **4.260.0**。GitHub 上最新的 4.x 是 4.275.0。 | 基線用 **4.260.0**（POC 已和 Patch 9 一起驗過）。4.275.0 要先在測試機驗過再用；**不要用 5.x**。 |

上線前再看一次 Azure DevOps Server Release Notes（有沒有 Patch 10）和 SQL Server 2025 build versions 頁（有沒有 CU12）。媒體入庫時把版本記清楚，**不要只寫「最新版」**。

## 1. 範圍與前提

```text
VM1（10.93.3.2，Windows Server 2025 Standard，無外網）
  ├─ SQL Server 2025 Express（只裝 Database Engine＋Full-Text；同機 shared memory 連線）
  ├─ Azure DevOps Server Express（IIS、HTTPS、內部 CA 憑證）
  └─ Build Agent（pool agent，低權限專用帳號）
VM2…n（部署目標）
  └─ Deploy Agent（Environment VM resource，建議；或 Classic Deployment Group）
```

**Express 的硬限制（設計時要先接受）**

| 限制 | 內容 | 影響 |
|---|---|---|
| 使用者 | 授權上限 **5 位（含）以下 active users** | 帳號共用是否合規，要另外向 Microsoft／經銷商確認（見 POC 文件 12）。 |
| 並行 | POC 觀測到只有 **1 個免費 self-hosted parallel job** | Build 和 Deploy job 會**排隊依序執行**。多裝幾個 agent 也不會讓它們同時跑。 |
| SQL Express | **每個 database 上限 50 GB**；buffer pool 1,410 MB；最多 1 socket 或 4 cores；**沒有 SQL Server Agent** | Collection DB 存 Git、build log、上傳到 Server 的 build artifact，必須設 retention。備份不能靠 SQL Agent 排程。 |
| Agent 與 AT 同機 | 官方說除非是非常小的團隊，否則不建議 | Express ≤5 人可以接受。Build agent **不能**用 ADO 服務的同一個身分執行（見 §8）。 |

**開始前要先定案（定了之後很難改）**

- [ ] VM1 主機名稱與網域：已回報 `PartOfDomain = True`。安裝當天在 VM1 依 §4.1 核對最終主機名、網域及連線狀態，記入變更紀錄。
- [ ] ADO 的對外 FQDN（例如 `ado.<corp>`）、內部 CA 核發的 HTTPS 憑證（SAN 要包含 FQDN），以及 **CRL/OCSP 在內網連得到**（POC O-10）。
- [x] 磁碟：C: 100 GB／D: 150 GB／E: 150 GB。可指定路徑的程式、資料和工作目錄優先放 D:／E:；必要的 C: 例外已允許（見 §2）。
- [ ] VM2 的 Deploy Agent 用哪一種模型：Environment VM resource、Classic Deployment Group 或一般 pool 三選一。用 §1.1 查詢；既有紀錄（[gitlab-ado-file-delivery.md](gitlab-ado-file-delivery.md)）寫的是 Environment VM resource `test-deploy-agent`／`SECSVR4-80`。
- [x] 異地備份：**目前暫不做**（使用者決定，2026-11）。這代表 VM1 整台遺失或 E: 損毀時，ADO 資料就無法復原。這是已接受的風險，見 §7。

### 1.1 既有 Deploy Agent 盤點

執行 §9 前，在既有部署目標以系統管理員開啟 Windows PowerShell，先查網域與 agent 註冊類型。以下只讀取，不會改設定。**不要**把 `.credentials` 或 `.credentials_rsaparams` 加入變更紀錄。未裝過 agent 的新主機沒有查詢結果是正常的；註冊類型以核准的 pipeline 設計為準。

```powershell
Get-CimInstance Win32_ComputerSystem | Select-Object Name, PartOfDomain, Domain
$svcs = Get-CimInstance Win32_Service | Where-Object { $_.Name -like 'vstsagent*' -or $_.Name -like 'azpipelinesagent*' }
$svcs | Select-Object Name, State, StartName, PathName | Format-List
foreach ($s in $svcs) {
  $root = Split-Path (Split-Path ($s.PathName.Trim('"')) -Parent) -Parent   # ...\bin\AgentService.exe 的上兩層
  $cfg  = Get-Content -LiteralPath (Join-Path $root '.agent') -Raw | ConvertFrom-Json
  $kind = if ($cfg.environmentId) { 'Environment VM resource' }
          elseif ($cfg.deploymentGroupId -or $cfg.machineGroupId) { 'Classic Deployment Group' }
          else { '一般 agent pool' }
  [pscustomobject]@{ Service=$s.Name; Root=$root; Kind=$kind; Server=$cfg.serverUrl; Collection=$cfg.collectionName
                     Pool=$cfg.poolName; Environment=$cfg.environmentName; DeploymentGroupId=$cfg.deploymentGroupId
                     AgentName=$cfg.agentName; RunAs=$s.StartName }
}
```

`.agent` 檔只有設定，沒有密鑰（agent 原始碼 `AgentSettings`：`environmentId`／`environmentName` 表示 Environment；`deploymentGroupId`／`machineGroupId` 表示 Deployment Group；都沒有則是一般 pool）。新環境建議**沿用目前 VM2 的模型**。如果結果是 Environment，§9 的步驟可以直接使用。

## 2. 磁碟配置（D:／E: 優先）

可指定路徑的程式本體、資料、Agent 與工作目錄優先放 D:／E:。架構部已允許必要的 C: 例外；保留 Windows 角色、安裝快取與安裝器固定使用的位置，不手動搬移。

| 磁碟 | 路徑 | 內容 | 理由 |
|---|---|---|---|
| **D:**（150 GB，應用與資料） | `D:\SQL` | SQL instance 目錄（`INSTANCEDIR`／`INSTALLSQLDATADIR`）：系統 DB、ERRORLOG | 不放 C: |
| | `D:\SQLData` | 使用者 DB 資料檔（`Tfs_Configuration`、`Tfs_<Collection>`）的 `.mdf` | 主要 I/O |
| | `D:\SQLTempDB` | tempdb 資料檔與 log | |
| | `D:\AzureDevOpsServerData\ApplicationTier\_fileCache` | ADO AT 的 file cache | 精靈 Basic 模式預設就放在「剩餘空間最大」的磁碟 |
| | `D:\AzureDevOpsServer`（⚠ 待實測） | ADO 程式本體（含 IIS 網站實體路徑 `Application Tier\Web Services`） | 以實際 Express 安裝器提供的選項為準；沒有選項時見 §6.1 |
| | `D:\Program Files\Microsoft SQL Server`、`D:\Program Files (x86)\Microsoft SQL Server` | SQL 共用元件（`INSTALLSHAREDDIR`／`INSTALLSHAREDWOWDIR`） | 官方參數允許非預設路徑 |
| **E:**（150 GB，log／備份／工作區／媒體） | `E:\SQLLogs` | 使用者 DB 的交易紀錄 `.ldf` | 資料檔和 log 分開放 |
| | `E:\Backup\ADO`（分享為 `\\<VM1>\ADOBackup$`） | ADO Scheduled Backups | ADO 要求備份路徑是 UNC |
| | `E:\Backup\SQL` | SQL 預設備份目錄（`SQLBACKUPDIR`） | 手動或臨時備份用 |
| | `E:\Agents\Build01`（含 `_work`） | Build agent 本體與工作目錄 | 建置 I/O 和大量小檔不會影響 DB 所在的 D: |
| | `E:\Media` | 離線安裝媒體、`SHA256SUMS.csv` 與入庫紀錄 | 重裝或修補時要用 |
| | `E:\Logs\IIS` | IIS 站台 log | IIS 預設寫到 `C:\inetpub\logs` |

**允許留在 C: 的項目**

下列為 Windows 元件或安裝器可能使用的系統位置，保留其受支援的預設路徑：

| 項目 | 位置 | 說明 |
|---|---|---|
| Windows 角色和功能：IIS、.NET Framework 4.8.1 | `C:\Windows\...` | Server 2025 已內建 .NET Framework 4.8.1；IIS 依 §6.2 驗證。ADO 程式本體優先放 D:，IIS log 放 E:（§6.4）。 |
| 共用執行元件：VC++ runtime、SQL 的 OLE DB／ODBC driver 等 | `C:\Windows\System32` 等 | SQL 和 ADO 安裝程式會一起安裝，路徑固定 |
| Windows Installer 快取 | `C:\Windows\Installer` | 每個 MSI／MSP 都會留存一份，**每次 SQL CU 都會增加**，數 GB 屬於正常 |
| 登錄檔、服務註冊、開始功能表 | — | 所有軟體都有 |
| SQL 安裝期的暫存空間 | — | 官方要求**即使元件裝到別的磁碟，安裝時系統碟仍要有 ≥ 6 GB 可用空間** |
| ADO 組態 log | `C:\ProgramData\Microsoft\Azure DevOps\Server Configuration\Logs` | 精靈固定寫入的位置，屬於 log，不是程式 |
| 服務帳號的設定檔和 `%TEMP%` | `C:\Windows\ServiceProfiles\...`、`C:\Users\<svc>` | Windows 機制 |
| （選用）離線 agent 套件夾 | `%ProgramData%\Microsoft\Azure DevOps\Agents` | 官方指定的更新媒體位置；不是 Agent 安裝目錄，見 §6.5 |
| （不採用）SSMS、Search／JRE | — | 本 runbook 不安裝。SQL 改用 PowerShell 驗證（§5.4）|

依 §4.1 檢查 C: **可用空間**；100 GB 是配置容量，不代表目前可用空間。用 §4.3 的安裝前後清單記錄實際路徑與 C: 用量。

先用下列唯讀指令確認磁碟與磁碟代號。若 D:／E: 尚未就緒，請架構部確認對應的新磁碟並完成分割及 NTFS 格式化後再繼續；**不要在已就緒的 D:／E: 上重跑初始化或格式化**。

```powershell
Get-Disk | Format-Table Number, FriendlyName, Size, PartitionStyle
Get-Partition | Where-Object { $_.DriveLetter -in @('C','D','E') } |
  Select-Object DriveLetter, DiskNumber, Size
```

§4.1 確認資料卷就緒後，以系統管理員建立目錄（見 §4.2）：

```powershell
'D:\SQL','D:\SQLData','D:\SQLTempDB','D:\AzureDevOpsServerData','D:\AzureDevOpsServer',
'E:\SQLLogs','E:\Backup\ADO','E:\Backup\SQL','E:\Agents','E:\Media','E:\Logs\IIS' |
  ForEach-Object { New-Item -ItemType Directory -Force -Path $_ | Out-Null }
```

> SQL 檔案所在的 volume，常見建議是用 64 KB allocation unit（`-AllocationUnitSize 65536`）。但 E: 同時放 agent 工作區（大量小檔），會比較浪費空間。以 Express 的規模，維持預設值即可。

## 3. 離線媒體清單（在可上網的準備區下載）

| # | 檔案 | 官方來源 | 驗證 |
|---|---|---|---|
| M1 | Azure DevOps Server **Express ISO** | [下載頁](https://learn.microsoft.com/en-us/azure/devops/server/download/azuredevopsserver?view=azure-devops) → Azure DevOps Server Express → ISO（`go.microsoft.com/fwlink/?LinkId=2330552`）。**不要拿 RC (26H2) 那一列。** | 記錄 ISO 的 SHA-256，掛載後驗證安裝程式的 Microsoft Authenticode 簽章 |
| M2 | ADO **Patch 9** | `https://aka.ms/devopsserverpatch9` | SHA-256 = `8860146214BEC8D3BA685F79058EC88B735E4858569FE35477AC364CCFFFF875`（Release Notes 公布值） |
| M3 | SQL Server 2025 **Express** 安裝套件 | [SQL2025-SSEI-Expr.exe](https://www.microsoft.com/en-us/download/details.aspx?id=108836) → **Download Media** → **Express**（SQLEXPR，已含 Full-Text）。2025 版已經沒有另外的「Advanced」套件。 | Authenticode；記錄 SHA-256 |
| M4 | SQL Server 2025 **CU11** | [Update Catalog: KB5129223](https://www.catalog.update.microsoft.com/Search.aspx?q=KB5129223) → `SQLServer2025-KB5129223-x64.exe` | SHA-256 = `7BA23981F036D7E57ECB57EFC9C4C8F09CC53BC93D0949DEC057DF8C34EF9EB6`（KB 頁公布值） |
| M5 | Pipelines Agent **4.260.0** win-x64 | `https://download.agent.dev.azure.com/agent/4.260.0/vsts-agent-win-x64-4.260.0.zip`（或 GitHub release v4.260.0） | SHA-256 = `091C7A0D6D1B87E58194AE4217594A41CED27BCA0260733CF1B8A5DC1880308E`（POC 從 Patch 9 Server 的 agent package API 讀到的值）；解壓後 `bin\Agent.Listener.exe` 的 Authenticode 要是 Valid |
| M6 | 與 VM 相同版本的 Windows Server ISO | 公司授權通路 | 只在 IIS 等功能需要 `-Source` 時才用 |
| M7 | 最新的 Windows Server 累積更新 MSU | Microsoft Update Catalog | 安裝 ADO 前先打 |
| M8 | 內部 CA 根／中繼憑證 | 公司 PKI | 核對指紋 |
| M9（選用） | SSMS 離線 layout、Microsoft OpenJDK 11（啟用 Search 時才需要） | 官方 | 同上 |
| M10（依應用） | 建置工具鏈，例如 VS Build Tools `--layout`、.NET SDK、Node | 官方 | 依應用程式需求；不在本文範圍 |

**準備區產生清單**：先依上表比對官方雜湊（有公布時）與簽章，再執行下方指令。`E:\Media` 改成準備區的實際路徑。將媒體與清單經核准通道帶進內網，保持相對目錄不變。

```powershell
$mediaRoot = (Get-Item -LiteralPath 'E:\Media' -ErrorAction Stop).FullName.TrimEnd('\')
Get-ChildItem -LiteralPath $mediaRoot -Recurse -File |
  Where-Object { $_.Extension -in @('.exe','.iso','.zip','.msu') } |
  ForEach-Object {
    [pscustomobject]@{
      File   = $_.FullName.Substring($mediaRoot.Length + 1)
      SHA256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256 -ErrorAction Stop).Hash
    }
  } | Export-Csv (Join-Path $mediaRoot 'SHA256SUMS.csv') -NoTypeInformation -Encoding UTF8
```

**VM1 比對入庫清單**：執行下方指令，**不要在 VM1 重新產生或覆寫入庫清單**。每個預定要用的檔案都要在清單內；若分批轉入，只帶該批檔案對應的受控清單。

```powershell
$mediaRoot = 'E:\Media'
$manifest = @(Import-Csv -LiteralPath (Join-Path $mediaRoot 'SHA256SUMS.csv') -ErrorAction Stop)
if ($manifest.Count -eq 0) { throw 'Empty media manifest' }
foreach ($entry in $manifest) {
  $path = Join-Path $mediaRoot $entry.File
  if ((Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash -ne $entry.SHA256) {
    throw "SHA-256 mismatch: $($entry.File)"
  }
  Write-Output "Verified: $($entry.File)"
}
```

ISO／ZIP 本身不以 Authenticode 驗證。掛載或解壓後，對要執行的 Microsoft 安裝程式或 Agent 執行 `Get-AuthenticodeSignature -LiteralPath $verifiedExe`（`$verifiedExe` 先填實際 EXE 路徑），核對簽署者與簽章狀態。若斷網導致簽章無法驗證，依公司入庫驗證程序處理，不跳過驗證。

## 4. VM1 主機準備

### 4.1 主機檢查（唯讀）

登入 VM1（`10.93.3.2`），以系統管理員開啟 **Windows PowerShell**。安裝前先執行以下查詢；不會變更 Windows 角色、磁碟或網路設定。把結果記到本次變更紀錄，不需提供憑證私鑰或帳密。

```powershell
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, OSArchitecture
Get-NetIPAddress -AddressFamily IPv4 -IPAddress '10.93.3.2' |
  Select-Object IPAddress, InterfaceAlias

$vm = Get-CimInstance Win32_ComputerSystem
$vm | Select-Object Name, PartOfDomain, Domain
if ($vm.PartOfDomain) {
  nltest.exe "/dsgetdc:$($vm.Domain)"
  Test-ComputerSecureChannel
}

Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' |
  Select-Object Version, Release

Get-WindowsFeature -Name Web-Server, Web-Windows-Auth, Web-Asp-Net45 |
  Select-Object Name, InstallState

Get-Volume | Where-Object { $_.DriveLetter -in @('C','D','E') } |
  Select-Object DriveLetter, FileSystem, HealthStatus, Size, SizeRemaining
```

| 檢查 | 通過條件／異常處理 |
|---|---|
| OS、IP、主機名 | 顯示 Windows Server 2025 Standard、64 位元，且列出 `10.93.3.2`。主機名符合架構部配置。若與本次變更標的不符，停止，不執行後續安裝。 |
| 網域 | `PartOfDomain = True`、`Domain` 符合預定網域、`nltest` 找得到 DC，且 `Test-ComputerSecureChannel` 回 `True`。不符就先查內部 DNS、AD 連線與時間同步；本流程不解除重加網域。 |
| .NET Framework | `Release` 為 `533320` 或更高即為 4.8.1 或更新。Server 2025 已內建 4.8.1，**不要執行已準備的離線安裝包**，也不先裝 .NET 3.5／.NET SDK。若登錄值缺失或低於門檻，先釐清 OS 映像或元件狀態。 |
| IIS | 先記錄狀態。`Available` 表示該角色服務未安裝，**不擋 SQL**；`Removed` 表示可能需要 Windows 離線功能來源。此處不啟用 IIS、不建站台；在 §6.2 依 ADO readiness checks 處理。 |
| 磁碟 | C:／D:／E: 與配置相符（約 100／150／150 GB），D:、E: 為健康的 NTFS 資料卷且有足夠空間。SQL 安裝時 C: 至少需要 6 GB 可用空間，還要留 Windows 更新與維運空間。缺卷、格式或健康狀態不符，先請架構部確認；已就緒的 D:／E: **不要格式化**。 |

### 4.2 更新、媒體與網路

1. 套用公司核准的 Windows Server 2025 離線更新（M7）。依該 KB 的安裝順序和重啟要求執行；重啟後重跑 §4.1，用 `Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 10 HotFixID, InstalledOn` 核對近期更新，並記錄 OS build 與已套用 KB。安裝 SQL 前不得有尚待完成的重啟。
2. 依 §2 建立所需目錄（已完成就跳過）。將 §5 需要的完整 SQL Express 安裝媒體和 CU 放到 `E:\Media\SQL2025`，依 §3 核對 SHA-256 與簽章；只有下載器或校驗不符就停止。ADO ISO、Patch 及相符的 Windows Server 2025 媒體可並行準備。
3. 向 DNS／PKI 確認 ADO 最終內部 FQDN（解析到 `10.93.3.2`），申請 SAN 包含此名稱的伺服器憑證。憑證可以等 SQL 安裝後再處理，但必須在 §6.2 設定 HTTPS 前就緒。請網路管理者準備由核准的使用者、GitLab、Agent 網段連入 ADO HTTPS `443`；SQL 同機，不為此開放 `1433`，不用 SSH 就不開 `22`。
4. 依 VM 管理規範建立安裝前 checkpoint，並記錄其識別資訊。Checkpoint 不取代 ADO 資料備份。

### 4.3 記錄 C: 基線

進 §5 前執行下方指令，`$Tag` 用 `before`。VM1 安裝完成（§8 後）以 `after` 再跑一次，和安裝前紀錄比較。

```powershell
$Tag = 'before'   # 裝完改成 'after'
New-Item -ItemType Directory -Force E:\Media\evidence | Out-Null
$keys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
Get-ItemProperty $keys -ErrorAction SilentlyContinue | Where-Object DisplayName |
  Select-Object DisplayName, DisplayVersion, Publisher, InstallLocation | Sort-Object DisplayName |
  Export-Csv "E:\Media\evidence\installed-$Tag.csv" -NoTypeInformation -Encoding UTF8
$dirs = 'C:\Program Files','C:\Program Files (x86)','C:\ProgramData','C:\Windows\Installer','C:\inetpub'
$dirs | ForEach-Object { [pscustomobject]@{ Path=$_; GB=[math]::Round(((Get-ChildItem $_ -Recurse -Force -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum/1GB),2) } } |
  Export-Csv "E:\Media\evidence\cdrive-$Tag.csv" -NoTypeInformation -Encoding UTF8
Get-PSDrive C | Select-Object Used, Free
```

安裝後用 `Compare-Object (Import-Csv E:\Media\evidence\installed-before.csv) (Import-Csv E:\Media\evidence\installed-after.csv) -Property DisplayName, InstallLocation` 比較登記路徑。C: 的新增項目記下用途和原因；`InstallLocation` 空白時，不把這份清單當成安裝位置的證明。

**進入 §5 的條件：**§4.1 的主機、網域、.NET 和磁碟檢查通過，Windows 更新與重啟完成，SQL 媒體已核對，且已記錄基線。IIS 未安裝或 HTTPS 憑證尚在申請，不必因此等待才安裝 SQL。

## 5. SQL Server 2025 Express＋CU11

### 5.1 解壓並準備 ConfigurationFile

#### 先決定「安裝／ADO 設定帳號」

`<VM1>\ado-admin` **不是固定帳號，也不是 VM1 的 IP 位址**。它只是範例 placeholder，代表這次實際用來執行 SQL Setup，並在 Azure DevOps Server Configuration Center 完成設定的 Windows 帳號。Fresh VM 尚未有 ADO 設定帳號；要先決定並記錄一個實際身分。

請使用同一個預定執行安裝的互動式帳號，開啟**提升權限的 Windows PowerShell**，執行：

```powershell
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$computer = Get-CimInstance Win32_ComputerSystem

[pscustomobject]@{
  CurrentIdentity = $identity.Name
  UserDomain      = $env:USERDOMAIN
  UserName        = $env:USERNAME
  ComputerName    = $computer.Name
  Domain          = $computer.Domain
  PartOfDomain    = $computer.PartOfDomain
  IsAdministrator = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
whoami /user
```

依 `CurrentIdentity` 填入設定檔：

| 查詢輸出 | `SQLSYSADMINACCOUNTS` 要填 |
|---|---|
| `CORP\\alice` | `SQLSYSADMINACCOUNTS="CORP\\alice"` |
| `VM1HOST\\ado-admin`（本機帳號） | `SQLSYSADMINACCOUNTS="VM1HOST\\ado-admin"`；`VM1HOST` 要換成查詢出的 `ComputerName` |
| `NT AUTHORITY\\SYSTEM` | **停止**。不要從 SYSTEM 工作、服務或排程工作執行安裝；改用核准的網域安裝帳號登入。 |

**通過條件：**`IsAdministrator = True`，而且 `CurrentIdentity` 是核准的網域安裝帳號或明確核准的 VM1 本機安裝帳號。`<VM1>` 不要照抄，也不要填 `10.93.3.2\\ado-admin`。

帳號角色要分開：

- **安裝／ADO 設定帳號**：本節的 `SQLSYSADMINACCOUNTS`；安裝與設定期間需要本機系統管理員和 SQL sysadmin 權限。
- **Azure DevOps Server runtime service account**：在 ADO 精靈的 Account 頁選擇；預設可用 `NT AUTHORITY\\NETWORK SERVICE`，不能與安裝帳號相同。
- **SQL Server service account**：`SQLSVCACCOUNT`；它是 SQL 引擎服務執行身分，不是用來登入設定精靈的帳號。
- **Build／Deploy Agent account**：另用專用的低權限服務帳號，不要重用安裝帳號。

若使用網域帳號，請向 AD 管理者確認帳號可在 VM1 執行安裝；若之後把它指定為服務帳號，還必須有 **Log on as a service**。Microsoft 要求安裝 Azure DevOps Server 的帳號具備 SQL Server sysadmin 權限，且不要把安裝帳號當成 Azure DevOps Server runtime service account。

#### 建立 SQL ConfigurationFile

```powershell
# M3 下載得到的 Express 套件是自解壓檔
E:\Media\SQL2025\SQLEXPR_x64_ENU.exe /q /x:E:\Media\SQL2025\SQLEXPR   # ⚠ 若參數不被接受，直接執行並選擇解壓路徑
New-Item -ItemType Directory -Force E:\Media\SQL2025\CU | Out-Null
Copy-Item E:\Media\SQL2025\SQLServer2025-KB5129223-x64.exe E:\Media\SQL2025\CU\
```

`E:\Media\SQL2025\ConfigurationFile.ini`：把下方 `<INSTALLER_ACCOUNT>` **替換成 §5.1 查詢出的完整帳號**（例如 `CORP\alice` 或 `VM1HOST\ado-admin`），不要保留尖括號，也不要直接給整個 `BUILTIN\Administrators`：

```ini
[OPTIONS]
ACTION="Install"
IACCEPTSQLSERVERLICENSETERMS="True"
QUIETSIMPLE="True"
SUPPRESSPRIVACYSTATEMENTNOTICE="True"
ENU="True"
; 安裝時一併套用 CU11（slipstream）
UPDATEENABLED="True"
UPDATESOURCE="E:\Media\SQL2025\CU"
; ADO 需要 Database Engine + Full-Text
FEATURES=SQLENGINE,FULLTEXT
INSTANCENAME="SQLEXPRESS"
INSTANCEID="SQLEXPRESS"
INSTANCEDIR="D:\SQL"
INSTALLSQLDATADIR="D:\SQL"
SQLUSERDBDIR="D:\SQLData"
SQLUSERDBLOGDIR="E:\SQLLogs"
SQLTEMPDBDIR="D:\SQLTempDB"
SQLTEMPDBLOGDIR="D:\SQLTempDB"
SQLBACKUPDIR="E:\Backup\SQL"
; D: 優先：共用元件也放到 D:
INSTALLSHAREDDIR="D:\Program Files\Microsoft SQL Server"
INSTALLSHAREDWOWDIR="D:\Program Files (x86)\Microsoft SQL Server"
; ADO 建議的 collation（zh-TW 系統的預設會是 Chinese_Taiwan_Stroke_CI_AS，必須明確覆寫）
SQLCOLLATION="SQL_Latin1_General_CP1_CI_AS"
SQLSVCACCOUNT="NT Service\MSSQL$SQLEXPRESS"
SQLSVCSTARTUPTYPE="Automatic"
FTSVCACCOUNT="NT Service\MSSQLFDLauncher$SQLEXPRESS"
SQLSYSADMINACCOUNTS="<INSTALLER_ACCOUNT>"
; 只用 Windows 驗證；SQL 只供本機 ADO 透過 shared memory 連線（與 POC 相同）
TCPENABLED="0"
NPENABLED="0"
BROWSERSVCSTARTUPTYPE="Disabled"
SQLTELSVCSTARTUPTYPE="Disabled"
```

Collation 說明：ADO 文件建議用 `SQL_Latin1_General_CP1_CI_AS`；如果用其他 collation，必須是 accent-sensitive、case-insensitive、非 binary。ADO 用 Unicode 欄位，所以中文資料不受影響。**collation 裝完就不能改。**

### 5.2 如果已使用 SQL Wizard 安裝

如果已用 SQL Server Installation Wizard 完成安裝，直接從 §5.4 驗證現有 instance。若也已用 CU11 精靈完成更新，依精靈結果處理所需重啟，驗證通過後進 §6.1。

### 5.3 安裝（尚未安裝 SQL 時才執行）

只有在 SQL 尚未安裝時，才執行以下命令：

```powershell
E:\Media\SQL2025\SQLEXPR\SETUP.EXE /ConfigurationFile=E:\Media\SQL2025\ConfigurationFile.ini
# 安裝 log：先找 D:\Program Files\Microsoft SQL Server\170\Setup Bootstrap\Log\<時間戳>\Summary.txt
#           找不到再找 C:\Program Files\Microsoft SQL Server\170\Setup Bootstrap\Log\（⚠ 待實測：INSTALLSHAREDDIR 改到 D: 後，bootstrap 實際落在哪個磁碟）
```

### 5.4 驗證 SQL 與 CU11

用預定執行 ADO Configuration Center 的 Windows 帳號開啟提升權限的 PowerShell。先確認 SQL instance 名稱。`MSSQL$SQLEXPRESS` 是 `SQLEXPRESS` 命名 instance，`MSSQLSERVER` 是預設 instance。

```powershell
Get-Service | Where-Object { $_.Name -like 'MSSQL*' -or $_.Name -like 'SQLBrowser*' } |
  Select-Object Name, Status, StartType
Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Microsoft SQL Server\Instance Names\SQL' |
  Format-List
```

`$server` 使用對應的本機連線名稱。`SQLEXPRESS` 用 `.\SQLEXPRESS`，其他命名 instance 用 `.\實際名稱`，預設 instance 用 `.`。

```powershell
$server = '.\SQLEXPRESS'
$conn = [System.Data.SqlClient.SqlConnection]::new("Server=$server;Integrated Security=SSPI;Database=master")
try {
  $conn.Open()
  $cmd = $conn.CreateCommand()
  $cmd.CommandText = @"
SELECT
  SERVERPROPERTY('ProductVersion') AS ProductVersion,
  SERVERPROPERTY('ProductLevel') AS ProductLevel,
  SERVERPROPERTY('Edition') AS Edition,
  SERVERPROPERTY('Collation') AS Collation,
  FULLTEXTSERVICEPROPERTY('IsFullTextInstalled') AS FullTextInstalled,
  SUSER_SNAME() AS LoginName,
  IS_SRVROLEMEMBER('sysadmin') AS IsSqlSysadmin,
  SERVERPROPERTY('InstanceDefaultDataPath') AS DefaultDataPath,
  SERVERPROPERTY('InstanceDefaultLogPath') AS DefaultLogPath,
  SERVERPROPERTY('InstanceDefaultBackupPath') AS DefaultBackupPath;
"@
  $reader = $cmd.ExecuteReader()
  $summary = [System.Data.DataTable]::new()
  $summary.Load($reader)
  $reader.Close()
  $summary | Format-List

  $cmd.CommandText = @"
SELECT DB_NAME(database_id) AS DatabaseName, type_desc, physical_name
FROM sys.master_files
ORDER BY DatabaseName, type_desc;
"@
  $reader = $cmd.ExecuteReader()
  $files = [System.Data.DataTable]::new()
  $files.Load($reader)
  $reader.Close()
  $files | Format-Table -AutoSize
} finally {
  $conn.Close()
  $conn.Dispose()
}
```

**進入 §6 前的驗證條件**

- `ProductVersion = 17.0.5065.9` 是本次 CU11 基線。若顯示其他版本，先核對更新精靈是否選中此 instance、是否成功套用，以及是否仍需重啟。
- `Edition` 含 `Express`，`FullTextInstalled = 1`，`Collation = SQL_Latin1_General_CP1_CI_AS`（本案選用的設定）。
- `DefaultDataPath` 在 D:，`DefaultLogPath` 和 `DefaultBackupPath` 在 E:。
- SQL Engine service 為 `Running`。以 ADO 設定帳號查詢時，`LoginName` 應為預定帳號，`IsSqlSysadmin` 應為 `1`。若帳號無法連線或權限不足，請 SQL 管理員確認。

用 `sys.master_files` 核對現有檔案位置。落在 C: 的 SQL 系統資料庫或共用元件依 §2 的例外記錄。如果預設資料或交易 log 路徑仍在 C:，先依磁碟配置處理，再讓 ADO 建立資料庫。

**CU11 精靈已更新且驗證通過，直接進入 §6.1。** 若此 instance 尚未套用 CU11，可以用已驗證的離線更新精靈選取同一個 instance，或在系統管理員 PowerShell 執行以下命令。將 `/InstanceName=SQLEXPRESS` 換成實際 instance 名稱，預設 instance 填 `MSSQLSERVER`。

```powershell
$cu = 'E:\Media\SQL2025\CU\SQLServer2025-KB5129223-x64.exe'
& $cu /qs /IAcceptSQLServerLicenseTerms /Action=Patch /InstanceName=SQLEXPRESS
$exitCode = $LASTEXITCODE
"CU installer exit code: $exitCode"
# 0 = 完成；3010 = 完成但需要重開機；其他值 = 停止並查看 SQL Setup log
```

CU11 完成後依精靈或回傳碼處理所需重啟，並重跑本節查詢。若未達上述驗證條件，保存 SQL Setup log 並處理結果後再設定 ADO。

## 6. Azure DevOps Server Express

### 6.1 安裝程式

1. 建 checkpoint。
2. 掛載 M1 ISO，以管理者身分執行安裝程式。若安裝器提供受支援的路徑選項，優先選 **`D:\AzureDevOpsServer`**。
   - ⚠ 待實測：以實際 Express 媒體確認選項。若不能指定 D:，依已允許的 C: 例外使用廠商預設路徑，記錄原因與實際位置；不要手動搬移程式或改系統目錄。
   - **為什麼不用 `D:\Program Files\Azure DevOps Server`**：Developer Community 有人回報，把 ADO 裝在非預設路徑（例如 `F:\Azure DevOps Server 2022`）之後，做**版本升級**時 `PrepareTfs.exe` 會失敗（`0x80073e80`）。原因是帶空白的路徑被加上引號，而結尾的 `\"` 被當成跳脫字元。用「不含空白、結尾不加 `\`」的路徑，應該可以避開這個問題，但這是推論。每月的 Patch 是否受影響未知。**測試 VM 上必須實際套用一次 Patch 9 驗證**。將來升到 26H2 前，也要先在測試機演練。
3. 安裝完成會開啟 Configuration Center。FQDN 與 HTTPS 憑證已就緒時，選 **Start Wizard**。若仍在準備，可先關閉精靈，等就緒後從 Azure DevOps Server Administration Console 的 **Configure Installed Features** 重新開啟。

### 6.2 設定精靈（New Deployment）

開始前再次確認 §5.4 的 SQL 驗證與 CU11 版本確認已通過。將核對過的內部 CA 憑證匯入相應的 `LocalMachine\Root`／`CA` 存放區，伺服器憑證及其私鑰匯入 `LocalMachine\My`。使用 `Resolve-DnsName` 核對最終 FQDN 解析至 `10.93.3.2`；在 `certlm.msc` 確認憑證有效、SAN 符合、有私鑰且信任鏈正常。不符就先處理，**不要以 IP、自簽憑證或跳過 TLS 驗證替代正式設定**。

能選 **Advanced** 就選 Advanced（可指定 file cache 等欄位）。Express 精靈如果只有 Basic，就逐頁核對下表；精靈沒提供的設定，裝完再依 §6.4 調整。

| 頁面 | 選擇 |
|---|---|
| SQL Server Instance／Database | 選 **Use an existing SQL Server Instance**。填入 §5.4 已驗證的 instance，命名 instance 如 `.\SQLEXPRESS`，預設 instance 可用 VM1 的實際電腦名稱。若畫面提供 **Test**，先測試連線，再繼續到 **Verify**。 |
| Account | 加入網域時預設是 `NT AUTHORITY\NETWORK SERVICE`，workgroup 時預設是 `LOCAL SERVICE`。如果公司有 gMSA 或專用服務帳號規範，在這一頁指定。 |
| Application Tier | 選 **HTTPS**，憑證選內部 CA 核發的那一張，public URL 用最終 FQDN（POC 是 `https://<fqdn>/tfs/`）。File Cache 填 `D:\AzureDevOpsServerData\ApplicationTier\_fileCache`。SSH：不用就關閉。 |
| Search | **先不安裝**。離線時 Search 需要先手動裝 JRE，也會吃記憶體；以後可以從 Administration Console 補裝，index 路徑指定到 D:。 |
| Project Collection | `DefaultCollection`（或公司命名） |
| Review → Verify → Configure | 按 **Verify** 執行 readiness checks。處理錯誤並確認警告可接受後才按 **Configure**。完成頁按 **Copy Full Path**，把組態 log 路徑記入變更紀錄。 |

**IIS 處理分支（只在 readiness checks 明確指出缺項時執行）**：

1. 記下精靈顯示的 IIS 缺項和原始錯誤；用 `Get-WindowsFeature` 確認對應角色服務名稱。只啟用缺少且已核准的項目，不使用 `-IncludeAllSubFeature`。
2. 先執行查詢，核對列出的名稱與核准項目完全相符：

```powershell
$missingFeatures = (Read-Host '輸入已核准的 IIS 角色服務名稱（以逗號分隔）') -split '\s*,\s*' |
  Where-Object { $_ }
if (-not $missingFeatures) { throw 'No feature names entered' }
Get-WindowsFeature -Name $missingFeatures | Select-Object Name, InstallState
```

核對完才在同一個 PowerShell 視窗執行 `Install-WindowsFeature -Name $missingFeatures`。若回報來源檔案缺失，掛載與 VM1 相符的 Windows Server 2025 ISO，從 `install.wim` 選擇與本機版本及安裝類型相符的映像索引：

```powershell
$isoDrive = Read-Host 'Windows Server 2025 ISO 磁碟代號（只輸入字母）'
$wim = "${isoDrive}:\sources\install.wim"
Get-WindowsImage -ImagePath $wim | Select-Object ImageIndex, ImageName
$index = Read-Host '輸入與本機版本及安裝類型相符的 ImageIndex'
Install-WindowsFeature -Name $missingFeatures -Source "wim:${wim}:$index"
```

3. 檢查結果的 `Success` 與 `RestartNeeded`。如需重啟，重啟後回到 Configuration Center 重跑 **Verify**。若來源或功能安裝仍失敗，保存錯誤和 log，停止，不用開外網或開其他 IIS 功能來繞過。

### 6.3 套用 Patch 9

1. 在 Administration Console 執行一次 **Take Full Backup Now**（§7 設定好之後才能用；全新安裝可以改建 checkpoint 代替）。
2. 以管理者身分執行 M2（檔名以實際下載為準），依畫面完成，提示重開機就重開。
3. 驗證：

```powershell
& 'E:\Media\ADO\<devopsserverpatch9 實際檔名>.exe' CheckInstall   # 輸出會顯示 patch 是否已安裝
```

   另外看 Administration Console 的版本：POC 套用 Patch 9 後，TfsConfig 版本是 **20.256.37721.1**。

### 6.4 安裝後設定

- **驗證 HTTPS 與驗證方式**：`Invoke-RestMethod https://<fqdn>/tfs/_apis/connectionData -UseDefaultCredentials` 要回 200。匿名存取 project 清單要被拒。**不要開 IIS Basic**（會破壞 PAT 驗證）。
- **確認 DB 檔位置**：重跑 §5.4 的連線查詢，查詢 `SELECT DB_NAME(database_id), physical_name, size*8/1024 MB FROM sys.master_files`。`Tfs_*` 的 `.mdf` 應該在 `D:\SQLData`，`.ldf` 在 `E:\SQLLogs`。
- **IIS log 移到 E:**：

```powershell
Import-Module WebAdministration
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.applicationHost/sites/siteDefaults/logFile' -Name directory -Value 'E:\Logs\IIS'
```

- **file cache 事後搬移**（精靈沒提供這個欄位時）：依官方 [Change the cache location](https://learn.microsoft.com/en-us/azure/devops/server/admin/change-caching-app-tier?view=azure-devops-server)，在 version control 的 `web.config` 加上 `dataDirectory`，給 `TFS_APPTIER_SERVICE_WPG` Modify 權限，再執行 `iisreset`。
- **SMTP**（核准通知用）：在 Administration Console → Alert Settings 填內部 SMTP。
- **Retention**：Project settings → Pipelines → Retention，依保留需求設天數和數量。這是 **50 GB 上限的主要控制手段**。

### 6.5 離線 Agent 套件夾

將核對過的 M5 放在 AT 的 `%ProgramData%\Microsoft\Azure DevOps\Agents\`（不存在就建立），供 Server 離線更新 Agent。此目錄屬允許的 C: 例外；Agent 本體與工作目錄仍照 §8／§9 放 D: 或 E:。

再確認 Server 指定的 agent 版本：

```powershell
Invoke-RestMethod -UseDefaultCredentials "https://<fqdn>/tfs/DefaultCollection/_apis/distributedtask/packages/agent?platform=win-x64&`$top=1&api-version=7.0" |
  Select-Object -ExpandProperty value | Select-Object version, hashValue, downloadUrl
```

`version` 和 `hashValue` 要和 M5 一致。不一致就表示 Patch 已經改了 agent 版本，**先回到準備區下載對應版本**，不要硬用手上的舊 zip。

## 7. 備份（SQL Express 沒有 SQL Agent）

1. 把 `E:\Backup\ADO` 分享成 `\\<VM1>\ADOBackup$`。ADO 服務帳號和設定備份的管理者都要有該分享和資料夾的 **Full Control**。SQL 服務透過網路存取時用的是電腦帳號（網域環境為 `<DOMAIN>\<VM1>$`），也要授權。
2. ADO 服務帳號在 SQL 上要有 **Perform Back Up** 和 **Create Maintenance Plan**（官方要求）。
3. Administration Console → **Scheduled Backups** → 精靈，路徑填 UNC，設定保留數量和排程，有 SMTP 就勾選告警。
4. ⚠ 待實測：在 Express＋SQL Express 上確認 Scheduled Backups 能成功產生完整備份（POC 沒有做備份和還原，見 POC 06 G-15）。如果不能用，改由 Windows 工作排程器執行 T-SQL `BACKUP DATABASE`，同時備份 `Tfs_Configuration` 和每個 collection DB，並在**維護時段**執行（這樣做沒有 ADO 的 marked transaction 一致性保證）。
5. **異地複製：目前暫不做（已接受的風險）**。備份和資料在同一台 VM 上：備份只能應付誤刪、資料庫毀損、Patch 失敗這類狀況；**VM1 整台遺失、E: 損毀，或虛擬化平台出問題時無法復原**。之後決定要做的話，不必重新設定，直接加一個排程，把 `E:\Backup\ADO` 複製出去即可。
6. **還原演練**：上線前在隔離的 VM 上用 Restore 精靈還原一次，並記錄 RTO。

## 8. Build Agent（VM1）

1. Collection settings → Agent pools → **Add pool**（Self-hosted），例如 `VM1-Build`。在 pool 的 Pipeline permissions 只授權指定的 pipelines。
2. 建立專用的執行帳號，例如本機或網域帳號 `svc-ado-build`（非管理者），名稱不超過 20 字元。**不要用 `NETWORK SERVICE`**：ADO 本身（網域環境的預設帳號）也用這個身分，如果 build 跟它共用，pipeline 程式就等同取得 ADO DB 的存取權（POC 06 G-03）。
3. 解壓並驗證：

```powershell
$zip = 'E:\Media\Agent\vsts-agent-win-x64-4.260.0.zip'
if ((Get-FileHash $zip -Algorithm SHA256).Hash -ne '091C7A0D6D1B87E58194AE4217594A41CED27BCA0260733CF1B8A5DC1880308E') { throw 'agent hash mismatch' }
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::ExtractToDirectory($zip, 'E:\Agents\Build01')
(Get-AuthenticodeSignature E:\Agents\Build01\bin\Agent.Listener.exe).Status   # 必須是 Valid
```

4. 註冊（以 ADO 管理者身分開提升權限的 PowerShell 5.1，**不要用 ISE**）：

```powershell
Set-Location E:\Agents\Build01
.\config.cmd --unattended --url https://<fqdn>/tfs --auth integrated `
  --pool VM1-Build --agent VM1-BUILD-01 --work _work `
  --runAsService --windowsLogonAccount '<VM1或DOMAIN>\svc-ado-build' --windowsLogonPassword '<從密碼庫取，勿留在歷史紀錄>'
```

   - URL：官方文件寫的是 collection URL（`https://<fqdn>/tfs/DefaultCollection`）。但 POC 用 agent 4.260＋`integrated`／`negotiate` 時，**pool agent 必須填 server root**（`https://<fqdn>/tfs`）才能通過驗證（`Install-DirectAgent.ps1` 註解）。建議先照 POC 的做法；如果改用 PAT，collection URL 也可以。
   - 也可以改用 PAT（`--auth pat --token`，scope：Agent Pools Read & manage，效期 1 天）。建議透過環境變數 `VSTS_AGENT_INPUT_TOKEN` 傳入，不要寫在命令列，用完就撤銷 PAT。
5. 給 `svc-ado-build` 對 `E:\Agents\Build01` 的 Modify 權限（config 會設定大部分）。其他一般使用者不能寫入這個目錄。
6. 建置工具鏈（M10）要在這個帳號的身分下測試，例如 MSBuild、.NET SDK 在 PATH 中、Git 用 agent 內附的版本。

## 9. Deploy Agent（VM2…n）

> **重開機結論：只安裝／註冊 Deploy Agent 本身，通常不需要重開機。** `config.cmd --runAsService` 會建立 Windows service；確認服務為 Running、Agent 在 ADO 顯示 online 後即可跑 smoke pipeline。只有 Windows Update、IIS／Windows 功能、.NET Framework、驅動程式或其他安裝器明確回報 `RestartNeeded = Yes`／要求重開時，才安排重開機。重開機屬於主機前置條件，不是 Agent 安裝的固定步驟。

Pipeline 若是 YAML，建議用 **Environment VM resource**（POC 和現場 `test-deploy-agent` 都用這種）。Classic Release 才用 Deployment Group。

1. 在 VM2 上：內部 CA 匯入 `LocalMachine\Root`，`Test-NetConnection <fqdn> -Port 443` 要通，NTP 要一致。
2. ADO：Pipelines → Environments → New → **Virtual machines** → Generic provider → Windows。**不要在 VM2 上直接執行產生的註冊腳本**（腳本會連外網下載 agent）。只從腳本裡抄出 URL、collection、project、environment 名稱。
3. 依 §8 第 3 步，把 M5 解壓到 VM2 的 agent 目錄（依 VM2 的磁碟規劃，例如 `D:\Agents\Deploy01`）並驗證。
4. 註冊（Environment）：

```powershell
$env:VSTS_AGENT_INPUT_TOKEN = '<短效 PAT；或改 --auth negotiate>'
try {
  .\config.cmd --unattended --environment --environmentname '<env名稱>' --agent $env:COMPUTERNAME `
    --url https://<fqdn>/tfs/ --collectionname DefaultCollection --projectname '<project>' `
    --auth PAT --work _work --runAsService --windowsLogonAccount '<低權限部署帳號>' --windowsLogonPassword '<…>'
} finally { Remove-Item Env:\VSTS_AGENT_INPUT_TOKEN -ErrorAction SilentlyContinue }
```

   **地端 Server 的 Environment 註冊會自己在 URL 後面接上 collection**。`--url` 只能填到 `/tfs/`，再加上 `--collectionname`。如果填成 `.../tfs/DefaultCollection/`，會變成 `DefaultCollection//DefaultCollection`，並報 `The controller for path ... was not found`（POC F-01）。

   Deployment Group 的替代寫法：把 `--environment --environmentname` 換成 `--deploymentGroup --deploymentGroupName '<dg>'`，可加 `--addDeploymentGroupTags --deploymentGroupTags 'web'`。URL 和 collection 以 ADO 產生的腳本內容為準。

5. 部署帳號的權限依部署腳本需求最小化，例如 IIS 和目錄 ACL。參考 POC 13 的 de-privilege 設計，以及 [gitlab-ado-integration.md §7](gitlab-ado-integration.md)。
6. 確認服務，不要因為安裝 Agent 而重開機：

```powershell
Get-CimInstance Win32_Service |
  Where-Object { $_.Name -like 'vstsagent*' -or $_.Name -like 'azpipelinesagent*' } |
  Select-Object Name, State, StartMode, StartName, PathName
Get-Service | Where-Object { $_.Name -like 'vstsagent*' -or $_.Name -like 'azpipelinesagent*' } |
  Select-Object Name, Status
```

   預期服務是 `Running`、`Automatic`，ADO Environment 顯示 online。若服務未啟動，先用 `Start-Service <serviceName>` 或檢查服務／Agent log；不要先重開機掩蓋註冊或權限問題。若前一步 Windows 功能或更新明確要求重啟，才重啟後再跑同一段查詢。
7. 在 Environment 設 Approval 和 **Exclusive Lock** check（POC G-06）。

## 10. 例行修補（每月）

順序：**ADO 完整備份＋VM checkpoint → Windows 累積更新 → SQL CU → ADO Patch → 檢查 agent 版本**。

| 步驟 | 指令或位置 | 驗證 |
|---|---|---|
| 備份 | Administration Console → Take Full Backup Now | 備份檔時間戳 |
| Windows | `wusa.exe <msu> /quiet /norestart`，然後重開機 | `Get-HotFix` |
| SQL CU | `<CU>.exe /quiet /IAcceptSQLServerLicenseTerms /Action=Patch /InstanceName=SQLEXPRESS` | §5.4 的 `ProductVersion` |
| ADO Patch | 執行 `devopsserverpatchN.exe` | `<exe> CheckInstall`；Admin Console 版本 |
| Agent | §6.5 的 package API | 版本變了就把新 zip 放到 `%ProgramData%\Microsoft\Azure DevOps\Agents`，再從 pool 執行 **Update all agents** |

ADO Patch 沒有簡單的回退方式。失敗時只能**還原備份或 checkpoint**，所以 checkpoint 要在服務停止的狀態下建立，或搭配 ADO 備份一起使用。

## 11. 驗收清單

- [ ] §4.1 的 VM1 檢查結果及 Windows 離線更新後的 OS build／KB 已記錄。
- [ ] Wizard 安裝的 SQL instance 名稱已確認；§5.4 驗證結果已保存。
- [ ] CU11 精靈或命令列回報成功，已完成所需重啟，SQL 查詢顯示 `17.0.5065.9`。
- [ ] CU11 後已重新確認 Full-Text、collation，以及 D:／E: 的資料與 log 路徑。
- [ ] VM1 媒體與準備區核准的 `SHA256SUMS.csv` 相符；所需的簽章已依 §3 驗證。
- [ ] SQL：`17.0.5065.9`、Express、`SQL_Latin1_General_CP1_CI_AS`、FTS=1、資料和 log 路徑在 D:／E:。
- [ ] ADO：Patch 9 `CheckInstall` 顯示已安裝；HTTPS `connectionData` 回 200；匿名存取被拒；憑證鏈驗證通過，不用任何 skip 參數。
- [ ] `Tfs_*` DB 檔在 D:／E:；file cache 在 D:；IIS log 在 E:。
- [ ] §4.3 的 before／after 清單已產生，實際路徑及 C: 例外用途已記錄。
- [ ] 已核對 ADO 實際路徑及 IIS 應用的 physical path；若用了預設 C: 路徑，已記錄原因。Patch 9 已在同規格測試 VM 驗證。
- [ ] Build agent online，服務帳號不是 `NETWORK SERVICE`／`SYSTEM`，也不是 Administrators 成員。
- [ ] Deploy Agent 安裝／註冊後不因 Agent 本身重開機；服務為 Running／Automatic，ADO 顯示 online。若有重開機，原因是 Windows 更新或功能安裝的明確要求，並已記錄。
- [ ] 一次測試 pipeline 走完 build → approval → deploy，並確認 VM1／VM2 在這過程中**沒有任何對外連線**（看防火牆 log）。
- [ ] Scheduled Backups 成功一次，而且在隔離 VM 上還原演練成功。
- [ ] Retention 已設定；DB 容量監控（建議單一 DB 超過 40 GB 就告警）。

## 12. 故障排除

| 現象 | 原因 | 處理 |
|---|---|---|
| Environment agent 註冊報 `controller for path '/tfs/DefaultCollection/...' was not found` | URL 重複接了 collection | `--url https://<fqdn>/tfs/ --collectionname <coll>` |
| Pool agent 用 integrated／negotiate 註冊時報 401 | 4.260 的 negotiate 憑證以 URL prefix 為範圍 | `--url` 改成 server root `https://<fqdn>/tfs`（POC） |
| Run 一直停在 `notStarted` | 只有 1 個 parallel job，前一個 job 還在跑 | 等前一個 job 結束；查 pool 的 job requests |
| Agent 自動更新失敗或嘗試連外 | AT 沒有離線 agent 套件 | 把 zip 放到 `%ProgramData%\Microsoft\Azure DevOps\Agents` |
| TLS 錯誤或延遲 | 不信任內部 CA，或 CRL 連不到 | 匯入 CA、讓 CDP/AIA 在內網可達；**不要關閉驗證** |
| DB 接近 50 GB | Express 的容量上限 | 收緊 retention、清理 artifact，或改用 SQL Standard（見官方 [Upgrade from Express](https://learn.microsoft.com/en-us/azure/devops/server/upgrade/express?view=azure-devops-server)） |
| Search 設定失敗 | 離線環境沒有 JRE | 先跳過 Search；要啟用時，先手動安裝 OpenJDK，再從 Admin Console 設定 |
| 升級或 Patch 時出現 `Package failed`／`PrepareTFSInitialize` `0x80073e80` | ADO 裝在非預設路徑，路徑引號處理有缺陷（社群回報） | 保留安裝 log，還原 checkpoint，回報 Developer Community。不要手動搬動安裝目錄 |
| ADO readiness check 說 collation 不符 | SQL collation 不符合此部署需求 | 依 §5.4 確認實際 instance 與 collation，由 DBA 決定修正方式 |

## 13. 參考

官方：
- [Windows Server 2025 內建 .NET Framework 4.8.1](https://learn.microsoft.com/en-us/dotnet/framework/install/on-windows-and-server#windows-server)
- [如何查詢 .NET Framework Release 值](https://learn.microsoft.com/en-us/dotnet/framework/install/how-to-determine-which-versions-are-installed)
- [Azure DevOps Server 下載（Express EXE／ISO、26H2 RC）](https://learn.microsoft.com/en-us/azure/devops/server/download/azuredevopsserver?view=azure-devops)
- [Release Notes（Patch 1–9、SHA-256）](https://learn.microsoft.com/en-us/azure/devops/server/release-notes/azuredevopsserver?view=azure-devops-server)
- [Patch 驗證：October patches 部落格（`CheckInstall`）](https://devblogs.microsoft.com/devops/october-patches-for-azure-devops-server-4)
- [System requirements（Windows Server 2025/2022、SQL 2025/2022）](https://learn.microsoft.com/en-us/azure/devops/server/requirements?view=azure-devops-server)
- [Install on a single server（Basic/Advanced、File Cache）](https://learn.microsoft.com/en-us/azure/devops/server/install/single-server?view=azure-devops-server)
- [SQL 需求（Database Engine＋Full-Text）](https://learn.microsoft.com/en-us/azure/devops/server/install/sql-server/install-sql-server?view=azure-devops-server)
- [Collation requirements](https://learn.microsoft.com/en-us/azure/devops/server/install/sql-server/collation-requirements?view=azure-devops-server)
- [Scheduled Backups](https://learn.microsoft.com/en-us/azure/devops/server/admin/backup/config-backup-sched-plan?view=azure-devops-server)
- [Search 安裝與離線 JRE](https://learn.microsoft.com/en-us/azure/devops/project/search/install-configure-search?view=azure-devops-server)
- [SQL Server 2025 editions（Express 50 GB／1,410 MB／無 SQL Agent／Full-Text）](https://learn.microsoft.com/en-us/sql/sql-server/editions-and-components-of-sql-server-2025?view=sql-server-ver17)
- [SQL Server 2025 build versions（CU1–CU11）](https://support.microsoft.com/en-us/servicing/sql/sql-server-2025/kb5005684-build-versions)
- [KB5129223 CU11](https://support.microsoft.com/en-us/servicing/sql/sql-server-2025/cumulative-update/kb5129223-cu11)
- [SQL 命令列安裝參數](https://learn.microsoft.com/en-us/sql/database-engine/install-windows/install-sql-server-from-the-command-prompt?view=sql-server-ver17)
- [SQL 2025 硬體／軟體需求（系統碟 6 GB）](https://learn.microsoft.com/en-us/sql/sql-server/install/hardware-and-software-requirements-for-installing-sql-server-2025?view=sql-server-ver17)
- [Agents（離線 agent 套件夾）](https://learn.microsoft.com/en-us/azure/devops/pipelines/agents/agents?view=azure-devops-server)
- [Windows agent（unattended config 參數）](https://learn.microsoft.com/en-us/azure/devops/pipelines/agents/windows-agent?view=azure-devops-server)
- [v5 agent FAQ（Server 目前用 4.x）](https://learn.microsoft.com/en-us/azure/devops/pipelines/agents/v5-agent?view=azure-devops)

社群（非官方，作為風險依據）：
- [Error 0x80073e80 in package PrepareTFSInitialize upgrading Azure DevOps Server not installed in C:\Program Files](https://developercommunity.visualstudio.com/t/Error-0x80073e80-in-package-PrepareTFSIn/10756859)

POC 包（repo 根目錄 ZIP）：
- `CDPOC-CD-20261027-NATIVE-A-CANDIDATE.zip`：`docs/01`（實測版本）、`03`（agent 註冊 URL）、`06`（G-03／G-06／G-15）、`07`（建置階段）、`08`（離線替換清單）、`09`（故障排除）、`12`（Express 5 人）、`13`（agent 降權）。
- `CDPOC-DIRECT-AGENT-FINAL-20261028T050503Z.zip`：`direct-agent/tools/Install-DirectAgent.ps1`（agent package API、hash／簽章驗證、server-root 註冊）。
