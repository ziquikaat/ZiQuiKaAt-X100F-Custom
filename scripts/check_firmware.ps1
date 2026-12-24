# check_firmware.ps1 -Dir FOLDER[;FOLDER...] [-List firmware.tsv] [-Emit out\fw-paths.cmd]
# Locate official X100F Ver. 2.12 FPUPDATE.DAT by exact byte size and SHA-256
# (browser-renamed files like "FPUPDATE (1).DAT" are accepted). Exit 0 on match, 1 otherwise.
param(
    [Parameter(Mandatory = $true)][string]$Dir,
    [string]$List = '',
    [string]$Emit = ''
)
$ErrorActionPreference = 'Stop'

function Get-Sha256([string]$Path) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $fs = [System.IO.File]::OpenRead($Path)
    try { return ([System.BitConverter]::ToString($sha.ComputeHash($fs)) -replace '-', '').ToLowerInvariant() }
    finally { $fs.Dispose(); $sha.Dispose() }
}

if (-not $List) { $List = Join-Path (Split-Path -Parent $MyInvocation.MyCommand.Path) '..\firmware.tsv' }
$dirs = @($Dir -split ';' | ForEach-Object { $_.Trim().Trim('"') } | Where-Object { $_ } |
          Where-Object { Test-Path -LiteralPath $_ -PathType Container })
if (-not $dirs) {
    Write-Host "  [X] Không thấy thư mục / Folder not found: $Dir"
    exit 1
}
foreach ($d in $dirs) { Write-Host "  Tìm trong / Searching: $((Resolve-Path -LiteralPath $d).Path)" }

$rows = Import-Csv -LiteralPath $List -Delimiter "`t"
$files = @($dirs | ForEach-Object { Get-ChildItem -LiteralPath $_ -File -ErrorAction SilentlyContinue })
$missing = 0
$found_paths = @()

foreach ($row in $rows) {
    $size = [int64]$row.size
    $label = "$($row.model) $($row.version) ($($row.filename))"
    $found = $null
    foreach ($f in ($files | Where-Object { $_.Length -eq $size })) {
        $hash = Get-Sha256 $f.FullName
        if ($hash -eq $row.sha256) { $found = $f; break }
    }
    if ($found) {
        Write-Host "  [OK] $label  <-  $($found.Name)"
        $found_paths += $found.FullName
    } else {
        $same = $files | Where-Object { $_.Name -ieq $row.filename }
        if ($same) {
            Write-Host "  [X]  $label : có file cùng tên nhưng sai kích thước/SHA-256 (tải lại) / same name but wrong size or SHA-256 (download again)"
        } else {
            Write-Host "  [X]  $label : chưa có trong thư mục / not found in folder(s)"
        }
        $missing++
    }
}

if ($missing -gt 0) { exit 1 }
if ($Emit) {
    $lines = @()
    $n = 0
    foreach ($f in $found_paths) {
        $n++
        $lines += ('set "FW' + $n + '=' + $f + '"')
    }
    [System.IO.File]::WriteAllLines($Emit, $lines)
}
exit 0
