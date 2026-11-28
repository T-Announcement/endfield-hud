param(
    [Parameter(Mandatory = $true)][string]$Pfx,
    [Parameter(Mandatory = $true)][string]$Password,
    [string]$Timestamp = "http://timestamp.digicert.com",
    [string]$File = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if (-not $File) { $File = Join-Path $root "dist\EndfieldHUD\EndfieldHUD.exe" }
if (-not (Test-Path $File)) { throw "missing $File" }
$secure = ConvertTo-SecureString -String $Password -AsPlainText -Force
$cert = Import-PfxCertificate -FilePath (Resolve-Path $Pfx) -CertStoreLocation Cert:\CurrentUser\My -Password $secure
$sig = Set-AuthenticodeSignature -FilePath $File -Certificate $cert -TimestampServer $Timestamp -HashAlgorithm SHA256
if ($sig.Status -ne "Valid") { throw "signature status: $($sig.Status) $($sig.StatusMessage)" }
Get-AuthenticodeSignature $File | Select-Object Status, StatusMessage, @{n='Subject';e={$_.SignerCertificate.Subject}}, Path
