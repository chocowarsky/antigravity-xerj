<#
.SYNOPSIS
  Install XERJ natively into Google Antigravity on Windows (always-on setup).

.DESCRIPTION
  1. Ensures xerj.exe is installed (via https://xerj.org/get.ps1 unless -SkipBinaryInstall).
  2. Installs the native Antigravity plugin from plugins/antigravity/xerj into
     ~/.gemini/config/plugins/xerj in-place, resolving absolute xerj.exe and
     python.exe paths into the installed mcp_config.json and hooks.json.
  3. Validates the installed plugin with `agy plugin validate --strict`.
  4. Unless -NoAutoStart:
     - Registers Windows Scheduled Task `xerj-node` at user logon (falling back
       to Startup\xerj-node.vbs if Task Scheduler rejects non-elevated creation).
     - Starts the detached loopback node with `--embed-mode neural` (default).
     - Wires `--facts-model-dir` when `-WithModel` is requested.
     - Runs `xerj autoindex --skills` so Antigravity skills are searchable.
#>
[CmdletBinding()]
param(
  [string]$Url = "http://127.0.0.1:9200",
  [string]$DataDir = (Join-Path $HOME "xerj-data"),
  [ValidateSet("neural", "lexical")]
  [string]$EmbedMode = "neural",
  [string]$ModelDir = (Join-Path $env:LOCALAPPDATA "xerj\model"),
  [switch]$SkipBinaryInstall,
  [switch]$NoAutoStart,
  [switch]$SkipSkillsIndex,
  [switch]$WithModel,
  [switch]$Secure,
  [switch]$Force
)

$ErrorActionPreference = 'Stop'

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Yellow }
function Write-Okay($msg) { Write-Host " ok  $msg" -ForegroundColor Green }

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PluginSrc = if (Test-Path (Join-Path $RepoRoot "plugin.json")) {
  $RepoRoot
} else {
  Join-Path $RepoRoot "plugins\antigravity\xerj"
}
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
$needModelDownload = $WithModel -and -not (Test-Path (Join-Path $ModelDir "bundle.json"))
if (-not $XerjBin) {
  if ($SkipBinaryInstall) {
    throw "xerj.exe not found and -SkipBinaryInstall was specified."
  }
  Write-Step "Installing xerj.exe via https://xerj.org/get.ps1..."
  if ($WithModel) {
    $env:XERJ_WITH_MODEL = "1"
    $env:XERJ_MODEL_DIR = $ModelDir
  }
  Invoke-RestMethod -Uri "https://xerj.org/get.ps1" | Invoke-Expression
  $XerjBin = Find-XerjBinary
  if (-not $XerjBin) {
    throw "xerj.exe was not found after running get.ps1."
  }
}

$version = (& $XerjBin --version 2>&1) | Select-Object -First 1
Write-Okay "Found $XerjBin ($version)"

if ($WithModel -and -not (Test-Path (Join-Path $ModelDir "bundle.json"))) {
  $tagMatch = [regex]::Match($version, 'v\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?')
  $tag = if ($tagMatch.Success) {
    $tagMatch.Value
  } else {
    (Invoke-RestMethod -UseBasicParsing -Uri "https://api.github.com/repos/xerj-org/xerj/releases/latest").tag_name
  }
  $modelAsset = "xerj-model-bundle-v1-$tag.tar.gz"
  $baseUrl = "https://github.com/xerj-org/xerj/releases/download/$tag"
  $tmpModel = Join-Path ([IO.Path]::GetTempPath()) ("xerj-model-" + [IO.Path]::GetRandomFileName())
  New-Item -ItemType Directory -Force -Path $tmpModel | Out-Null
  try {
    Write-Step "Downloading XERJ Query-1 model bundle $modelAsset (~400 MB)..."
    Invoke-WebRequest -UseBasicParsing -Uri "$baseUrl/$modelAsset" -OutFile (Join-Path $tmpModel $modelAsset)
    Invoke-WebRequest -UseBasicParsing -Uri "$baseUrl/$modelAsset.sha256" -OutFile (Join-Path $tmpModel "$modelAsset.sha256")
    $want = ((Get-Content (Join-Path $tmpModel "$modelAsset.sha256") -Raw) -split '\s+')[0].ToLower()
    $got = (Get-FileHash -Algorithm SHA256 (Join-Path $tmpModel $modelAsset)).Hash.ToLower()
    if ($got -ne $want) {
      throw "Model bundle SHA-256 mismatch (expected $want, got $got)"
    }
    Write-Okay "Model bundle SHA-256 verified"
    $tarExe = Get-Command tar.exe -ErrorAction SilentlyContinue
    if (-not $tarExe) {
      throw "tar.exe not found (built into Windows 10 1803+); cannot extract $modelAsset"
    }
    New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null
    & $tarExe.Source -xzf (Join-Path $tmpModel $modelAsset) -C $ModelDir --strip-components=1
    if ($LASTEXITCODE -ne 0) {
      throw "tar.exe failed to extract $modelAsset into $ModelDir"
    }
  } finally {
    Remove-Item -Recurse -Force -Path $tmpModel -ErrorAction SilentlyContinue
  }
}

$UseFactsModel = $false
if ($WithModel) {
  if (-not (Test-Path (Join-Path $ModelDir "bundle.json"))) {
    throw "XERJ-Query model bundle not found at $ModelDir (expected bundle.json)."
  }
  $UseFactsModel = $true
  Write-Okay "XERJ-Query model bundle verified at $ModelDir"
}

$PluginDest = Join-Path $HOME ".gemini\config\plugins\xerj"
if (Test-Path $PluginDest) {
  if (-not ($Force -or (Test-Path (Join-Path $PluginDest "plugin.json")))) {
    throw "Destination $PluginDest already exists; pass -Force to overwrite."
  }
} else {
  New-Item -ItemType Directory -Force -Path $PluginDest | Out-Null
}

Write-Step "Installing native Antigravity plugin to $PluginDest..."
foreach ($item in @("plugin.json", "mcp_config.json", "hooks.json", "README.md", "assets", "hooks", "rules", "skills")) {
  $itemPath = Join-Path $PluginSrc $item
  if (Test-Path $itemPath) {
    Copy-Item -Recurse -Force -Path $itemPath -Destination $PluginDest
  }
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

# Resolve absolute xerj binary path + runtime env in installed mcp_config.json.
$McpConfigPath = Join-Path $PluginDest "mcp_config.json"
$mcpEnv = @{
  XERJ_URL        = $Url
  XERJ_DATA_DIR   = $DataDir
  XERJ_EMBED_MODE = $EmbedMode
  XERJ_MCP_TOOLS  = "all"
}
if ($Secure) {
  $mcpEnv["XERJ_SECURE"] = "true"
}
if ($UseFactsModel) {
  $mcpEnv["XERJ_FACTS_MODEL_DIR"] = $ModelDir
}
$mcpConfig = @{
  mcpServers = @{
    xerj = @{
      command = $XerjBin
      args    = @("mcp")
      env     = $mcpEnv
    }
  }
}
[System.IO.File]::WriteAllText($McpConfigPath, ($mcpConfig | ConvertTo-Json -Depth 5) + "`n", $utf8NoBom)
Write-Okay "Configured $McpConfigPath -> $XerjBin"

# Resolve absolute python path into installed hooks.json if available; otherwise keep polyglot run_session_start.cmd.
$PyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PyCmd) { $PyCmd = Get-Command python3 -ErrorAction SilentlyContinue }
if ($PyCmd -and ($PyCmd.Source -notmatch "WindowsApps")) {
  $HooksPath = Join-Path $PluginDest "hooks.json"
  $hooksObj = @{
    "xerj-session-bootstrap" = @{
      SessionStart = @(
        @{
          type    = "command"
          command = "`"$($PyCmd.Source)`" hooks/session_start.py"
          timeout = 5
        }
      )
    }
  }
  [System.IO.File]::WriteAllText($HooksPath, ($hooksObj | ConvertTo-Json -Depth 6) + "`n", $utf8NoBom)
  Write-Okay "Configured $HooksPath -> $($PyCmd.Source)"
}

$AgyCmd = Get-Command agy -ErrorAction SilentlyContinue
if ($AgyCmd) {
  Write-Step "Validating installed plugin with agy plugin validate --strict..."
  $env:Path = "$(Split-Path -Parent $XerjBin);$env:Path"
  & $AgyCmd.Source plugin validate --strict $PluginDest
  if ($LASTEXITCODE -ne 0) {
    throw "agy plugin validate --strict failed with exit code $LASTEXITCODE"
  }
  Write-Okay "Antigravity plugin validation passed"
} else {
  Write-Host "note: agy CLI not found on PATH; skipping agy plugin validate" -ForegroundColor DarkYellow
}

function Test-XerjNodeAlive {
  param([string]$TargetUrl, [string]$TargetDataDir)
  try {
    $headers = @{}
    $adminKey = Join-Path $TargetDataDir "admin.key"
    if (Test-Path $adminKey) {
      $key = (Get-Content $adminKey -Raw).Trim()
      if ($key) { $headers["Authorization"] = "ApiKey $key" }
    }
    $null = Invoke-WebRequest -UseBasicParsing -Uri "$TargetUrl/" -Headers $headers -TimeoutSec 2 -ErrorAction Stop
    return $true
  } catch {
    if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 401) {
      return $true
    }
    return $false
  }
}

if (-not $NoAutoStart) {
  New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
  $uri = [System.Uri]$Url
  $port = if ($uri.Port -gt 0) { $uri.Port } else { 9200 }

  $serverFlags = New-Object System.Collections.Generic.List[string]
  $serverFlags.Add("--detach")
  if (-not $Secure) { $serverFlags.Add("--insecure") }
  $serverFlags.Add("--port"); $serverFlags.Add("$port")
  $serverFlags.Add("--data-dir"); $serverFlags.Add($DataDir)
  $serverFlags.Add("--embed-mode"); $serverFlags.Add($EmbedMode)
  if ($UseFactsModel) {
    $serverFlags.Add("--facts-model-dir"); $serverFlags.Add($ModelDir)
  }

  $argQuote = {
    param([string]$s)
    if ($s -match '[\s"]') { "`"$s`"" } else { $s }
  }
  $taskArgs = ($serverFlags | ForEach-Object { & $argQuote $_ }) -join " "
  $taskCmd = "`"$XerjBin`" $taskArgs"

  Write-Step "Registering Windows logon autostart for XERJ (mode: $EmbedMode, secure: $Secure)..."
  $prevEap = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  & schtasks.exe /Create /TN "xerj-node" /SC ONLOGON /RL LIMITED /F /TR $taskCmd 2>&1 | Out-Null
  $schExit = $LASTEXITCODE
  $ErrorActionPreference = $prevEap
  if ($schExit -eq 0) {
    Write-Okay "Registered logon task 'xerj-node' via Task Scheduler"
  } else {
    $startupDir = [Environment]::GetFolderPath('Startup')
    $vbsPath = Join-Path $startupDir "xerj-node.vbs"
    $vbsArgs = $taskArgs.Replace('"', '""')
    $vbsBody = "Set sh = CreateObject(`"WScript.Shell`")`r`nsh.Run `"`"`"$XerjBin`"`" $vbsArgs`", 0, False`r`n"
    [System.IO.File]::WriteAllText($vbsPath, $vbsBody, $utf8NoBom)
    Write-Okay "Registered non-elevated logon launcher at $vbsPath"
  }

  $up = Test-XerjNodeAlive -TargetUrl $Url -TargetDataDir $DataDir
  if ($up) {
    Write-Okay "XERJ node already responding at $Url"
  } else {
    Write-Step "Starting detached XERJ node at $Url (--embed-mode $EmbedMode)..."
    if ($EmbedMode -eq "neural") {
      Write-Host "note: first neural startup downloads ~90 MB BERT model (all-MiniLM-L6-v2)..." -ForegroundColor DarkGray
    }
    Start-Process -FilePath $XerjBin -ArgumentList $serverFlags -WindowStyle Hidden | Out-Null
    $ready = $false
    for ($i = 0; $i -lt 120; $i++) {
      Start-Sleep -Milliseconds 500
      if (Test-XerjNodeAlive -TargetUrl $Url -TargetDataDir $DataDir) {
        $ready = $true
        break
      }
    }
    if ($ready) {
      Write-Okay "XERJ node is live at $Url"
    } else {
      Write-Host "warning: $Url did not respond within 60s (check `"$DataDir\node.log`")" -ForegroundColor DarkYellow
    }
  }

  if (-not $SkipSkillsIndex) {
    if (Test-XerjNodeAlive -TargetUrl $Url -TargetDataDir $DataDir) {
      Write-Step "Starting background skill folder indexing (xerj autoindex --skills)..."
      $skillArgs = @("autoindex", "--skills", "--url", $Url)
      $adminKey = Join-Path $DataDir "admin.key"
      if ($Secure -and (Test-Path $adminKey)) {
        $key = (Get-Content $adminKey -Raw).Trim()
        if ($key) { $skillArgs += @("--api-key", $key) }
      }
      Start-Process -FilePath $XerjBin -ArgumentList $skillArgs -WindowStyle Hidden | Out-Null
      Write-Okay "Background skill indexing launched under prefix 'skills-*'"
    }
  }
}

Write-Host ""
Write-Host "XERJ is installed natively & always-on for Antigravity:" -ForegroundColor White
Write-Host "  Plugin dir:   $PluginDest"
Write-Host "  Binary:       $XerjBin"
Write-Host "  Data dir:     $DataDir"
Write-Host "  Embed mode:   $EmbedMode"
Write-Host "  Auth mode:    $(if ($Secure) { 'api-key (admin.key)' } else { 'insecure (loopback dev)' })"
if ($UseFactsModel) {
  Write-Host "  Query-1 dir:  $ModelDir"
}
Write-Host "  Endpoint:     $Url (console: $Url/_xerj-console/)"
