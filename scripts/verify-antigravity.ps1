<#
.SYNOPSIS
  End-to-end verification wrapper for the native XERJ Antigravity integration.

.DESCRIPTION
  Delegates full multi-format autoindex, 25-tool MCP matrix, SessionStart hook
  state matrix (custom prefix reuse, polyglot launcher, fail-open, admin.key auth),
  stale reanchoring, and optional neural + benchmark checks to
  tests/antigravity/verify_e2e.py.
#>
[CmdletBinding()]
param(
  [int]$Port = 9299,
  [switch]$ValidateInstalled,
  [switch]$Neural,
  [switch]$Benchmark,
  [string]$JsonOut = ""
)

$ErrorActionPreference = 'Stop'

$RepoRoot = Split-Path -Parent $PSScriptRoot
$VerifyPy = Join-Path $RepoRoot "tests\antigravity\verify_e2e.py"
if (-not (Test-Path $VerifyPy)) {
  throw "Verification runner not found at $VerifyPy"
}

$PyCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PyCmd -or ($PyCmd.Source -match "WindowsApps")) {
  $PyCmd = Get-Command python3 -ErrorAction SilentlyContinue
}
if (-not $PyCmd) {
  throw "python/python3 is required to run verify_e2e.py"
}

$XerjCmd = Get-Command xerj -ErrorAction SilentlyContinue
$XerjBin = if ($XerjCmd) {
  $XerjCmd.Source
} elseif (Test-Path (Join-Path $env:LOCALAPPDATA "Programs\xerj\xerj.exe")) {
  Join-Path $env:LOCALAPPDATA "Programs\xerj\xerj.exe"
} else {
  throw "xerj.exe not found. Run scripts/install-antigravity.ps1 first."
}

$argsList = @($VerifyPy, "--binary", $XerjBin, "--port", "$Port")
if ($ValidateInstalled) { $argsList += "--validate-installed" }
if ($Neural) { $argsList += "--neural" }
if ($Benchmark) { $argsList += "--benchmark" }
if ($JsonOut) { $argsList += @("--json-out", $JsonOut) }

& $PyCmd.Source @argsList
if ($LASTEXITCODE -ne 0) {
  throw "Antigravity E2E verification failed with exit code $LASTEXITCODE"
}
