# 離線安裝：Azure DevOps Server Express＋SQL Server 2025 Express＋Build／Deploy Agent

> **查核日期：2026-11（官方頁面 2026-11-03／CU11 2026-11-12 版）。**本文是依官方文件＋既有 POC 包（`CDPOC-CD-2026102x*.zip`、`CDPOC-DIRECT-AGENT-FINAL-20261028T050503Z.zip`）整理的安裝程序，**尚未在完全斷網的測試機上整套演練**。標記「⚠ 待實測」的步驟，正式機前必須先在同規格測試 VM 跑過一次並記錄結果。

## 0. 版本結論（先回答「有沒有更新的版本」）

| 元件 | 你們的計畫 | 官方目前狀態 | 建議 |
|---|---|---|---|
| Azure DevOps Server | 「Express 25H2」＋Patch 9 | 官方名稱就是 **Azure DevOps Server**（無年份；「25H2」只是非正式稱呼）。RTW 2025-12-09，**2026-03-13 重新發佈**安裝媒體。**Patch 9（2026-10-13）仍是最新**，官方頁面到 2026-11-03 都還沒有 Patch 10。另有 **26H2 RC（2026-10-27）**，只是 RC 版。 | 用目前下載頁的 Express ISO＋**Patch 9**。**不要用 26H2 RC 上正式環境。** |
| SQL Server | 「SQL Server Express 25H2」＋CU10 | 沒有「25H2」這個名稱，正確是 **SQL Server 2025 (17.x) Express**。CU10 = KB5125471／17.0.5035.5（2026-10-22）。**已有更新的 CU11 = KB5129223／17.0.5065.9（2026-11-12）**。 | 改用 **CU11**。CU 是累積更新，CU11 已包含 CU10 的修正。 |
| Pipelines Agent | — | 目前版 Server 用 **4.x agent**；5.x 官方尚未列為 Server 支援。POC 裝 Patch 9 後，Server 指定的版本是 **4.260.0**。GitHub 上最新的 4.x 是 4.275.0。 | 基線用 **4.260.0**（POC 已和 Patch 9 一起驗過）。4.275.0 要先在測試機驗過再用；**不要用 5.x**。 |

上線前再看一次 Azure DevOps Server Release Notes（有沒有 Patch 10）和 SQL Server 2025 build versions 頁（有沒有 CU12）。媒體入庫時把版本記清楚，**不要只寫「最新版」**。

## 1. 範圍與前提

```text
VM1（Windows Server 2022 或 2025，無外網）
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

- [ ] 主機名稱與網域：**加入網域**還是 **workgroup**？這會影響服務帳號和 agent 的驗證方式。裝完 ADO 再改名或換網域很麻煩，一定要先定。用 §1.1 的 A 指令確認。
- [ ] ADO 的對外 FQDN（例如 `ado.<corp>`）、內部 CA 核發的 HTTPS 憑證（SAN 要包含 FQDN），以及 **CRL/OCSP 在內網連得到**（POC O-10）。
- [x] 磁碟：C: 100 GB／D: 150 GB／E: 150 GB。架構部規定 **C: 不得安裝任何軟體**，所有軟體一律裝在 D:／E:（見 §2）。
- [ ] VM2 的 Deploy Agent 用哪一種模型：Environment VM resource、Classic Deployment Group 或一般 pool 三選一，**不要混用**。用 §1.1 的 B 指令確認。既有紀錄（[gitlab-ado-file-delivery.md](gitlab-ado-file-delivery.md)）寫的是 Environment VM resource `test-deploy-agent`／`SECSVR4-80`。
- [x] 異地備份：**目前暫不做**（使用者決定，2026-11）。這代表 VM1 整台遺失或 E: 損毀時，ADO 資料就無法復原。這是已接受的風險，見 §7。

### 1.1 前置確認指令

只讀取資訊，不會改任何設定。輸出貼回來即可，**不要**貼 `.credentials` 或 `.credentials_rsaparams` 的內容。

**A. VM1（以及 VM2）是網域還是 workgroup**（在該台主機上以一般 PowerShell 執行）：

```powershell
Get-CimInstance Win32_ComputerSystem | Select-Object Name, PartOfDomain, Domain, Workgroup
(Get-CimInstance Win32_OperatingSystem) | Select-Object Caption, Version, OSArchitecture
if ((Get-CimInstance Win32_ComputerSystem).PartOfDomain) { nltest /dsgetdc:$((Get-CimInstance Win32_ComputerSystem).Domain) }
```

| 結果 | 意義 | 對本安裝的影響 |
|---|---|---|
| `PartOfDomain = True` | 已加入網域（`Domain` 欄位是網域名稱） | ADO 服務預設帳號是 `NETWORK SERVICE`；ADO 使用者可以用網域帳號；VM2 的 agent 可以用 Windows 驗證（`negotiate`）或 gMSA 註冊 |
| `PartOfDomain = False` | workgroup（`Workgroup` 欄位） | ADO 服務預設帳號是 `LOCAL SERVICE`；**ADO 使用者必須是 VM1 上的本機帳號**；VM2 的 agent 註冊要用 PAT；沒有 gMSA |

新 VM 如果還沒建好，請直接問架構部「VM1 會不會加入網域、網域名稱是什麼」。

**B. VM2 現有的 Deploy Agent 是哪一種**（在 VM2 上以**系統管理員** PowerShell 執行）：

```powershell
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

## 2. 磁碟配置（C: 不裝軟體）

**架構部的規定：C: 不得安裝任何軟體，一律裝在 D:／E:。**本節把所有「可以指定路徑」的軟體本體與資料都放到 D:／E:。Windows 機制上一定會寫入 C: 的部分，列在本節最後的「例外清單」，**要請架構部書面確認可以接受**。

| 磁碟 | 路徑 | 內容 | 理由 |
|---|---|---|---|
| **D:**（150 GB，應用與資料） | `D:\SQL` | SQL instance 目錄（`INSTANCEDIR`／`INSTALLSQLDATADIR`）：系統 DB、ERRORLOG | 不放 C: |
| | `D:\SQLData` | 使用者 DB 資料檔（`Tfs_Configuration`、`Tfs_<Collection>`）的 `.mdf` | 主要 I/O |
| | `D:\SQLTempDB` | tempdb 資料檔與 log | |
| | `D:\AzureDevOpsServerData\ApplicationTier\_fileCache` | ADO AT 的 file cache | 精靈 Basic 模式預設就放在「剩餘空間最大」的磁碟 |
| | `D:\AzureDevOpsServer`（⚠ 待實測） | ADO 程式本體（含 IIS 網站實體路徑 `Application Tier\Web Services`） | 安裝程式可以選路徑（社群回報 2022.1 裝在 `F:\` 可運作）。**路徑刻意不含空白，結尾也不要加 `\`**，原因見 §6.1 |
| | `D:\Program Files\Microsoft SQL Server`、`D:\Program Files (x86)\Microsoft SQL Server` | SQL 共用元件（`INSTALLSHAREDDIR`／`INSTALLSHAREDWOWDIR`） | 官方參數允許非預設路徑 |
| **E:**（150 GB，log／備份／工作區／媒體） | `E:\SQLLogs` | 使用者 DB 的交易紀錄 `.ldf` | 資料檔和 log 分開放 |
| | `E:\Backup\ADO`（分享為 `\\<VM1>\ADOBackup$`） | ADO Scheduled Backups | ADO 要求備份路徑是 UNC |
| | `E:\Backup\SQL` | SQL 預設備份目錄（`SQLBACKUPDIR`） | 手動或臨時備份用 |
| | `E:\Agents\Build01`（含 `_work`） | Build agent 本體與工作目錄 | 建置 I/O 和大量小檔不會影響 DB 所在的 D: |
| | `E:\Media` | 離線安裝媒體＋`SHA256SUMS.txt`＋入庫紀錄 | 重裝或修補時要用 |
| | `E:\Logs\IIS` | IIS 站台 log | IIS 預設寫到 `C:\inetpub\logs` |

**例外清單：Windows 機制上一定會寫入 C: 的部分（請架構部確認）**

下列項目不是「另外安裝到 C: 的應用程式」，而是作業系統元件，或安裝程式固定會寫的系統位置，任何軟體都無法改路徑：

| 項目 | 位置 | 說明 |
|---|---|---|
| Windows 角色和功能：IIS、.NET Framework 4.8 | `C:\Windows\...` | 屬於 OS 功能，ADO 必須使用 IIS。ADO 自己的網站檔案在 D:；IIS log 會移到 E:（§6.4）。|
| 共用執行元件：VC++ runtime、SQL 的 OLE DB／ODBC driver 等 | `C:\Windows\System32` 等 | SQL 和 ADO 安裝程式會一起安裝，路徑固定 |
| Windows Installer 快取 | `C:\Windows\Installer` | 每個 MSI／MSP 都會留存一份，**每次 SQL CU 都會增加**，數 GB 屬於正常 |
| 登錄檔、服務註冊、開始功能表 | — | 所有軟體都有 |
| SQL 安裝期的暫存空間 | — | 官方要求**即使元件裝到別的磁碟，安裝時系統碟仍要有 ≥ 6 GB 可用空間** |
| ADO 組態 log | `C:\ProgramData\Microsoft\Azure DevOps\Server Configuration\Logs` | 精靈固定寫入的位置，屬於 log，不是程式 |
| 服務帳號的設定檔和 `%TEMP%` | `C:\Windows\ServiceProfiles\...`、`C:\Users\<svc>` | Windows 機制 |
| （選用）離線 agent 套件夾 | `C:\ProgramData\Microsoft\Azure DevOps\Agents` | 官方固定的路徑。如果架構部不同意，就不放這個檔案，改成手動升級 agent（§6.5） |
| （不採用）SSMS、Search／JRE | — | 本 runbook 不安裝。SQL 改用 PowerShell 驗證（§5.3）|

C: 100 GB 足夠容納上述項目。請以 §4 第 8 步的「C: 基線比對」產出清單，給架構部作為**沒有其他軟體裝在 C:** 的證據。

磁碟初始化範例（以管理者身分執行 PowerShell。先用 `Get-Disk` 核對 disk number，**不要照抄數字**）：

```powershell
Get-Disk | Format-Table Number, FriendlyName, Size, PartitionStyle
# 假設 1 = D、2 = E（以實際結果為準）
Initialize-Disk -Number 1 -PartitionStyle GPT
New-Partition -DiskNumber 1 -UseMaximumSize -DriveLetter D | Format-Volume -FileSystem NTFS -NewFileSystemLabel 'DATA'
Initialize-Disk -Number 2 -PartitionStyle GPT
New-Partition -DiskNumber 2 -UseMaximumSize -DriveLetter E | Format-Volume -FileSystem NTFS -NewFileSystemLabel 'LOGBAK'

'D:\SQL','D:\SQLData','D:\SQLTempDB','D:\AzureDevOpsServerData','D:\AzureDevOpsServer',
'E:\SQLLogs','E:\Backup\ADO','E:\Backup\SQL','E:\Agents','E:\Media','E:\Logs\IIS' |
  ForEach-Object { New-Item -ItemType Directory -Force -Path $_ | Out-Null }
```

> SQL 檔案所在的 volume，常見建議是用 64 KB allocation unit（`-AllocationUnitSize 65536`）。但 E: 同時放 agent 工作區（大量小檔），會比較浪費空間。以 Express 的規模，維持預設值即可。

## 3. 離線媒體清單（在可上網的準備區下載）

| # | 檔案 | 官方來源 | 驗證 |
|---|---|---|---|
| M1 | Azure DevOps Server **Express ISO** | [下載頁](https://learn.microsoft.com/en-us/azure/devops/server/download/azuredevopsserver?view=azure-devops) → Azure DevOps Server Express → ISO（`go.microsoft.com/fwlink/?LinkId=2330552`）。**不要拿 RC (26H2) 那一列。** | Authenticode = Microsoft Corporation；記錄 SHA-256 |
| M2 | ADO **Patch 9** | `https://aka.ms/devopsserverpatch9` | SHA-256 = `8860146214BEC8D3BA685F79058EC88B735E4858569FE35477AC364CCFFFF875`（Release Notes 公布值） |
| M3 | SQL Server 2025 **Express** 安裝套件 | [SQL2025-SSEI-Expr.exe](https://www.microsoft.com/en-us/download/details.aspx?id=108836) → **Download Media** → **Express**（SQLEXPR，已含 Full-Text）。2025 版已經沒有另外的「Advanced」套件。 | Authenticode；記錄 SHA-256 |
| M4 | SQL Server 2025 **CU11** | [Update Catalog: KB5129223](https://www.catalog.update.microsoft.com/Search.aspx?q=KB5129223) → `SQLServer2025-KB5129223-x64.exe` | SHA-256 = `7BA23981F036D7E57ECB57EFC9C4C8F09CC53BC93D0949DEC057DF8C34EF9EB6`（KB 頁公布值） |
| M5 | Pipelines Agent **4.260.0** win-x64 | `https://download.agent.dev.azure.com/agent/4.260.0/vsts-agent-win-x64-4.260.0.zip`（或 GitHub release v4.260.0） | SHA-256 = `091C7A0D6D1B87E58194AE4217594A41CED27BCA0260733CF1B8A5DC1880308E`（POC 從 Patch 9 Server 的 agent package API 讀到的值）；解壓後 `bin\Agent.Listener.exe` 的 Authenticode 要是 Valid |
| M6 | 與 VM 相同版本的 Windows Server ISO | 公司授權通路 | 只在 IIS 等功能需要 `-Source` 時才用 |
| M7 | 最新的 Windows Server 累積更新 MSU | Microsoft Update Catalog | 安裝 ADO 前先打 |
| M8 | 內部 CA 根／中繼憑證 | 公司 PKI | 核對指紋 |
| M9（選用） | SSMS 離線 layout、Microsoft OpenJDK 11（啟用 Search 時才需要） | 官方 | 同上 |
| M10（依應用） | 建置工具鏈，例如 VS Build Tools `--layout`、.NET SDK、Node | 官方 | 依應用程式需求；不在本文範圍 |

在準備區執行，入庫後在 VM1 上再執行一次比對：

```powershell
Get-ChildItem E:\Media -Recurse -File -Include *.exe,*.iso,*.zip,*.msu |
  ForEach-Object {
    $sig = Get-AuthenticodeSignature $_.FullName
    [pscustomobject]@{ File=$_.FullName; SHA256=(Get-FileHash $_.FullName -Algorithm SHA256).Hash
                       Signer=$sig.SignerCertificate.Subject; SigStatus=$sig.Status }
  } | Export-Csv E:\Media\SHA256SUMS.csv -NoTypeInformation -Encoding UTF8
```

ISO／zip 檔本身沒有 Authenticode（`SigStatus` 會是 `NotSigned`），這是正常的：以 SHA-256 為準，並在掛載或解壓後驗證裡面的 exe。流程依 POC 文件 08 §8.3：下載 → 驗 hash／簽章 → 掃毒 → 經核准通道帶進內網 → 內網再算一次 hash。

## 4. VM1 主機準備

1. 安裝 Windows Server 2022 或 2025（官方兩者都支援；POC 用 2025 Standard）。先離線套用 M7：`wusa.exe <msu> /quiet /norestart`，然後重開機。
2. 設定**最終的**主機名稱，決定網域或 workgroup，NTP 指向內部時間源。
3. 依 §2 建立磁碟與目錄，把媒體放到 `E:\Media` 並驗證。
4. 把 M8 匯入 `LocalMachine\Root`／`CA`，HTTPS 憑證（含私鑰）匯入 `LocalMachine\My`。
5. IIS：ADO 設定精靈的 readiness check 會自動安裝需要的 IIS 角色。Windows Server 2022/2025 本身就帶有這些功能的 payload，通常不需要 ISO。⚠ 待實測：斷網時如果失敗，就預先裝 `Web-Server` 相關功能，並指定 `-Source wim:<ISO>\sources\install.wim:<index>`。
6. 防火牆：入站只開 **443**（使用者、GitLab、各 agent），不開 1433（SQL 只在本機用）。SSH 22 只在需要 Git over SSH 時才開。
7. **建 VM checkpoint／snapshot**（安裝前的基線）。
8. **C: 基線比對**：安裝前先跑一次，全部裝完（§8 之後）再跑一次。兩份清單的差異就是給架構部的證據。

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

   比對：`Compare-Object (Import-Csv E:\Media\evidence\installed-before.csv) (Import-Csv E:\Media\evidence\installed-after.csv) -Property DisplayName, InstallLocation`。新增項目的 `InstallLocation` 應該都在 D:／E:，或是空白（runtime、driver 類本來就不填這個欄位）。如果出現其他 `C:\` 路徑，要逐項說明。

## 5. SQL Server 2025 Express＋CU11

### 5.1 解壓並準備 ConfigurationFile

```powershell
# M3 下載得到的 Express 套件是自解壓檔
E:\Media\SQL2025\SQLEXPR_x64_ENU.exe /q /x:E:\Media\SQL2025\SQLEXPR   # ⚠ 若參數不被接受，直接執行並選擇解壓路徑
New-Item -ItemType Directory -Force E:\Media\SQL2025\CU | Out-Null
Copy-Item E:\Media\SQL2025\SQLServer2025-KB5129223-x64.exe E:\Media\SQL2025\CU\
```

`E:\Media\SQL2025\ConfigurationFile.ini`（`<VM1>\ado-admin` 要換成實際的安裝／ADO 設定帳號，**不要**直接給整個 `BUILTIN\Administrators`）：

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
; C: 不裝軟體：共用元件也放到 D:（官方只限制 64-bit 共用目錄不能設成 Program Files (x86)，反之亦然）
INSTALLSHAREDDIR="D:\Program Files\Microsoft SQL Server"
INSTALLSHAREDWOWDIR="D:\Program Files (x86)\Microsoft SQL Server"
; ADO 建議的 collation（zh-TW 系統的預設會是 Chinese_Taiwan_Stroke_CI_AS，必須明確覆寫）
SQLCOLLATION="SQL_Latin1_General_CP1_CI_AS"
SQLSVCACCOUNT="NT Service\MSSQL$SQLEXPRESS"
SQLSVCSTARTUPTYPE="Automatic"
FTSVCACCOUNT="NT Service\MSSQLFDLauncher$SQLEXPRESS"
SQLSYSADMINACCOUNTS="<VM1>\ado-admin"
; 只用 Windows 驗證；SQL 只供本機 ADO 透過 shared memory 連線（與 POC 相同）
TCPENABLED="0"
NPENABLED="0"
BROWSERSVCSTARTUPTYPE="Disabled"
SQLTELSVCSTARTUPTYPE="Disabled"
```

Collation 說明：ADO 文件建議用 `SQL_Latin1_General_CP1_CI_AS`；如果用其他 collation，必須是 accent-sensitive、case-insensitive、非 binary。ADO 用 Unicode 欄位，所以中文資料不受影響。**collation 裝完就不能改。**

### 5.2 安裝

```powershell
E:\Media\SQL2025\SQLEXPR\SETUP.EXE /ConfigurationFile=E:\Media\SQL2025\ConfigurationFile.ini
# 安裝 log：先找 D:\Program Files\Microsoft SQL Server\170\Setup Bootstrap\Log\<時間戳>\Summary.txt
#           找不到再找 C:\Program Files\Microsoft SQL Server\170\Setup Bootstrap\Log\（⚠ 待實測：INSTALLSHAREDDIR 改到 D: 後，bootstrap 實際落在哪個磁碟）
```

如果沒有使用 slipstream，或之後要升級 CU：

```powershell
E:\Media\SQL2025\CU\SQLServer2025-KB5129223-x64.exe /quiet /IAcceptSQLServerLicenseTerms /Action=Patch /InstanceName=SQLEXPRESS
```

CU 可能要求重新開機。

### 5.3 驗證（不需要 SSMS 或 sqlcmd）

```powershell
$cn = New-Object System.Data.SqlClient.SqlConnection 'Server=.\SQLEXPRESS;Integrated Security=true;Database=master'
$cn.Open(); $cmd = $cn.CreateCommand()
$cmd.CommandText = @"
SELECT SERVERPROPERTY('ProductVersion') ver, SERVERPROPERTY('Edition') ed, SERVERPROPERTY('Collation') coll,
       FULLTEXTSERVICEPROPERTY('IsFullTextInstalled') fts,
       SERVERPROPERTY('InstanceDefaultDataPath') dataPath, SERVERPROPERTY('InstanceDefaultLogPath') logPath,
       SERVERPROPERTY('InstanceDefaultBackupPath') bakPath
"@
$r = $cmd.ExecuteReader(); $t = New-Object Data.DataTable; $t.Load($r); $cn.Close(); $t | Format-List
```

預期結果：`ver = 17.0.5065.9`、`ed` 含 `Express`、`coll = SQL_Latin1_General_CP1_CI_AS`、`fts = 1`、`dataPath = D:\SQLData\`、`logPath = E:\SQLLogs\`、`bakPath = E:\Backup\SQL`。任一項不符就**不要繼續**裝 ADO。

## 6. Azure DevOps Server Express

### 6.1 安裝程式

1. 建 checkpoint。
2. 掛載 M1 ISO，以管理者身分執行安裝程式，安裝路徑改成 **`D:\AzureDevOpsServer`**。
   - ⚠ 待實測：先在測試 VM 上確認安裝畫面有路徑欄位。如果沒有可改路徑的地方，**先停下來**和架構部討論例外，不要直接裝到 C:。官方文件沒有說明這個選項，只有社群回報可以裝在 `F:\`。
   - **為什麼不用 `D:\Program Files\Azure DevOps Server`**：Developer Community 有人回報，把 ADO 裝在非預設路徑（例如 `F:\Azure DevOps Server 2022`）之後，做**版本升級**時 `PrepareTfs.exe` 會失敗（`0x80073e80`）。原因是帶空白的路徑被加上引號，而結尾的 `\"` 被當成跳脫字元。用「不含空白、結尾不加 `\`」的路徑，應該可以避開這個問題，但這是推論。每月的 Patch 是否受影響未知。**測試 VM 上必須實際套用一次 Patch 9 驗證**。將來升到 26H2 前，也要先在測試機演練。
3. 安裝完成後會開啟 Configuration Center，選 **Start Wizard**。

### 6.2 設定精靈（New Deployment）

能選 **Advanced** 就選 Advanced（可以控制所有欄位）。Express 精靈如果只有 Basic，就逐頁核對下表；精靈沒提供的設定，裝完再依 §6.4 調整。

| 頁面 | 選擇 |
|---|---|
| SQL Server Instance／Database | **Use an existing SQL Server Instance** → `.\SQLEXPRESS`（或 `<VM1>\SQLEXPRESS`）→ **Test**。**不要**選「Install SQL Server Express」，那個選項的版本和離線行為都沒驗證過，資料路徑也無法控制。 |
| Account | 加入網域時預設是 `NT AUTHORITY\NETWORK SERVICE`，workgroup 時預設是 `LOCAL SERVICE`。如果公司有 gMSA 或專用服務帳號規範，在這一頁指定。 |
| Application Tier | 選 **HTTPS**，憑證選內部 CA 核發的那一張，public URL 用最終 FQDN（POC 是 `https://<fqdn>/tfs/`）。File Cache 填 `D:\AzureDevOpsServerData\ApplicationTier\_fileCache`。SSH：不用就關閉。 |
| Search | **先不安裝**。離線時 Search 需要先手動裝 JRE，也會吃記憶體；以後可以從 Administration Console 補裝，index 路徑指定到 D:。 |
| Project Collection | `DefaultCollection`（或公司命名） |
| Review → Readiness Checks → Configure | 全部通過才按 Configure。完成頁按 **Copy Full Path** 保存組態 log 路徑。 |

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
- **確認 DB 檔位置**：重跑 §5.3 的連線，查詢 `SELECT DB_NAME(database_id), physical_name, size*8/1024 MB FROM sys.master_files`。`Tfs_*` 的 `.mdf` 應該在 `D:\SQLData`，`.ldf` 在 `E:\SQLLogs`。
- **IIS log 移到 E:**：

```powershell
Import-Module WebAdministration
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.applicationHost/sites/siteDefaults/logFile' -Name directory -Value 'E:\Logs\IIS'
```

- **file cache 事後搬移**（精靈沒提供這個欄位時）：依官方 [Change the cache location](https://learn.microsoft.com/en-us/azure/devops/server/admin/change-caching-app-tier?view=azure-devops-server)，在 version control 的 `web.config` 加上 `dataDirectory`，給 `TFS_APPTIER_SERVICE_WPG` Modify 權限，再執行 `iisreset`。
- **SMTP**（核准通知用）：在 Administration Console → Alert Settings 填內部 SMTP。
- **Retention**：Project settings → Pipelines → Retention，依保留需求設天數和數量。這是 **50 GB 上限的主要控制手段**。

### 6.5 離線 Agent 套件夾

這個資料夾在 C:（官方固定路徑），是否使用要依架構部的決定：

- **同意作為例外**：把 M5 複製到 AT 的 `%ProgramData%\Microsoft\Azure DevOps\Agents\`（資料夾不存在就自己建）。官方說明：沒有網路的 Server 會用這裡的檔案來更新 agent，之後可以從 pool 執行 **Update all agents**。
- **不同意**：不放這個檔案，並在各 pool 的 Settings 關掉 agent 自動更新。需要升級時，在 D:／E: 用新版 zip 依 §8／§9 **重新註冊 agent**。缺點是：如果某個 task 要求較新的 agent，該 job 會失敗，必須等人手動升級。

不論哪種做法，都要先確認 Server 指定的 agent 版本：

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
6. 在 Environment 設 Approval 和 **Exclusive Lock** check（POC G-06）。

## 10. 例行修補（每月）

順序：**ADO 完整備份＋VM checkpoint → Windows 累積更新 → SQL CU → ADO Patch → 檢查 agent 版本**。

| 步驟 | 指令或位置 | 驗證 |
|---|---|---|
| 備份 | Administration Console → Take Full Backup Now | 備份檔時間戳 |
| Windows | `wusa.exe <msu> /quiet /norestart`，然後重開機 | `Get-HotFix` |
| SQL CU | `<CU>.exe /quiet /IAcceptSQLServerLicenseTerms /Action=Patch /InstanceName=SQLEXPRESS` | §5.3 的 `ProductVersion` |
| ADO Patch | 執行 `devopsserverpatchN.exe` | `<exe> CheckInstall`；Admin Console 版本 |
| Agent | §6.5 的 package API | 版本變了就把新 zip 放到 `%ProgramData%\Microsoft\Azure DevOps\Agents`，再從 pool 執行 **Update all agents** |

ADO Patch 沒有簡單的回退方式。失敗時只能**還原備份或 checkpoint**，所以 checkpoint 要在服務停止的狀態下建立，或搭配 ADO 備份一起使用。

## 11. 驗收清單

- [ ] 媒體 `SHA256SUMS.csv` 在準備區和 VM1 兩邊一致；簽章 Valid。
- [ ] SQL：`17.0.5065.9`、Express、`SQL_Latin1_General_CP1_CI_AS`、FTS=1、資料和 log 路徑在 D:／E:。
- [ ] ADO：Patch 9 `CheckInstall` 顯示已安裝；HTTPS `connectionData` 回 200；匿名存取被拒；憑證鏈驗證通過，不用任何 skip 參數。
- [ ] `Tfs_*` DB 檔在 D:／E:；file cache 在 D:；IIS log 在 E:。
- [ ] §4 第 8 步的 before／after 清單已產生。新增軟體的 `InstallLocation` 都在 D:／E:，其餘 C: 的增加都屬於 §2 的例外清單，並已交給架構部。
- [ ] ADO 實際安裝路徑是 `D:\AzureDevOpsServer`：IIS 站台的 physicalPath 在 D:，而且在測試 VM 上套用 Patch 9 成功。
- [ ] Build agent online，服務帳號不是 `NETWORK SERVICE`／`SYSTEM`，也不是 Administrators 成員。
- [ ] Deploy agent online，掛在正確的 Environment，部署帳號是最小權限。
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
| ADO readiness check 說 collation 不符 | SQL 用了系統預設的 collation | 只能重裝 SQL instance。§5.3 就要擋下這個問題 |

## 13. 參考

官方：
- [Azure DevOps Server 下載（Express EXE/ISO、26H2 RC）](https://learn.microsoft.com/en-us/azure/devops/server/download/azuredevopsserver?view=azure-devops)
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
