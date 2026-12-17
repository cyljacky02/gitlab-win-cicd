# CD-owned PS 5.1: verify this run's package. Only selected-path deliveries support extraction.
[CmdletBinding()]
param(
    [string]$SelectedPath,
    [switch]$Extract,
    [string]$ArtifactDirectory,
    [string]$DestinationDirectory = 'D:\TestCICD',
    [string]$ExpectedCommitSha = $env:EXPECTED_COMMIT_SHA,
    [string]$ExpectedBuildId = $env:BUILD_BUILDID,
    [string]$ExpectedRepositoryUrl = $env:SOURCE_REPOSITORY_URL,
    [string]$ExpectedSourceRef = $env:SOURCE_REF
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Expand-SelectedDelivery {
    param([string]$ZipPath, [string]$Target, [int]$FileCount, [string]$SelectedPath)
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $stage = $Target + '.' + [guid]::NewGuid().ToString('N')
    $root = ($SelectedPath -split '/')[-1]
    try {
        [IO.Directory]::CreateDirectory($stage) | Out-Null
        $archive = [IO.Compression.ZipFile]::OpenRead($ZipPath)
        try {
            if ($archive.Entries.Count -ne $FileCount -or $FileCount -lt 1) { throw 'Invalid ZIP file count.' }
            foreach ($entry in $archive.Entries) {
                $parts = $entry.FullName.Split('/')
                if (($SelectedPath -cne '.' -and $parts[0] -cne $root) -or $entry.FullName -match '[\x00-\x1f\\:"<>|?*]' -or
                    @($parts | Where-Object { $_ -in @('', '.', '..', '.git') -or $_ -match '[. ]$|^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)' }).Count) {
                    throw 'Unexpected ZIP entry path.'
                }
                $output = Join-Path $stage $entry.FullName
                [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($output)) | Out-Null
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $output, $false)
            }
        } finally { $archive.Dispose() }
        [IO.Directory]::Move($stage, $Target)
        Write-Host "Extracted $FileCount files to $Target"
    } finally {
        if ([IO.Directory]::Exists($stage)) { [IO.Directory]::Delete($stage, $true) }
    }
}

function Copy-GitLabSourcePackage {
    param(
        [string]$SelectedPath, [switch]$Extract,
        [string]$ArtifactDirectory, [string]$DestinationDirectory,
        [string]$ExpectedCommitSha, [string]$ExpectedBuildId,
        [string]$ExpectedRepositoryUrl, [string]$ExpectedSourceRef
    )
    if ($ExpectedCommitSha -cnotmatch '\A[0-9a-fA-F]{40}\z' -or $ExpectedCommitSha -eq ('0' * 40)) { throw 'Expected a nonzero full GitLab commit SHA.' }
    if ($ExpectedBuildId -cnotmatch '\A[1-9][0-9]*\z') { throw 'Expected the current ADO build ID.' }
    $sha = $ExpectedCommitSha.ToLowerInvariant()
    if (-not $ArtifactDirectory -or -not $DestinationDirectory) { throw 'Artifact and destination directories are required.' }
    $manifestFile = Join-Path $ArtifactDirectory 'source-package.json'
    $manifestInfo = Get-Item -LiteralPath $manifestFile -Force
    if ($manifestInfo.Length -gt 65536 -or ($manifestInfo.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Invalid package manifest.' }
    $manifest = [IO.File]::ReadAllText($manifestFile) | ConvertFrom-Json
    $purpose = 'GitLabSourceZipDeliveryOnly'
    $zipName = "Rayin-$ExpectedBuildId-$sha.zip"
    if ($SelectedPath) {
        $purpose = 'GitLabSelectedPath'
        $zipName = "Delivery-$ExpectedBuildId-$sha.zip"
        if ($manifest.selectedPath -cne $SelectedPath) { throw 'Selected path mismatch.' }
    } elseif ($Extract) { throw 'Extraction requires a selected path.' }
    if ($manifest.schema -ne 1 -or $manifest.purpose -cne $purpose -or
        $manifest.adoBuildId -cne $ExpectedBuildId -or $manifest.gitlabCommitSha -cne $sha -or
        $manifest.repositoryUrl -cne $ExpectedRepositoryUrl -or $manifest.sourceRef -cne $ExpectedSourceRef -or
        $manifest.zipFileName -cne $zipName -or $manifest.zipSha256 -cnotmatch '\A[0-9a-f]{64}\z' -or
        $manifest.applicationBuildExecuted -ne $false) { throw 'Package does not match the authorized repository/ref/SHA/ADO run.' }
    # Derive the file name locally; never use manifest-controlled paths for copying.
    $sourceZip = Join-Path $ArtifactDirectory $zipName
    $info = Get-Item -LiteralPath $sourceZip -Force
    if ($info.PSIsContainer -or ($info.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
        $info.Length -le 0 -or $info.Length -ne $manifest.zipLength -or
        (Get-FileHash -LiteralPath $sourceZip -Algorithm SHA256).Hash.ToLowerInvariant() -cne $manifest.zipSha256) { throw 'ZIP size/hash/type verification failed before delivery.' }

    # Only local absolute Windows paths below a drive root, no UNC/device/relative paths.
    if ($DestinationDirectory -notmatch '\A[A-Za-z]:\\' -or $DestinationDirectory -match '[\x00-\x1f"<>|?*]' -or
        $DestinationDirectory.Substring(2).Contains(':') -or
        @($DestinationDirectory.Substring(3).Split('\') | Where-Object { $_ -in @('.', '..') -or $_ -match '[. ]$' }).Count -gt 0) { throw 'Destination must be a normal absolute local Windows directory.' }
    $destination = [IO.Path]::GetFullPath($DestinationDirectory).TrimEnd('\')
    $driveRoot = [IO.Path]::GetPathRoot($destination)
    if ($destination -eq $driveRoot.TrimEnd('\') -or -not [IO.Directory]::Exists($driveRoot)) { throw 'Refusing drive-root delivery, or destination drive is absent.' }
    # Reject junctions/symlinks in every existing destination ancestor.
    $ancestor = $destination
    while ($ancestor) {
        if (Test-Path -LiteralPath $ancestor) {
            $item = Get-Item -LiteralPath $ancestor -Force
            if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Destination or ancestor is a file/reparse point.' }
        }
        $ancestor = Split-Path -Parent $ancestor
    }
    [IO.Directory]::CreateDirectory($destination) | Out-Null
    if ($Extract) {
        $folder = Join-Path $destination "Delivery-$ExpectedBuildId"
        Expand-SelectedDelivery -ZipPath $sourceZip -Target $folder -FileCount $manifest.fileCount -SelectedPath $SelectedPath
        return
    }
    $target = Join-Path $destination $zipName
    if (Test-Path -LiteralPath $target) {
        $existing = Get-Item -LiteralPath $target -Force
        if (-not $existing.PSIsContainer -and -not ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint) -and
            $existing.Length -eq $manifest.zipLength -and
            (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash.ToLowerInvariant() -ceq $manifest.zipSha256) {
            Write-Host "Identical ZIP already delivered: $target (no overwrite)."
            return
        }
        throw 'Destination file already exists with different content/type; nothing overwritten.'
    }
    $temp = Join-Path $destination ('.Rayin-copy-' + [Guid]::NewGuid().ToString('N') + '.tmp')
    try {
        [IO.File]::Copy($sourceZip, $temp, $false)
        if ((Get-FileHash -LiteralPath $temp -Algorithm SHA256).Hash.ToLowerInvariant() -cne $manifest.zipSha256) { throw 'Copied ZIP hash mismatch; no final ZIP delivered.' }
        # Same-directory move is atomic and never overwrites an existing final file.
        [IO.File]::Move($temp, $target)
        Write-Host "Delivered ZIP: $target"
        Write-Host "ZIP SHA-256: $($manifest.zipSha256). No extraction, build or service operation executed."
    } finally {
        if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp -Force }
    }
}

if ($MyInvocation.InvocationName -ne '.') {
    Copy-GitLabSourcePackage -SelectedPath $SelectedPath -Extract:$Extract -ArtifactDirectory $ArtifactDirectory -DestinationDirectory $DestinationDirectory -ExpectedCommitSha $ExpectedCommitSha -ExpectedBuildId $ExpectedBuildId -ExpectedRepositoryUrl $ExpectedRepositoryUrl -ExpectedSourceRef $ExpectedSourceRef
}
