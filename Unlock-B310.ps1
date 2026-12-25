#Requires -Version 5.1
<#
.SYNOPSIS
    One-command SIM unlock for the Huawei B310s-927 (HW WL1B310TM).

.DESCRIPTION
    Flashes the signed Option-A firmware (root telnet) through the router's own WebUI
    local-update API, then connects over telnet to back up and clear simlock NV item 8268.
    Nothing is uploaded until you accept the warning; every step is single-attempt.

    Steps:
      All       verify image -> flash -> telnet NV 8268 unlock (default)
      Verify    only validate the signed image offline (CRCs + RSA + wrapper)
      Flash     only verify + flash the image (no telnet unlock)
      Unlock    only telnet NV 8268 backup/clear/read-back/reboot
      ReadOnly  only read ATI + NV 8268 (no write)

.PARAMETER Step
    All | Verify | Flash | Unlock | ReadOnly   (default: All)

.PARAMETER Image
    Path to the signed image. Default: release\B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin

.PARAMETER Sha256
    Expected SHA-256 of the image (default matches the public release image).

.PARAMETER RouterIp
    Router LAN IP (default 192.168.8.1).

.PARAMETER SkipDisclaimer
    Skip the interactive "type I AGREE" prompt.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\Unlock-B310.ps1

.EXAMPLE
    .\Unlock-B310.ps1 -Step ReadOnly

.NOTES
    Tested on Huawei B310s-927 (WL1B310TM) with firmware 21.333.01.00.393.
    See README.md and HACKING_TECHNIQUES.md for the full technical write-up.
#>
[CmdletBinding()]
param(
    [ValidateSet('All', 'Verify', 'Flash', 'Unlock', 'ReadOnly')]
    [string]$Step = 'All',

    [string]$Image = '',

    [string]$Sha256 = 'f158fd804235053a54257435ea997654e0042792f29b65c424aae8f20d5331bc',

    [string]$RouterIp = '192.168.8.1',

    [switch]$SkipDisclaimer
)

$ErrorActionPreference = 'Stop'
$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $scriptRoot

try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }

function Write-Banner {
    Write-Host ''
    Write-Host '==============================================================' -ForegroundColor DarkCyan
    Write-Host '   Huawei B310s-927  -  Root telnet + SIM unlock toolkit' -ForegroundColor Cyan
    Write-Host '==============================================================' -ForegroundColor DarkCyan
    Write-Host ''
}

function Fail([string]$msg) {
    Write-Host ''
    Write-Host "ERROR: $msg" -ForegroundColor Red
    exit 1
}

Write-Banner

# ---- default image path ------------------------------------------------------------
if ([string]::IsNullOrWhiteSpace($Image)) {
    $Image = Join-Path $scriptRoot 'release\B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin'
}
if (-not [System.IO.Path]::IsPathRooted($Image)) {
    $Image = Join-Path $scriptRoot $Image
}
$Sha256 = $Sha256.Trim().ToLowerInvariant()

$verifyScript = Join-Path $scriptRoot 'tools\verify_signed.py'
$flashScript  = Join-Path $scriptRoot 'tools\flash_signed.py'
$unlockScript = Join-Path $scriptRoot 'tools\nv_unlock.py'

# ---- prerequisites ----------------------------------------------------------------
$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    Fail 'Python 3 was not found in PATH. Install it from https://www.python.org/downloads/ (tick "Add python.exe to PATH") and re-run.'
}
$pyVer = (& python --version 2>&1 | Out-String).Trim()
Write-Host "Python : $pyVer"
Write-Host "Image  : $Image"
Write-Host "SHA-256: $Sha256"
Write-Host "Router : http://$RouterIp  (telnet port 23)"
Write-Host ''

if (-not (Test-Path -LiteralPath $Image)) { Fail "Image not found: $Image" }
foreach ($f in @($verifyScript, $flashScript, $unlockScript)) {
    if (-not (Test-Path -LiteralPath $f)) { Fail "Required script missing: $f" }
}

# ---- image hash check -------------------------------------------------------------
$actual = (Get-FileHash -LiteralPath $Image -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $Sha256) {
    Fail "Image SHA-256 mismatch!`n  expected: $Sha256`n  actual  : $actual`nRefusing to continue."
}
Write-Host '[OK] image SHA-256 matches' -ForegroundColor Green

# ---- offline verification (CRC + RSA signatures + wrapper) ------------------------
Write-Host ''
Write-Host '--- Offline verification (container CRCs + RSA signatures) ---' -ForegroundColor Cyan
& python -I $verifyScript $Image
if ($LASTEXITCODE -ne 0) { Fail 'Image failed offline verification. Do not flash it.' }
Write-Host '[OK] signed image verified' -ForegroundColor Green

if ($Step -eq 'Verify') {
    Write-Host ''
    Write-Host 'Verify-only step finished. Nothing was sent to the router.' -ForegroundColor Green
    exit 0
}

# ---- disclaimer -------------------------------------------------------------------
if (-not $SkipDisclaimer) {
    Write-Host ''
    Write-Host '==============================  WARNING  ==============================' -ForegroundColor Yellow
    Write-Host ' * Use this ONLY on a Huawei B310s-927 (HardwareVersion WL1B310TM) that you own.' -ForegroundColor Yellow
    Write-Host ' * Flashing writes the whole 21.321 firmware stack over the installed 21.333.'
    Write-Host '   There is NO way back to 21.333 (OTA only). The router reports 21.321.03.00.00.'
    Write-Host ' * If a flash leaves the router unbootable there is NO wire-free rescue'
    Write-Host '   (opening the case / UART is the only recovery).'
    Write-Host ' * One upload only; do NOT unplug power while the update runs (1-3 minutes).'
    Write-Host ' * The release image telnet login is: root / changeme-b310 (LAN side only).'
    Write-Host '   Change it or rebuild with your own password if you need a private setup.'
    Write-Host '======================================================================' -ForegroundColor Yellow
    Write-Host ''
    $answer = Read-Host 'Type I AGREE to continue (anything else aborts)'
    if ($answer -cne 'I AGREE') {
        Write-Host 'Aborted. Nothing was changed.' -ForegroundColor DarkYellow
        exit 0
    }
}

$env:B310_BASE = "http://$RouterIp"
$env:B310_HOST = $RouterIp

# ---- flash ------------------------------------------------------------------------
$flashOk = $false
if ($Step -eq 'All' -or $Step -eq 'Flash') {
    Write-Host ''
    Write-Host '--- [1/2] Flashing signed firmware through the WebUI local-update API ---' -ForegroundColor Cyan
    Write-Host 'You will be asked for the router ADMIN password (the WebUI login password).'
    & python -I $flashScript --image $Image --sha256 $Sha256
    $rc = $LASTEXITCODE
    if ($rc -eq 0) {
        $flashOk = $true
        Write-Host '[OK] flash completed and telnet is reachable' -ForegroundColor Green
    }
    elseif ($rc -eq 3) {
        Write-Host ''
        Write-Host 'The router REJECTED the image (status 70/80). It stayed on its previous firmware.' -ForegroundColor Red
        Write-Host 'Do not retry blindly. Typical cause: the installed firmware version differs from the'
        Write-Host 'version this image was signed for (21.333.01.00.393). See README FAQ.'
        exit 3
    }
    elseif ($rc -eq 2) {
        Write-Host ''
        Write-Host 'Pre-flight failed (wrong device / login / upload not accepted). Nothing was flashed.' -ForegroundColor Red
        exit 2
    }
    else {
        Write-Host ''
        Write-Host 'Flash result unknown (timeout or reboot not finished). Keep the router powered and' -ForegroundColor Red
        Write-Host 'check it again in a minute; then run .\Unlock-B310.ps1 -Step ReadOnly.'
        exit 4
    }
    if ($Step -eq 'Flash') {
        Write-Host ''
        Write-Host 'Flash-only step finished. Next: .\Unlock-B310.ps1 -Step Unlock' -ForegroundColor Green
        exit 0
    }
    Write-Host ''
    Write-Host '--- [2/2] Telnet NV 8268 (simlock) backup + clear ---' -ForegroundColor Cyan
    Write-Host 'You will see ATI and the current NV 8268 value first. A backup is saved, then'
    Write-Host 'type UNLOCK to clear the simlock, and REBOOT when asked. Then insert your SIM.'
    & python -I $unlockScript --reboot
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host ''
    Write-Host 'ALL DONE. Insert your own carrier SIM, wait 1-2 minutes for registration, and enjoy!' -ForegroundColor Green
    Write-Host 'If you ever need to check again:  .\Unlock-B310.ps1 -Step ReadOnly'
    exit 0
}

if ($Step -eq 'Unlock') {
    Write-Host ''
    Write-Host '--- Telnet NV 8268 (simlock) backup + clear ---' -ForegroundColor Cyan
    & python -I $unlockScript --reboot
    exit $LASTEXITCODE
}

if ($Step -eq 'ReadOnly') {
    Write-Host ''
    Write-Host '--- Telnet read-only check (ATI + NV 8268, no write) ---' -ForegroundColor Cyan
    & python -I $unlockScript --read-only
    exit $LASTEXITCODE
}
