<#
.SYNOPSIS
  Install XERJ natively into Google Antigravity on Windows.

.DESCRIPTION
  1. Ensures xerj.exe is installed (via https://xerj.org/get.ps1 unless -SkipBinaryInstall).
  2. Installs the native Antigravity plugin from plugins/antigravity/xerj into
     ~/.gemini/config/plugins/xerj and resolves the absolute xerj.exe path in
     the installed mcp_config.json.
  3. Validates the installed plugin with `agy plugin validate --strict` when agy is available.
  4. Optionally starts the local XERJ node (-StartNode).
#>
[CmdletBinding()]
param(
  [string]$Url = "http://localhost:9200",
  [string]$DataDir = (Join-Path $HOME "xerj-data"),
  [switch]$SkipBinaryInstall,
  [switch]$StartNode,
  [switch]$Force
)

$ErrorActionPreference = 'Stop'

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Yellow }
function Write-Okay($msg) { Write-Host " ok  $msg" -ForegroundColor Green }

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PluginSrc = Join-Path $RepoRoot "plugins\antigravity\xerj"
if (-not (Test-Path (Join-Path $PluginSrc "plugin.json"))) {
  throw "Native Antigravity plugin source not found at $PluginSrc"
}

function Find-XerjBinary {
  $cmd = Get-Command xerj -ErrorAction SilentlyContinue
  if ($cmd) { return $cmd.Source }
  $defaultBin = Join-Path $env:LOCALAPPDATA "Programs\xerj\xerj.exe"
  if (Test-Path $defaultBin) { return $defaultBin }
  return $null
}

$XerjBin = Find-XerjBinary
if (-not $XerjBin) {
  if ($SkipBinaryInstall) {
    throw "xerj.exe not found and -SkipBinaryInstall was specified."
  }
  Write-Step "Installing xerj.exe via https://xerj.org/get.ps1..."
  Invoke-RestMethod -Uri "https://xerj.org/get.ps1" | Invoke-Expression
  $XerjBin = Find-XerjBinary
  if (-not $XerjBin) {
    throw "xerj.exe was not found after running get.ps1."
  }
}

$version = (& $XerjBin --version 2>&1) | Select-Object -First 1
Write-Okay "Found $XerjBin ($version)"

$PluginDest = Join-Path $HOME ".gemini\config\plugins\xerj"
$PluginParent = Split-Path -Parent $PluginDest
New-Item -ItemType Directory -Force -Path $PluginParent | Out-Null

if (Test-Path $PluginDest) {
  if (-not ($Force -or (Test-Path (Join-Path $PluginDest "plugin.json")))) {
    throw "Destination $PluginDest already exists; pass -Force to overwrite."
  }
} else {
  New-Item -ItemType Directory -Force -Path $PluginDest | Out-Null
}

Write-Step "Installing native Antigravity plugin to $PluginDest..."
# Copy contents in-place so an active Antigravity Language Server directory
# handle on Windows does not block re-installs.
Get-ChildItem -Path $PluginSrc -Force | ForEach-Object {
  Copy-Item -Recurse -Force -Path $_.FullName -Destination $PluginDest
}

# Write absolute xerj binary path into the installed mcp_config.json so GUI
# Antigravity launches find xerj.exe even without inheriting shell PATH.
$McpConfigPath = Join-Path $PluginDest "mcp_config.json"
$mcpConfig = @{
  mcpServers = @{
    xerj = @{
      command = $XerjBin
      args    = @("mcp")
      env     = @{
        XERJ_URL = $Url
      }
    }
  }
}
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($McpConfigPath, ($mcpConfig | ConvertTo-Json -Depth 5) + "`n", $utf8NoBom)
Write-Okay "Configured $McpConfigPath -> $XerjBin"

$AgyCmd = Get-Command agy -ErrorAction SilentlyContinue
if ($AgyCmd) {
  Write-Step "Validating installed plugin with agy plugin validate --strict..."
  & $AgyCmd.Source plugin validate --strict $PluginDest
  if ($LASTEXITCODE -ne 0) {
    throw "agy plugin validate --strict failed with exit code $LASTEXITCODE"
  }
  Write-Okay "Antigravity plugin validation passed"
} else {
  Write-Host "note: agy CLI not found on PATH; skipping agy plugin validate" -ForegroundColor DarkYellow
}

if ($StartNode) {
  $up = $false
  try {
    $null = Invoke-WebRequest -UseBasicParsing -Uri "$Url/" -TimeoutSec 2 -ErrorAction Stop
    $up = $true
  } catch {}

  if ($up) {
    Write-Okay "XERJ node already responding at $Url"
  } else {
    Write-Step "Starting local XERJ node (--insecure --data-dir `"$DataDir`")..."
    New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
    Start-Process -FilePath $XerjBin -ArgumentList "--insecure", "--data-dir", $DataDir -WindowStyle Hidden | Out-Null
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
      Start-Sleep -Milliseconds 500
      try {
        $null = Invoke-WebRequest -UseBasicParsing -Uri "$Url/" -TimeoutSec 2 -ErrorAction Stop
        $ready = $true
        break
      } catch {}
    }
    if ($ready) {
      Write-Okay "XERJ node is live at $Url"
    } else {
      Write-Host "warning: started xerj.exe, but $Url did not respond within 15s" -ForegroundColor DarkYellow
    }
  }
}

Write-Host ""
Write-Host "XERJ is installed natively for Antigravity:" -ForegroundColor White
Write-Host "  Plugin dir: $PluginDest"
Write-Host "  Binary:     $XerjBin"
Write-Host "  Start node: `"$XerjBin`" --insecure --data-dir `"$DataDir`""
Write-Host "  Index repo: `"$XerjBin`" autoindex <folder> --prefix <name>"
