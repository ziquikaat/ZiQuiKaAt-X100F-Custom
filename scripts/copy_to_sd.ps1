# copy_to_sd.ps1 -Card OUT\card -Drive E (-Info | -Copy -Backup OUT)
# -Info: inspect drive and refuse (exit 1) unless removable FAT32 with enough free space.
# -Copy: back up existing ffsys.bin and ffboot.bin (if any) to BACKUP\sd-backup-TIME,
#        copy the new pair, then verify SHA-256 readback. Never formats or deletes photos.
param(
    [Parameter(Mandatory = $true)][string]$Card,
    [Parameter(Mandatory = $true)][string]$Drive,
    [switch]$Info,
    [switch]$Copy,
    [string]$Backup
)
$ErrorActionPreference = 'Stop'

function Get-Sha256([string]$Path) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $fs = [System.IO.File]::OpenRead($Path)
    try { return ([System.BitConverter]::ToString($sha.ComputeHash($fs)) -replace '-', '').ToLowerInvariant() }
    finally { $fs.Dispose(); $sha.Dispose() }
}

$names = 'ffsys.bin', 'ffboot.bin'
$letter = $Drive.Substring(0, 1).ToUpperInvariant()
$root = "${letter}:\"

foreach ($n in $names) {
    if (-not (Test-Path -LiteralPath (Join-Path $Card $n))) {
        Write-Host "  [X] Chưa có file thẻ đã dựng / Built card file missing: $n"
        exit 1
    }
}

$vol = [System.IO.DriveInfo]::new($root)
if (-not $vol.IsReady) {
    Write-Host "  [X] Không thấy ổ hoặc ổ chưa sẵn sàng / Drive not found or not ready: $root"
    exit 1
}

$sizeGB = [math]::Round($vol.TotalSize / 1GB, 1)
$freeMB = [math]::Round($vol.AvailableFreeSpace / 1MB)
Write-Host "  Ổ / Drive $root  nhãn / label '$($vol.VolumeLabel)'  $($vol.DriveFormat)  $sizeGB GB  trống / free $freeMB MB  loại / type $($vol.DriveType)"

if ($vol.DriveType -ne [System.IO.DriveType]::Removable) {
    Write-Host "  [X] Không phải ổ rời (thẻ SD) / Not a removable drive (SD card)"
    exit 1
}
if ($vol.DriveFormat -ne 'FAT32') {
    Write-Host "  [X] Thẻ phải là FAT32 (đang là $($vol.DriveFormat)). Sao lưu ảnh trước. Thẻ <= 32 GB: định dạng trong máy ảnh;"
    Write-Host "      thẻ lớn hơn: định dạng FAT32 trên máy tính (exFAT không khởi động từ thẻ SD được)."
    Write-Host "      The card must be FAT32 (currently $($vol.DriveFormat)). Back up photos first. Cards <= 32 GB: format in-camera;"
    Write-Host "      larger cards: format FAT32 on a computer (button SD boot cannot read exFAT)."
    exit 1
}

$need = ($names | ForEach-Object { (Get-Item -LiteralPath (Join-Path $Card $_)).Length } | Measure-Object -Sum).Sum
if ($vol.AvailableFreeSpace -lt ($need + 2MB)) {
    Write-Host "  [X] Không đủ chỗ trống (cần ~47 MB) / Not enough free space (~47 MB needed)"
    exit 1
}

foreach ($n in $names) {
    $p = Join-Path $root $n
    if (Test-Path -LiteralPath $p) {
        $h = (Get-Sha256 $p).Substring(0, 16)
        Write-Host "  Trên thẻ đã có / Already on card: $n ($h...) - sẽ sao lưu trước khi thay / will be backed up first"
    }
}

if ($Info) { exit 0 }
if (-not $Copy) { exit 1 }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$saved = Join-Path $Backup "sd-backup-$stamp"
foreach ($n in $names) {
    $p = Join-Path $root $n
    if (Test-Path -LiteralPath $p) {
        New-Item -ItemType Directory -Force -Path $saved | Out-Null
        Copy-Item -LiteralPath $p -Destination (Join-Path $saved $n)
    }
}
if (Test-Path -LiteralPath $saved) {
    Write-Host "  Đã sao lưu file cũ / Old files backed up: $saved"
}

foreach ($n in $names) {
    Copy-Item -LiteralPath (Join-Path $Card $n) -Destination (Join-Path $root $n) -Force
}

$bad = 0
foreach ($n in $names) {
    $a = Get-Sha256 (Join-Path $Card $n)
    $b = Get-Sha256 (Join-Path $root $n)
    if ($a -eq $b) {
        Write-Host "  [OK] $n ($($b.Substring(0,16))...)"
    } else {
        Write-Host "  [X]  $n SHA-256 khác sau khi chép / differs after copying"
        $bad++
    }
}
if ($bad -gt 0) { exit 1 }
Write-Host "  Xong. Hãy Eject thẻ SD an toàn trước khi rút. / Done. Safely Eject the SD card before removing it."
exit 0
