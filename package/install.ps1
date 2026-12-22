# Installs or updates Family School Hub for this Windows user, then opens it.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$app = if ($env:FAMILY_HUB_HOME) { $env:FAMILY_HUB_HOME } else { Join-Path $env:LOCALAPPDATA "FamilySchoolHubApp" }
$version = "@UV@"
try {
  Write-Host "Setting up Family School Hub. The first time takes a few minutes..."
  New-Item -ItemType Directory -Force "$app\bin", "$app\app" | Out-Null
  $env:UV_CACHE_DIR = "$app\cache"; $env:UV_PYTHON_INSTALL_DIR = "$app\python"; $env:UV_NO_CONFIG = "1"
  $uv = "$app\bin\uv.exe"
  if (-not (Test-Path $uv) -or -not ((& $uv --version) -like "uv $version*")) {
    $env:UV_UNMANAGED_INSTALL = "$app\bin"
    Invoke-RestMethod "https://astral.sh/uv/$version/install.ps1" | Invoke-Expression
  }
  try {
    Invoke-WebRequest -UseBasicParsing -Method Post -Uri "http://127.0.0.1:47800/api/quit" -Body "{}" -ContentType "application/json" -Headers @{ Origin = "http://127.0.0.1:47800" } -TimeoutSec 5 | Out-Null
    Start-Sleep 2
  } catch { }
  robocopy $PSScriptRoot "$app\app" /MIR /XD .venv /NFL /NDL /NJH /NJS /NP | Out-Null
  if ($LASTEXITCODE -ge 8) { throw "The files could not be copied." }
  & $uv sync --quiet --frozen --no-dev --managed-python --python 3.14 --project "$app\app\sync"
  if ($LASTEXITCODE -ne 0) { throw "The app's parts could not be downloaded." }
  & "$app\app\sync\.venv\Scripts\python.exe" "$app\app\sync\app.py"
  if ($LASTEXITCODE -ne 0) { throw "The app did not start." }
} catch {
  Write-Host ""
  Write-Host "Setup did not finish: $_"
  Write-Host "Check your internet connection, then open this file again."
  exit 1
}
