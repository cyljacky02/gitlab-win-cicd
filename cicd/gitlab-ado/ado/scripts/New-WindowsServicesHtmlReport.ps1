[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$InputDirectory,
    [Parameter(Mandatory)][string]$OutputDirectory,
    [string]$EnvironmentName = '',
    [string]$TargetMode = '',
    [string]$RequestedVm = '-',
    [string]$RequestedTags = '-',
    [string]$Operation = '',
    [string]$RunId = '',
    [string]$RequestedBy = ''
)
$ErrorActionPreference = 'Stop'

function Get-ReportProperty {
    param([object]$Object, [string]$Name, [string]$Default = '')
    if ($null -ne $Object) {
        $property = $Object.PSObject.Properties[$Name]
        if ($null -ne $property -and $null -ne $property.Value) {
            if ($property.Value -is [DateTime]) { return $property.Value.ToUniversalTime().ToString('o') }
            return [string]$property.Value
        }
    }
    return $Default
}

function Get-ReportNumber {
    param([object]$Object, [string]$Name)
    $value = Get-ReportProperty $Object $Name '0'
    $number = 0.0
    if ([double]::TryParse($value, [Globalization.NumberStyles]::Float,
            [Globalization.CultureInfo]::InvariantCulture, [ref]$number)) { return $number }
    return 0.0
}

function Convert-ServiceRow {
    param([object]$Row, [int]$FallbackOrder)
    $order = Get-ReportNumber $Row 'Order'
    if (!$order) { $order = $FallbackOrder }
    [pscustomobject][ordered]@{
        order = [int]$order
        name = Get-ReportProperty $Row 'Name'
        initial = Get-ReportProperty $Row 'Initial' 'Unknown'
        target = Get-ReportProperty $Row 'Target' 'Running'
        final = Get-ReportProperty $Row 'Final' 'Unknown'
        actions = (Get-ReportProperty $Row 'Actions').Trim()
        durationSeconds = Get-ReportNumber $Row 'DurationSeconds'
        result = Get-ReportProperty $Row 'Result' 'Unknown'
        detail = (Get-ReportProperty $Row 'Detail').Trim()
        recovery = (Get-ReportProperty $Row 'Recovery').Trim()
    }
}

function Get-Status {
    param([object[]]$Rows)
    if (!$Rows -or !$Rows.Count) { return 'MISSING' }
    $results = @($Rows | ForEach-Object { $_.result })
    if ($results -contains 'Failed' -or $results -contains 'Aborted') { return 'FAIL' }
    if ($results -contains 'Skipped' -and !($results -contains 'Passed')) { return 'FAIL' }
    if ($results -contains 'Skipped' -or $results -contains 'Unknown') { return 'WARN' }
    if ($results -contains 'Passed' -and ($results | Where-Object { $_ -ne 'Passed' }).Count -eq 0) { return 'PASS' }
    return 'WARN'
}

function Get-Count {
    param([object[]]$Rows, [string]$Result)
    return @($Rows | Where-Object { $_.result -eq $Result }).Count
}

$null = [IO.Directory]::CreateDirectory($OutputDirectory)
$documents = New-Object System.Collections.Generic.List[object]
$parseErrors = New-Object System.Collections.Generic.List[object]
$inputFiles = @()
if (Test-Path -LiteralPath $InputDirectory -PathType Container) {
    $inputFiles = @(Get-ChildItem -LiteralPath $InputDirectory -Recurse -File -Filter 'service-report.json' -ErrorAction SilentlyContinue)
}

foreach ($file in $inputFiles) {
    try {
        $document = Get-Content -LiteralPath $file.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
        $hasServices = $null -ne $document.PSObject.Properties['Services']
        if ($hasServices) {
            $metadata = $document.Metadata
            $rows = @($document.Services)
        } else {
            # Accept reports produced before the HTML report version as well.
            $metadata = if (@($document).Count) { @($document)[0] } else { $null }
            $rows = @($document)
        }
        $resource = Get-ReportProperty $metadata 'ResourceName'
        $hostName = Get-ReportProperty $metadata 'HostName' $resource
        if (!$resource) { $resource = $hostName }
        if (!$resource -or !$rows.Count) { throw '缺少 VM 名稱或服務資料。' }
        if ($env:BUILD_BUILDID -and $env:REPORT_DEPLOYMENT_RESULT -and $metadata.Run -ne $env:BUILD_BUILDID) { throw '執行編號不符。' }
        $normalizedRows = @()
        $index = 1
        foreach ($row in $rows) {
            $normalizedRows += Convert-ServiceRow $row $index
            $index++
        }
        $documents.Add([pscustomobject]@{
            source = $file.FullName.Substring($InputDirectory.Length).TrimStart('\','/')
            metadata = [pscustomobject][ordered]@{
                hostName = $hostName
                resourceName = $resource
                environmentName = Get-ReportProperty $metadata 'EnvironmentName' $EnvironmentName
                run = Get-ReportProperty $metadata 'Run' $RunId
                buildNumber = Get-ReportProperty $metadata 'BuildNumber' $RunId
                mode = Get-ReportProperty $metadata 'Mode' $Operation
                startedUtc = Get-ReportProperty $metadata 'StartedUtc'
                finishedUtc = Get-ReportProperty $metadata 'FinishedUtc'
                durationSeconds = Get-ReportNumber $metadata 'DurationSeconds'
            }
            services = @($normalizedRows)
        })
    } catch {
        $parseErrors.Add([pscustomobject]@{ file = $file.FullName; error = $_.Exception.Message })
    }
}

$machines = New-Object System.Collections.Generic.List[object]
$machineMap = @{}
foreach ($document in $documents) {
    $metadata = $document.metadata
    $key = $metadata.resourceName
    if (!$machineMap.ContainsKey($key)) {
        $machine = [pscustomobject][ordered]@{
            hostName = $metadata.hostName
            resourceName = $metadata.resourceName
            environmentName = $metadata.environmentName
            run = $metadata.run
            mode = $metadata.mode
            startedUtc = $metadata.startedUtc
            finishedUtc = $metadata.finishedUtc
            durationSeconds = $metadata.durationSeconds
            services = @()
            source = $document.source
            status = 'MISSING'
        }
        $machineMap[$key] = $machine
        $machines.Add($machine)
    } else {
        $machine = $machineMap[$key]
        if ($machine.finishedUtc -ge $metadata.finishedUtc) { continue }
        $machine.hostName = $metadata.hostName
        $machine.source = $document.source
        $machine.startedUtc = $metadata.startedUtc
        $machine.finishedUtc = $metadata.finishedUtc
        $machine.durationSeconds = $metadata.durationSeconds
    }
    $machine.services = $document.services
    $machine.status = Get-Status $machine.services
}

if ($TargetMode -eq '指定單台 VM' -and $RequestedVm -and $RequestedVm -ne '-') {
    $received = @($machines | Where-Object { $_.resourceName -ieq $RequestedVm })
    if (!$received.Count) {
        $missing = [pscustomobject][ordered]@{
            hostName = ''
            resourceName = $RequestedVm
            environmentName = $EnvironmentName
            run = $RunId
            mode = $Operation
            startedUtc = ''
            finishedUtc = ''
            durationSeconds = 0
            services = @()
            source = ''
            status = 'MISSING'
        }
        $machines.Add($missing)
    }
}

$machineRows = @($machines.ToArray() | Sort-Object resourceName)
$allServices = @($machineRows | ForEach-Object { $_.services } | Where-Object { $null -ne $_ })
$machineStatuses = @($machineRows | ForEach-Object { $_.status })
$multiTarget = $TargetMode -ne '指定單台 VM'
$overallStatus = 'PASS'
if ($machineStatuses -contains 'FAIL' -or $parseErrors.Count) { $overallStatus = 'FAIL' }
elseif (!$documents.Count -or $machineStatuses -contains 'MISSING') { $overallStatus = 'MISSING' }
elseif ($env:REPORT_DEPLOYMENT_RESULT -in 'Failed','Canceled','Skipped') { $overallStatus = 'FAIL' }
elseif ($machineStatuses -contains 'WARN' -or $env:REPORT_DEPLOYMENT_RESULT -eq 'SucceededWithIssues') { $overallStatus = 'WARN' }
elseif ($multiTarget) { $overallStatus = 'UNVERIFIED' }

$summary = [pscustomobject][ordered]@{
    status = $overallStatus
    vmReports = $documents.Count
    vmTotal = $machines.Count
    vmPass = @($machines | Where-Object { $_.status -eq 'PASS' }).Count
    vmFail = @($machines | Where-Object { $_.status -eq 'FAIL' }).Count
    vmWarn = @($machines | Where-Object { $_.status -eq 'WARN' }).Count
    vmMissing = if ($multiTarget) { $null } else { @($machines | Where-Object { $_.status -eq 'MISSING' }).Count }
    servicesTotal = $allServices.Count
    servicesPassed = Get-Count $allServices 'Passed'
    servicesFailed = Get-Count $allServices 'Failed'
    servicesSkipped = Get-Count $allServices 'Skipped'
    servicesAborted = Get-Count $allServices 'Aborted'
    parseErrors = $parseErrors.Count
}

$context = [pscustomobject][ordered]@{
    environmentName = $EnvironmentName
    operation = $Operation
    targetMode = $TargetMode
    requestedVm = $RequestedVm
    requestedTags = $RequestedTags
    deploymentResult = $env:REPORT_DEPLOYMENT_RESULT
    requestedBy = $RequestedBy
    runId = $RunId
    generatedUtc = [DateTime]::UtcNow.ToString('o')
    collectionNote = if ($TargetMode -eq '指定單台 VM') {
        '指定單台 VM 可判斷未回報；環境全部或標籤篩選只統計已回傳報告的 VM。'
    } else {
        'ADO 未提供本次匹配的完整 VM 清單。本報告只統計已回傳的 VM，因此即使已回報項目全部通過，整體結果仍標示 UNVERIFIED。請用 ADO Deployment Job 確認目標 VM 是否都有執行。'
    }
}

$reportData = [pscustomobject][ordered]@{
    schemaVersion = 1
    context = $context
    summary = $summary
    machines = $machineRows
    parseErrors = @($parseErrors.ToArray())
}

$summaryRows = @(
    foreach ($machine in $machineRows) {
    [pscustomobject][ordered]@{
        ResourceName = $machine.resourceName
        HostName = $machine.hostName
        Status = $machine.status
        Services = @($machine.services).Count
        Passed = Get-Count $machine.services 'Passed'
        Failed = Get-Count $machine.services 'Failed'
        Skipped = Get-Count $machine.services 'Skipped'
        Aborted = Get-Count $machine.services 'Aborted'
        DurationSeconds = $machine.durationSeconds
        SourceReport = $machine.source
    }
    }
)
$csvPath = Join-Path $OutputDirectory 'summary.csv'
if ($summaryRows.Count) {
    $summaryRows | Export-Csv $csvPath -NoTypeInformation -Encoding UTF8
} else {
    [IO.File]::WriteAllText($csvPath, 'ResourceName,HostName,Status,Services,Passed,Failed,Skipped,Aborted,DurationSeconds,SourceReport' + "`r`n", [Text.UTF8Encoding]::new($true))
}
$json = $reportData | ConvertTo-Json -Depth 12
Set-Content -LiteralPath (Join-Path $OutputDirectory 'summary.json') -Value $json -Encoding UTF8

$jsonForHtml = $json.Replace('&', '\u0026').Replace('<', '\u003c').Replace('>', '\u003e')
$html = @'
<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Windows 服務執行報告</title>
<style>
:root{font-family:"Segoe UI","Microsoft JhengHei",system-ui,sans-serif;color:#17212b;background:#f4f7f9;--ink:#17212b;--muted:#667582;--rule:#d9e1e6;--surface:#fff;--wash:#edf6f5;--accent:#087f78;--accent-dark:#06635e;--pass:#16734b;--pass-bg:#e8f5ee;--warn:#946200;--warn-bg:#fff5da;--fail:#b42318;--fail-bg:#fdecea;--missing:#566575;--missing-bg:#eef1f4}*{box-sizing:border-box}body{margin:0;color:var(--ink);font:14px/1.55 "Segoe UI","Microsoft JhengHei",system-ui,sans-serif}button,input,select{font:inherit;color:inherit}.topbar{background:#fff;border-bottom:1px solid var(--rule)}.topbar-inner,.page{width:min(1360px,calc(100% - 48px));margin:auto}.topbar-inner{height:58px;display:flex;align-items:center;gap:12px}.mark{width:10px;height:28px;background:var(--accent);display:inline-block}.product{font-size:13px;font-weight:700;letter-spacing:.08em;color:var(--accent-dark);text-transform:uppercase}.run-label{border-left:1px solid var(--rule);padding-left:12px;color:var(--muted);font-size:13px}.page{padding:42px 0 80px}.eyebrow{font-size:11px;letter-spacing:.13em;font-weight:700;color:var(--accent-dark);text-transform:uppercase}.hero{display:flex;justify-content:space-between;align-items:flex-end;gap:24px;border-bottom:1px solid var(--rule);padding-bottom:26px}.hero h1{margin:8px 0 5px;font-size:32px;line-height:1.2;letter-spacing:-.03em}.hero p{margin:0;color:var(--muted);max-width:720px}.hero-status{min-width:130px;text-align:right}.status{display:inline-flex;align-items:center;justify-content:center;border-radius:999px;padding:4px 10px;font-size:11px;font-weight:800;letter-spacing:.06em}.status-pass{color:var(--pass);background:var(--pass-bg)}.status-warn{color:var(--warn);background:var(--warn-bg)}.status-fail{color:var(--fail);background:var(--fail-bg)}.status-missing{color:var(--missing);background:var(--missing-bg)}.status-unknown{color:var(--missing);background:var(--missing-bg)}.status-unverified{color:#485a6a;background:#e8edf1}.status-label{display:block;margin-top:7px;color:var(--muted);font-size:12px}.context{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1px;background:var(--rule);border:1px solid var(--rule);margin-top:24px}.context div{background:var(--surface);padding:13px 16px}.context dt{font-size:11px;color:var(--muted);margin-bottom:3px}.context dd{margin:0;font-weight:600;overflow-wrap:anywhere}.summary{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:1px;background:var(--rule);border:1px solid var(--rule);margin-top:30px}.metric{background:var(--surface);padding:16px}.metric strong{display:block;font-size:24px;line-height:1.1;letter-spacing:-.03em}.metric span{display:block;color:var(--muted);font-size:12px;margin-top:5px}.metric.alert strong{color:var(--fail)}.metric.good strong{color:var(--pass)}.section{margin-top:38px}.section-head{display:flex;align-items:baseline;justify-content:space-between;gap:16px;border-bottom:2px solid var(--ink);padding-bottom:9px}.section h2{font-size:19px;margin:0;letter-spacing:-.02em}.section-count{font-size:12px;color:var(--muted)}.toolbar{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:14px 0}.toolbar input,.toolbar select,.toolbar button{border:1px solid var(--rule);background:var(--surface);border-radius:5px;padding:8px 10px}.toolbar input{min-width:250px;flex:1}.toolbar button{cursor:pointer}.toolbar button:hover{border-color:var(--accent);color:var(--accent-dark);background:var(--wash)}.toolbar input:focus-visible,.toolbar select:focus-visible,.toolbar button:focus-visible{outline:3px solid #84cbc5;outline-offset:2px}.machines{display:grid;gap:9px}.machine{border:1px solid var(--rule);background:var(--surface)}.machine[open]{border-color:#a7cfcc}.machine summary{display:flex;align-items:center;gap:12px;list-style:none;cursor:pointer;padding:13px 16px}.machine summary::-webkit-details-marker{display:none}.machine summary:before{content:"+";display:inline-grid;place-items:center;width:18px;height:18px;border:1px solid var(--rule);border-radius:3px;color:var(--accent);font-weight:700}.machine[open] summary:before{content:"−"}.machine-name{font-weight:700;min-width:170px;overflow-wrap:anywhere}.machine-host{color:var(--muted);font-size:12px;flex:1;overflow-wrap:anywhere}.machine-meta{display:flex;gap:10px;align-items:center;color:var(--muted);font-size:12px}.machine-content{border-top:1px solid var(--rule);padding:0 16px 15px;overflow:auto}.machine-note{margin:13px 0 8px;color:var(--fail);font-size:13px}.service-table{width:100%;border-collapse:collapse;min-width:700px;font-size:13px}.service-table th{text-align:left;background:#f5f8fa;color:var(--muted);font-size:11px;font-weight:700;letter-spacing:.04em;text-transform:uppercase}.service-table td,.service-table th{border-bottom:1px solid var(--rule);padding:9px 8px;vertical-align:top}.service-table td:first-child,.service-table th:first-child{width:40px;color:var(--muted)}.service-table td:last-child{max-width:360px;overflow-wrap:anywhere}.empty{border:1px dashed #aab8c1;background:#fff;padding:30px;text-align:center;color:var(--muted)}.notice{margin-top:24px;border-left:3px solid var(--accent);background:var(--wash);padding:12px 15px;color:#315c59}.errors{border-left-color:var(--fail);background:var(--fail-bg);color:#6e241e}.footer{margin-top:36px;color:var(--muted);font-size:12px} @media(max-width:900px){.summary{grid-template-columns:repeat(4,1fr)}.context{grid-template-columns:repeat(2,1fr)}.hero{display:block}.hero-status{text-align:left;margin-top:17px}}@media(max-width:560px){.topbar-inner,.page{width:min(100% - 28px,1360px)}.page{padding-top:27px}.summary{grid-template-columns:repeat(2,1fr)}.context{grid-template-columns:1fr}.hero h1{font-size:27px}.machine summary{flex-wrap:wrap}.machine-name{min-width:0}.machine-host{flex-basis:100%;padding-left:30px}.machine-meta{margin-left:auto}.toolbar input{min-width:100%}}@media print{body{background:#fff}.topbar{display:none}.page{width:100%;padding:0}.hero{padding-top:0}.toolbar,.section-count{display:none}.machine{break-inside:avoid}.machine:not([open]) .machine-content{display:block}.machine summary:before{display:none}.summary,.context{break-inside:avoid}}
.machine{min-width:0}.machine-meta{flex-wrap:wrap}.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
@media print{.service-table{min-width:0;table-layout:fixed}.service-table td,.service-table th{overflow-wrap:anywhere;padding:4px}.machine-content{overflow:visible}.machine{break-inside:auto}tr{break-inside:avoid}}
</style>
</head>
<body>
<header class="topbar"><div class="topbar-inner"><span class="mark" aria-hidden="true"></span><span class="product">CICD Automation</span><span class="run-label">Windows Services / Execution Report</span></div></header>
<main class="page">
<section class="hero">
  <div><div class="eyebrow">Operational report</div><h1>Windows 服務執行報告</h1><p id="hero-description">正在載入報告資料…</p></div>
  <div class="hero-status"><span id="overall-status" class="status status-missing">MISSING</span><span id="overall-label" class="status-label">整體結果</span></div>
</section>
<dl id="context" class="context"></dl>
<section class="summary" aria-label="整體摘要">
  <div class="metric"><strong id="vm-reports">0</strong><span>收到的原始報告</span></div>
  <div class="metric"><strong id="vm-total">0</strong><span>列入統計的 VM</span></div>
  <div class="metric good"><strong id="vm-pass">0</strong><span>VM 通過</span></div>
  <div class="metric alert"><strong id="vm-fail">0</strong><span>VM 失敗</span></div>
  <div class="metric"><strong id="vm-warn">0</strong><span>VM 警告</span></div>
  <div class="metric"><strong id="vm-missing">0</strong><span>VM 未回報</span></div>
  <div class="metric"><strong id="services-total">0</strong><span>服務總數</span></div>
  <div class="metric good"><strong id="services-passed">0</strong><span>服務通過</span></div>
  <div class="metric alert"><strong id="services-failed">0</strong><span>服務失敗</span></div>
  <div class="metric"><strong id="services-skipped">0</strong><span>服務跳過</span></div>
  <div class="metric alert"><strong id="services-aborted">0</strong><span>服務中止</span></div>
  <div class="metric"><strong id="parse-error-count">0</strong><span>報告解析錯誤</span></div>
</section>
<section class="section">
  <div class="section-head"><h2>VM 執行概況</h2><span id="visible-count" class="section-count"></span></div>
  <div class="toolbar"><label class="sr-only" for="search">搜尋 VM 或服務</label><input id="search" type="search" placeholder="搜尋 VM 或服務名稱" autocomplete="off"><label class="sr-only" for="status-filter">篩選結果</label><select id="status-filter"><option value="ALL">全部結果</option><option value="PASS">通過</option><option value="WARN">警告</option><option value="FAIL">失敗</option><option value="MISSING">未回報</option></select><button id="issues" type="button" aria-pressed="false">只看異常服務</button><button id="print" type="button">列印 / PDF</button><button id="expand-all" type="button">全部展開</button><button id="collapse-all" type="button">全部收合</button></div>
  <div id="machines" class="machines"></div><div id="empty" class="empty" hidden>沒有符合目前搜尋或篩選條件的 VM。</div>
</section>
<section id="notes" class="notice"><strong>報告說明</strong><div id="collection-note"></div></section>
<section id="parse-errors" class="notice errors" hidden><strong>報告收集問題</strong><ul id="parse-error-list"></ul></section>
<div class="footer">此頁面為單一離線 HTML，資料來源為本次 Pipeline 各 VM 上傳的服務報告。</div>
</main>
<script id="report-data" type="application/json">__REPORT_DATA__</script>
<script>
(function(){
  'use strict';
  var data=JSON.parse(document.getElementById('report-data').textContent), summary=data.summary||{}, context=data.context||{};
  var machines=data.machines||[], machineRoot=document.getElementById('machines'), empty=document.getElementById('empty');
  function value(v){return v===null||v===undefined?'':String(v)}
  function esc(v){return value(v).replace(/[&<>"']/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]})}
  function statusClass(s){return 'status-'+value(s).toLowerCase()}
  function badge(s){return '<span class="status '+statusClass(s)+'">'+esc(s)+'</span>'}
  function serviceStatus(r){return r==='Passed'?'PASS':(r==='Skipped'?'WARN':(r==='Failed'||r==='Aborted'?'FAIL':'WARN'))}
  function set(id,v){var e=document.getElementById(id);if(e)e.textContent=value(v)}
  set('overall-status',summary.status||'MISSING'); document.getElementById('overall-status').className='status '+statusClass(summary.status||'MISSING');
  var multi=context.targetMode!=='指定單台 VM';
  set('overall-label',summary.status==='UNVERIFIED'?'目標 VM 清單未核對':(summary.status==='MISSING'?'缺少 VM 報告':'整體結果'));
  set('vm-reports',summary.vmReports);set('vm-total',summary.vmTotal);set('vm-pass',summary.vmPass);set('vm-fail',summary.vmFail);set('vm-warn',summary.vmWarn);set('vm-missing',multi?'未知':summary.vmMissing);set('services-total',summary.servicesTotal);set('services-passed',summary.servicesPassed);set('services-failed',summary.servicesFailed);set('services-skipped',summary.servicesSkipped);set('services-aborted',summary.servicesAborted);set('parse-error-count',summary.parseErrors);
  document.getElementById('hero-description').textContent=(context.environmentName||'未指定環境')+' · '+(context.operation||'未指定操作')+' · '+(context.runId||'未指定執行編號');
  var contextItems=[['環境',context.environmentName],['操作模式',context.operation],['執行範圍',context.targetMode],['目標',context.requestedVm!=='-'?context.requestedVm:(context.requestedTags!=='-'?context.requestedTags:'全部 VM')],['執行人員',context.requestedBy],['執行編號',context.runId],['產生時間（UTC）',context.generatedUtc.slice(0,19).replace('T',' ')],['部署結果',context.deploymentResult]];
  document.getElementById('context').innerHTML=contextItems.map(function(item){return '<div><dt>'+esc(item[0])+'</dt><dd>'+esc(item[1]||'—')+'</dd></div>'}).join('');
  document.getElementById('collection-note').textContent=context.collectionNote||'';
  if((data.parseErrors||[]).length){var errorRoot=document.getElementById('parse-error-list');errorRoot.innerHTML=data.parseErrors.map(function(e){return '<li>'+esc(e.file)+': '+esc(e.error)+'</li>'}).join('');document.getElementById('parse-errors').hidden=false}
  function contains(machine,q){if(!q)return true;var text=value(machine.resourceName)+' '+value(machine.hostName);(machine.services||[]).forEach(function(s){text+=' '+value(s.name)+' '+value(s.detail)});return text.toLowerCase().indexOf(q.toLowerCase())>=0}
  var issues=document.getElementById('issues'), issuesOnly=false;
  issues.onclick=function(){issuesOnly=!issuesOnly;issues.setAttribute('aria-pressed',String(issuesOnly));issues.textContent=issuesOnly?'顯示所有服務':'只看異常服務';render()};
  document.getElementById('print').onclick=function(){window.print()};
  var closed=[];
  window.addEventListener('beforeprint',function(){closed=Array.from(document.querySelectorAll('.machine:not([open])'));closed.forEach(function(e){e.open=true})});
  window.addEventListener('afterprint',function(){closed.forEach(function(e){e.open=false})});
  function machineMarkup(m){
    var rows=m.services||[];
    if(issuesOnly)rows=rows.filter(function(r){return r.result!=='Passed'||r.recovery});
    var recovery=rows.filter(function(r){return value(r.recovery)}).map(function(r){return '<div>'+esc(r.name)+': '+esc(r.recovery)+'</div>'}).join('');
    var table=rows.length?'<table class="service-table"><thead><tr><th>#</th><th>服務名稱</th><th>執行前</th><th>操作</th><th>執行後</th><th>操作耗時</th><th>結果</th><th>說明</th></tr></thead><tbody>'+rows.map(function(r){return '<tr><td>'+esc(r.order)+'</td><td><strong>'+esc(r.name)+'</strong></td><td>'+esc(r.initial)+'</td><td>'+esc(r.actions||'—')+'</td><td>'+esc(r.final)+'</td><td>'+esc(r.actions&&r.result!=='Failed'?r.durationSeconds+' s':'—')+'</td><td>'+badge(serviceStatus(r.result))+'</td><td>'+esc(r.detail||'—')+'</td></tr>'}).join('')+'</tbody></table>':'<p class="machine-note">沒有收到此 VM 的服務明細。</p>';
    return '<details class="machine" data-status="'+esc(m.status)+'"'+(issuesOnly||m.status==='FAIL'||m.status==='MISSING'?' open':'')+'><summary><span class="machine-name">'+esc(m.resourceName||'未命名 VM')+'</span><span class="machine-host">'+esc(m.hostName||'未回報主機名稱')+'</span><span class="machine-meta">'+esc(rows.length)+' 項服務 · '+esc(m.source?m.durationSeconds+' s':'—')+' '+badge(m.status)+'</span></summary><div class="machine-content">'+(recovery?'<div class="machine-note"><strong>需要人工核對</strong>'+recovery+'</div>':'')+table+'</div></details>';
  }
  function render(){var q=document.getElementById('search').value, filter=document.getElementById('status-filter').value, visible=machines.filter(function(m){return (!issuesOnly||m.status!=='PASS')&&(filter==='ALL'||m.status===filter)&&contains(m,q)});machineRoot.innerHTML=visible.map(machineMarkup).join('');empty.hidden=visible.length>0;set('visible-count',visible.length+' / '+machines.length+' 台 VM');}
  document.getElementById('search').addEventListener('input',render);document.getElementById('status-filter').addEventListener('change',render);
  document.getElementById('expand-all').addEventListener('click',function(){Array.prototype.forEach.call(document.querySelectorAll('.machine'),function(e){e.open=true})});
  document.getElementById('collapse-all').addEventListener('click',function(){Array.prototype.forEach.call(document.querySelectorAll('.machine'),function(e){e.open=false})});
  render();
})();
</script>
</body>
</html>
'@
$html = $html.Replace('__REPORT_DATA__', $jsonForHtml)
[IO.File]::WriteAllText((Join-Path $OutputDirectory 'index.html'), $html, [Text.UTF8Encoding]::new($true))
Write-Host "HTML report: $(Join-Path $OutputDirectory 'index.html')"
Write-Host "VM reports: $($documents.Count); overall status: $overallStatus"
