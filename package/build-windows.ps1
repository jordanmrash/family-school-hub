# Makes "release\Family School Hub Setup.exe", the one file to give a family with a Windows PC. Runs on Windows only.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
Set-Location (Split-Path $PSScriptRoot)
function Must($what) { if ($LASTEXITCODE -ne 0) { throw "$what failed ($LASTEXITCODE)" } }
function Fetch($address, $file, $fingerprint) {
  if (-not (Test-Path $file)) {
    curl.exe --location --fail --retry 3 --silent --show-error --output "$file.part" $address; Must "Download"
    Move-Item "$file.part" $file
  }
  $got = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
  if ($got -ne $fingerprint) { throw "fingerprint of $file is $got, expected $fingerprint" }
}

New-Item -ItemType Directory -Force vendor, release | Out-Null
$model = "Qwen3.5-4B-Q4_K_M.gguf"; $engine = "llama-b13741"
Fetch "https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/$model" "vendor\$model" "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"
Fetch "https://github.com/ggml-org/llama.cpp/releases/download/b13741/$engine-bin-win-vulkan-x64.zip" "vendor\$engine-win.zip" "8e1d647036d8b755c55bcba6d0fd826a0cfed07acfe918573f5dd42f0866b615"

npm --prefix frontend ci --silent; Must "npm ci"
npm --prefix frontend run build; Must "The website"
uv run --directory sync --group desktop pyinstaller --noconfirm --log-level WARN --distpath ../build/dist --workpath ../build/work ../package/desktop.spec; Must "PyInstaller"

# The engine: only what the app runs, with the licenses in its download and the Microsoft files a new PC may not have.
$unpacked = "build\engine"; $inside = "build\dist\Family School Hub\_internal\vendor\$engine"
Remove-Item $unpacked -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive "vendor\$engine-win.zip" $unpacked
$server = Get-ChildItem $unpacked -Recurse -Filter llama-server.exe | Select-Object -First 1
if (-not $server) { throw "the engine has no llama-server.exe" }
New-Item -ItemType Directory -Force $inside | Out-Null
Copy-Item $server.FullName $inside
Get-ChildItem $server.DirectoryName -Filter *.dll | Copy-Item -Destination $inside
Get-ChildItem $unpacked -Recurse -Filter "LICENSE*" | Copy-Item -Destination $inside
foreach ($dll in "msvcp140.dll", "vcruntime140.dll", "vcruntime140_1.dll") {
  if (-not (Test-Path "$inside\$dll")) { Copy-Item "$env:SystemRoot\System32\$dll" $inside }
}
Copy-Item package\licenses\* "build\dist\Family School Hub\_internal\vendor"

if (-not (Test-Path "build\dist\Family School Hub\_internal\LICENSE")) { throw "missing: LICENSE" }

$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Install Inno Setup 6.5.2 or newer first" }
$version = (Select-String -Path sync\appdir.py -Pattern '^VERSION = "(.+)"').Matches[0].Groups[1].Value
& $iscc /Qp "/DAppVersion=$version" package\installer.iss; Must "Inno Setup"
Get-FileHash "release\Family School Hub Setup.exe" -Algorithm SHA256 | Format-List
"{0:N2} GB" -f ((Get-Item "release\Family School Hub Setup.exe").Length / 1GB)
