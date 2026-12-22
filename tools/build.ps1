param([string]$Python = "python", [string]$Iscc = "", [switch]$BuildOnly)
$ErrorActionPreference = "Stop"
Set-Location "$PSScriptRoot\.."
$root = (Get-Location).Path
Add-Type -AssemblyName System.IO.Compression.FileSystem
$version = & $Python -c "from app import __version__; import struct; assert struct.calcsize('P') == 8; print(__version__)"
if ($LASTEXITCODE -or $version -notmatch '^\d+\.\d+\.\d+$') { throw "Use 64-bit Python in the project root" }
$ver = "1.0.3179.45"
$pkg = "$root\work\sdk\Microsoft.Web.WebView2.$ver.nupkg"
$bootstrap = "$root\work\sdk\MicrosoftEdgeWebview2Setup.exe"
$native = "$root\work\native"
New-Item -ItemType Directory -Path "$root\work\sdk",$native -Force | Out-Null
if (!(Test-Path $pkg)) {
    Invoke-WebRequest "https://api.nuget.org/v3-flatcontainer/microsoft.web.webview2/$ver/microsoft.web.webview2.$ver.nupkg" -OutFile $pkg
}
if ((Get-FileHash $pkg).Hash -ne '70BD381C5D67F97A6A80294001CDE125AB5B24B6D36098AD901D8E15EFD752D0') {
    throw "WebView2 NuGet package hash mismatch"
}
$sdk = "$root\work\sdk\$ver"
$zip = [IO.Compression.ZipFile]::OpenRead($pkg)
try {
    foreach ($entry in $zip.Entries) {
        if ($entry.FullName -match '^(build/native/include/[^/]+\.h|runtimes/win-x64/native/WebView2Loader.dll|LICENSE.txt|NOTICE.txt)$') {
            $out = Join-Path $sdk $entry.FullName
            New-Item -ItemType Directory -Force -Path (Split-Path $out) | Out-Null
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $out, $true)
        }
    }
} finally { $zip.Dispose() }
$loader = "$sdk\runtimes\win-x64\native\WebView2Loader.dll"
if (!(Test-Path $bootstrap)) {
    Invoke-WebRequest "https://go.microsoft.com/fwlink/p/?LinkId=2124703" -OutFile $bootstrap
}
function Test-MicrosoftComponent([string]$File) {
    $auth = Get-AuthenticodeSignature $File
    if ($auth.Status -ne 'Valid' -or $auth.SignerCertificate.Subject -notmatch 'CN=Microsoft Corporation,') {
        throw "Microsoft signature check failed for $File"
    }
}
Test-MicrosoftComponent $loader
Test-MicrosoftComponent $bootstrap
Copy-Item $loader, "$sdk\LICENSE.txt", "$sdk\NOTICE.txt" -Destination $native
gcc -Itools/panel -isystem "$sdk\build\native\include" -O2 -shared -static-libgcc tools/panel/panel.c -o "$native\panel.dll" -lole32 -luuid -luser32 -s
if ($LASTEXITCODE) {throw "Native host build failed"}
$bundle = "$root\dist\EndfieldHUD"
if (Test-Path "$bundle\data") {throw "Move your data out of dist\EndfieldHUD before rebuilding"}
& $Python -m PyInstaller --noconfirm --clean EndfieldHUD.spec
if ($LASTEXITCODE) {throw "PyInstaller failed"}
Test-MicrosoftComponent "$bundle\_internal\tools\panel\WebView2Loader.dll"
Test-MicrosoftComponent "$bundle\_internal\tools\panel\MicrosoftEdgeWebview2Setup.exe"
Copy-Item LICENSE, NOTICE, THIRD-PARTY-NOTICES.md, PRIVACY.md, "packaging\README-便携版.txt" -Destination $bundle
$license = & $Python -c "import sys,pathlib; p=pathlib.Path(sys.base_prefix); print(next(str(f) for f in [p/'LICENSE.txt', p/'LICENSE', p/'Lib'/'LICENSE.txt'] if f.is_file()))"
if ($LASTEXITCODE) {throw "Missing CPython license"}
Copy-Item $license -Destination "$bundle\_internal\licenses\Python.txt"
if ($BuildOnly) {return}
if (!$Iscc) {
    $Iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
              ([Environment]::GetFolderPath('ProgramFilesX86') + '\Inno Setup 6\ISCC.exe'),
              "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object {Test-Path $_} | Select-Object -First 1
    if (!$Iscc) { $Iscc = (Get-Command ISCC.exe).Source }
}
& $Iscc "/DMyAppVersion=$version" installer\EndfieldHUD-public.iss
if ($LASTEXITCODE) {throw "Inno Setup failed"}
$setup = "$root\dist\EndfieldHUD-Setup-$version.exe"
$portable = "$root\dist\EndfieldHUD-$version-win-x64.zip"
if (Test-Path $portable) {Remove-Item -LiteralPath $portable}
[IO.Compression.ZipFile]::CreateFromDirectory($bundle,$portable,[IO.Compression.CompressionLevel]::Optimal,$true)
Get-FileHash $setup,$portable | ForEach-Object { $_.Hash.ToLowerInvariant() + '  ' + (Split-Path $_.Path -Leaf) } |
    Set-Content -Encoding ascii "$root\dist\SHA256SUMS.txt"
Get-Content "$root\dist\SHA256SUMS.txt"
