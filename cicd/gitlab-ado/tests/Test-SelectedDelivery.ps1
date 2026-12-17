# Windows PowerShell 5.1, local Git fixture only
$ErrorActionPreference = 'Stop'
$scripts = Join-Path $PSScriptRoot '../ado/scripts'
$temp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$repo = Join-Path $temp 'repo'
$proof = Join-Path $temp 'proof'
try {
    foreach ($dir in @('repo/docs/sub','repo/docs2','proof')) { [IO.Directory]::CreateDirectory((Join-Path $temp $dir)) | Out-Null }
    foreach ($file in @('README.md','docs/a.txt','docs/sub/b.txt','docs2/c.txt')) { [IO.File]::WriteAllText((Join-Path $repo $file),$file) }
    git.exe -C $repo init -q
    git.exe -C $repo add .
    git.exe -C $repo -c user.name=Test -c user.email=test@example.org commit -qm fixture
    $sha = git.exe -C $repo rev-parse HEAD
    $settings = @{ ExpectedCommitSha=$sha; ExpectedBuildId='42'; ExpectedRepositoryUrl='https://gitlab.example/team/project.git'; ExpectedSourceRef='refs/heads/main' }
    @{ gitlabCommitSha=$sha; adoBuildId='42'; repositoryUrl=$settings.ExpectedRepositoryUrl; sourceRef=$settings.ExpectedSourceRef; applicationBuildExecuted=$false } | ConvertTo-Json | Set-Content (Join-Path $proof 'source-provenance.json')
    foreach ($selection in @('docs/a.txt','docs','.','')) {
        $package = Join-Path $temp ([guid]::NewGuid().ToString())
        $destination = "$package-output"
        & "$scripts/New-GitLabSourcePackage.ps1" @settings -SourceDirectory $repo -ProvenanceDirectory $proof -PackageDirectory $package -SelectedPath $selection
        & "$scripts/Copy-GitLabSourcePackage.ps1" @settings -ArtifactDirectory $package -DestinationDirectory $destination -SelectedPath $selection
        if (@(Get-ChildItem $destination -Filter '*.zip').Count -ne 1) { throw 'ZIP missing' }
        if (!$selection) { continue }
        & "$scripts/Copy-GitLabSourcePackage.ps1" @settings -ArtifactDirectory $package -DestinationDirectory $destination -SelectedPath $selection -Extract
        $files = @(Get-ChildItem "$destination/Delivery-42" -File -Recurse)
        if ($selection -eq '.') {
            if ($files.Count -ne 4) { throw 'Unexpected full repository file count' }
            foreach ($relative in @('README.md','docs/a.txt','docs/sub/b.txt','docs2/c.txt')) {
                if ([IO.File]::ReadAllText("$destination/Delivery-42/$relative") -cne $relative) { throw 'Repository layout mismatch' }
            }
        } elseif ($selection -eq 'docs') {
            if ($files.Count -ne 2 -or [IO.File]::ReadAllText("$destination/Delivery-42/docs/sub/b.txt") -ne 'docs/sub/b.txt') { throw 'Folder mismatch' }
        } elseif ($files.Count -ne 1 -or [IO.File]::ReadAllText("$destination/Delivery-42/a.txt") -ne 'docs/a.txt') { throw 'File mismatch' }
    }
    foreach ($invalid in @('../docs','doc','docs/','./','/','*','docs/../docs2')) {
        try {
            & "$scripts/New-GitLabSourcePackage.ps1" @settings -SourceDirectory $repo -ProvenanceDirectory $proof -PackageDirectory "$temp/invalid" -SelectedPath $invalid
            throw 'Unexpected path accepted'
        } catch { if ($_.Exception.Message -notmatch 'Use an exact|No tracked') { throw } }
    }
    Write-Host 'Selected delivery tests passed'
} finally { if (Test-Path $temp) { Remove-Item -LiteralPath $temp -Recurse -Force } }
