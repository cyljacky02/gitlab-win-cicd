$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$source = Get-Content "$PSScriptRoot/../ado/scripts/Invoke-WindowsServices.ps1" -Raw -Encoding UTF8
# Replace the absolute native command only in this in-memory test copy.
$native = '& "$env:SystemRoot\System32\sc.exe" stop $row.Name'
if (!$source.Contains($native)) { throw 'Update the stop mock before testing' }
$run = [scriptblock]::Create($source.Replace($native, 'Stop-TestService $row.Name'))
function Stop-TestService($Name) {
    $events.Add("stop:$Name")
    $script:LASTEXITCODE = 0
}
function Get-Service {
    param($Name)
    if ($Name -eq 'Denied') { throw 'access denied' }
    $item = [pscustomobject]@{
        ServiceName=$Name; Status='Running'; CanStop=$true; StartType='Manual'
        ServicesDependedOn=@(); DependentServices=@()
    }
    if ($Name -in 'B','Disabled') { $item.Status='Stopped' }
    if ($Name -eq 'Disabled') { $item.StartType='Disabled' }
    if ($Name -eq 'Core') { $item.DependentServices = @([pscustomobject]@{Status='Running';ServiceName='API'}) }
    $item | Add-Member ScriptMethod Start { $events.Add("start:$($this.ServiceName)") }
    $item | Add-Member ScriptMethod Refresh {}
    $item | Add-Member ScriptMethod WaitForStatus {
        param($target,$timeout)
        if ($this.ServiceName -eq 'Slow' -and $target -eq 'Running') { throw 'timeout' }
        $this.Status = $target
    }
    return $item
}
function Test-ServiceSequence($list, $operation, $expected, $shouldFail=$false, $confirm=$true) {
    $events = [Collections.Generic.List[string]]::new()
    $folder = Join-Path $env:TEMP ([guid]::NewGuid())
    $failure = $null
    try {
        try { & $run -Names $list -Mode $operation -Confirmed:$confirm -StableSeconds 0 -ReportDirectory $folder }
        catch { $failure = $_.Exception.Message }
        if ([bool]$failure -ne $shouldFail -or ($events -join ',') -ne $expected) {
            throw "Unexpected sequence for $list ($failure) $events"
        }
        if (Test-Path $folder) {
            $data = Get-Content (Join-Path $folder 'service-report.json') -Raw | ConvertFrom-Json
            $csv = Import-Csv (Join-Path $folder 'service-report.csv')
            $serviceRows = @($data.Services)
            if ($serviceRows.Count -ne $list.Split(',').Count -or @($csv).Count -ne $serviceRows.Count) { throw 'Report mismatch' }
            if ($list -eq 'Slow,C' -and !($serviceRows[1].Recovery)) { throw 'Missing recovery note' }
        } elseif ($events.Count -or !$shouldFail) { throw 'Missing report' }
    } finally { if (Test-Path $folder) { Remove-Item -LiteralPath $folder -Recurse } }
}
Test-ServiceSequence 'A,B,C' '僅檢查服務狀態' '' $true
Test-ServiceSequence 'A,B,C' '確保服務全部啟動' 'start:B'
Test-ServiceSequence 'A,B,C' '重新啟動全部服務' 'stop:C,stop:A,start:A,start:B,start:C'
Test-ServiceSequence 'A,B,C' '僅重新啟動原本運行中的服務' 'stop:C,stop:A,start:A,start:C'
Test-ServiceSequence 'A,B,C' '停止全部服務' 'stop:C,stop:A'
Test-ServiceSequence 'Core,API' '停止全部服務' 'stop:API,stop:Core'
Test-ServiceSequence 'Core' '停止全部服務' '' $true
Test-ServiceSequence 'API,Core' '停止全部服務' '' $true
Test-ServiceSequence 'Slow,C' '重新啟動全部服務' 'stop:C,stop:Slow,start:Slow' $true
Test-ServiceSequence 'A' '停止全部服務' '' $true $false
foreach ($invalid in 'A,*','A,a','A,Denied','A,Disabled','A,vstsagent.server.project.agent') {
    Test-ServiceSequence $invalid '重新啟動全部服務' '' $true
}
Write-Host 'Windows service sequence tests passed'
