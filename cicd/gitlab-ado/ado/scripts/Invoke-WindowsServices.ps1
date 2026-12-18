[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Names,
    [ValidateSet('僅檢查服務狀態','確保服務全部啟動','重新啟動全部服務','僅重新啟動原本運行中的服務','停止全部服務')]
    [string]$Mode = '僅檢查服務狀態',
    [switch]$Confirmed,
    [ValidateSet('視為失敗','警告並跳過')][string]$MissingPolicy = '視為失敗',
    [ValidateRange(1,600)][int]$TimeoutSeconds = 60,
    [ValidateRange(0,60)][int]$StableSeconds = 5,
    [Parameter(Mandatory)][string]$ReportDirectory
)
$ErrorActionPreference = 'Stop'
$startedUtc = [DateTime]::UtcNow
$runTimer = [Diagnostics.Stopwatch]::StartNew()
$readOnly = $Mode -eq '僅檢查服務狀態'
$stopPhase = !$readOnly -and $Mode -ne '確保服務全部啟動'
if ($stopPhase -and !$Confirmed) { throw '請先確認服務中斷風險。' }
$ordered = @($Names.Split(',') | ForEach-Object { $_.Trim() })
$services = @{}
$rows = @{}
$order = 0
foreach ($name in $ordered) {
    if ($name -notmatch '^[\p{L}\p{N}_][\p{L}\p{N}_. $()@-]{0,255}$' -or $name.Contains('$(')) {
        throw '請使用完整服務名稱，以半形逗號分隔。不可有空項、變數或萬用字元。'
    }
    if ($rows.ContainsKey($name)) { throw "服務名稱重複 $name" }
    $rows[$name] = [pscustomobject]@{
        HostName=$env:COMPUTERNAME; Run=$env:BUILD_BUILDID; Mode=$Mode; Name=$name; Order=($order + 1)
        Initial='Unknown'; Target='Running'; Final='Unknown'; Actions=''; DurationSeconds=0; Result='Pending'; Detail=''; Recovery=''
    }
    $order++
}
$null = [IO.Directory]::CreateDirectory($ReportDirectory)
$timeout = [TimeSpan]::FromSeconds($TimeoutSeconds)

function Test-ServicePlan($row, $service) {
    if ($row.Name -match '^(vstsagent|azagent|azurepipelinesagent)(\.|$)' -or
        $service.DisplayName -match '^(Azure Pipelines Agent|VSTS Agent|Azure DevOps Agent)') {
        throw '禁止操作部署代理程式。'
    }
    if ($row.Initial -notin 'Running','Stopped') { throw "請先確認狀態 $($row.Initial)" }
    if ($stopPhase -and $row.Initial -eq 'Running') {
        if (!$service.CanStop) { throw '服務不允許停止。' }
        foreach ($dependent in $service.DependentServices) {
            if ($dependent.Status -eq 'Stopped') { continue }
            if (!$services.ContainsKey($dependent.ServiceName) -or $positions[$row.Name] -ge $positions[$dependent.ServiceName]) {
                throw "相依服務 $($dependent.ServiceName) 仍在運行，請放在本服務之後。"
            }
        }
    }
    if ($row.Target -ne 'Running' -or (!$stopPhase -and $row.Initial -eq 'Running')) { return }
    if ($service.StartType -eq 'Disabled') { throw '服務已停用，無法啟動。' }
    foreach ($required in $service.ServicesDependedOn) {
        $key = $required.ServiceName
        if ($services.ContainsKey($key)) {
            if ($rows[$key].Target -ne 'Running' -or $positions[$key] -ge $positions[$row.Name]) {
                throw "請確認前置服務 $key 的目標狀態及順序。"
            }
        } elseif ($required.Status -ne 'Running') { throw "清單外的前置服務 $key 未啟動。" }
    }
}

function Set-ServiceState($row, $service, $target) {
    $service.Refresh()
    if ($service.Status -eq $target) { return }
    $timer = [Diagnostics.Stopwatch]::StartNew()
    Write-Host "[$($row.Name)] $($service.Status) → $target"
    if ($target -eq 'Stopped') {
        if ($row.Initial -ne 'Running' -and $stopPhase) { throw '預檢後狀態改變，請重新確認。' }
        if ($service.Status -ne 'Running') { throw "無法停止 $($service.Status)" }
        # ServiceController.Stop() on .NET Framework recursively stops dependents.
        $row.Actions += 'Stop '
        $output = & "$env:SystemRoot\System32\sc.exe" stop $row.Name
        if ($LASTEXITCODE -ne 0) { throw "停止失敗 $output" }
    } else {
        if ($service.Status -ne 'Stopped') { throw "無法啟動 $($service.Status)" }
        foreach ($required in $service.ServicesDependedOn) {
            if ($required.Status -ne 'Running') { throw "前置服務 $($required.ServiceName) 未運行。" }
        }
        $row.Actions += 'Start '
        $service.Start()
    }
    $remaining = $timeout - $timer.Elapsed
    if ($remaining.Ticks -le 0) { throw '操作逾時。' }
    $service.WaitForStatus($target, $remaining)
    if ($target -eq 'Running') {
        for ($i=0; $i -lt $StableSeconds; $i++) {
            Start-Sleep -Seconds 1
            $service.Refresh()
            if ($service.Status -ne 'Running') { throw '觀察期間服務停止。' }
        }
    }
    $row.DurationSeconds = [math]::Round(([double]$row.DurationSeconds) + $timer.Elapsed.TotalSeconds, 1)
    Write-Host "[$($row.Name)] $target ($($timer.Elapsed.TotalSeconds.ToString('0.0'))s)"
}

Write-Host "主機 $env:COMPUTERNAME  帳號 $env:USERDOMAIN\$env:USERNAME  $Mode"
$positions = @{}
$completed = $false
try {
    foreach ($name in $ordered) {
        $positions[$name] = $positions.Count
        $row = $rows[$name]
        try {
            $service = Get-Service -Name $name -ErrorAction Stop
            if ($service.ServiceName -ne $name) { throw '服務名稱不符。' }
            $services[$name] = $service
            $row.Initial = [string]$service.Status
            if ($Mode -eq '停止全部服務') { $row.Target = 'Stopped' }
            if ($Mode -eq '僅重新啟動原本運行中的服務') { $row.Target = $row.Initial }
            Write-Host "[預檢] $name $($row.Initial)"
        } catch {
            $row.Detail = $_.Exception.Message
            $row.Result = 'Failed'
            if ($_.FullyQualifiedErrorId -like 'NoServiceFoundForGivenName,*' -and $MissingPolicy -eq '警告並跳過') {
                $row.Result = 'Skipped'
                Write-Host "##vso[task.logissue type=warning]找不到服務 $name，已跳過。"
            }
        }
    }
    $active = @($ordered | Where-Object { $services.ContainsKey($_) })
    if (!$active.Count) { throw '沒有可處理的服務。' }
    if (!$readOnly) {
        foreach ($name in $active) {
            try { Test-ServicePlan $rows[$name] $services[$name] }
            catch { $rows[$name].Result = 'Failed'; $rows[$name].Detail = $_.Exception.Message }
        }
        if ($rows.Values.Result -contains 'Failed') { throw '預檢未通過，未變更任何服務。' }
        try {
            if ($stopPhase) {
                for ($i=$active.Count-1; $i -ge 0; $i--) {
                    $name = $active[$i]
                    if ($rows[$name].Initial -eq 'Running') { Set-ServiceState $rows[$name] $services[$name] 'Stopped' }
                }
            }
            foreach ($name in $active) {
                if ($rows[$name].Target -eq 'Running') { Set-ServiceState $rows[$name] $services[$name] 'Running' }
            }
        } catch {
            $rows[$name].Result = 'Failed'
            $rows[$name].Detail = $_.Exception.Message
            throw
        }
    }
    $completed = $true
} finally {
    $report = foreach ($name in $ordered) {
        $row = $rows[$name]
        if ($services.ContainsKey($name)) {
            try {
                $services[$name].Refresh()
                $row.Final = [string]$services[$name].Status
            } catch { $row.Detail += " $($_.Exception.Message)"; $row.Result = 'Failed' }
            if ($row.Result -eq 'Pending') {
                if (!$completed) { $row.Result = 'Aborted' }
                elseif ($row.Final -ne $row.Target -or ($readOnly -and $row.Initial -ne 'Running')) { $row.Result = 'Failed' }
                else { $row.Result = 'Passed' }
            }
            if ((!$completed -or $row.Result -eq 'Failed') -and $row.Initial -ne $row.Final) { $row.Recovery = "請核對原始狀態 $($row.Initial)" }
        }
        Write-Host "[$($row.Result)] $name $($row.Initial) → $($row.Final) $($row.Detail) $($row.Recovery)"
        $row
    }
    $finishedUtc = [DateTime]::UtcNow
    $reportRows = @($report)
    $metadata = [pscustomobject]@{
        SchemaVersion = 1
        HostName = $env:COMPUTERNAME
        EnvironmentName = $env:ENVIRONMENT_NAME
        ResourceName = $env:ENVIRONMENT_RESOURCENAME
        Run = $env:BUILD_BUILDID
        BuildNumber = $env:BUILD_BUILDNUMBER
        Mode = $Mode
        StartedUtc = $startedUtc.ToString('o')
        FinishedUtc = $finishedUtc.ToString('o')
        DurationSeconds = [math]::Round($runTimer.Elapsed.TotalSeconds, 1)
    }
    $document = [pscustomobject]@{ SchemaVersion = 1; Metadata = $metadata; Services = $reportRows }
    $reportRows | Export-Csv (Join-Path $ReportDirectory 'service-report.csv') -Encoding UTF8 -NoTypeInformation
    $document | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $ReportDirectory 'service-report.json') -Encoding UTF8
    $reportRows | Group-Object Result | ForEach-Object { Write-Host "$($_.Name) $($_.Count)" }
}
if ($rows.Values.Result -contains 'Failed') { throw '服務檢查失敗，請查看各服務狀態。' }
