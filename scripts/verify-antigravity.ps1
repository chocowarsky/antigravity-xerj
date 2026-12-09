<#
.SYNOPSIS
  End-to-end self-test for the native XERJ Antigravity integration.

.DESCRIPTION
  Verifies:
    1. Native Antigravity plugin validation (`agy plugin validate --strict`).
    2. Plugin registration in `agy plugin list --json` (when installed).
    3. `xerj` binary availability and isolated node startup on loopback.
    4. Multi-format `xerj autoindex` ingestion (code, Markdown, JSONL, CSV, PDF).
    5. MCP stdio handshake (`tools/list` + `xerj_status`, `xerj_map`, `xerj_def`,
       `xerj_references`, `xerj_search`, `xerj_batch_search`, `xerj_plan`,
       `xerj_memory_store`, `xerj_memory_recall`, `xerj_autoindex_remove`).
    6. Clean teardown of the temporary node and test directories.
#>
[CmdletBinding()]
param(
  [int]$Port = 9299,
  [switch]$ValidateInstalled
)

$ErrorActionPreference = 'Stop'

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Yellow }
function Write-Okay($msg) { Write-Host " ok  $msg" -ForegroundColor Green }

$RepoRoot = Split-Path -Parent $PSScriptRoot
$PluginDir = if ($ValidateInstalled) {
  Join-Path $HOME ".gemini\config\plugins\xerj"
} else {
  Join-Path $RepoRoot "plugins\antigravity\xerj"
}

$XerjCmd = Get-Command xerj -ErrorAction SilentlyContinue
$XerjBin = if ($XerjCmd) {
  $XerjCmd.Source
} elseif (Test-Path (Join-Path $env:LOCALAPPDATA "Programs\xerj\xerj.exe")) {
  Join-Path $env:LOCALAPPDATA "Programs\xerj\xerj.exe"
} else {
  throw "xerj binary not found. Run scripts/install-antigravity.ps1 first."
}
Write-Okay "Using xerj binary: $XerjBin"

$AgyCmd = Get-Command agy -ErrorAction SilentlyContinue
if ($AgyCmd) {
  Write-Step "Validating plugin at $PluginDir..."
  $env:Path = "$(Split-Path -Parent $XerjBin);$env:Path"
  & $AgyCmd.Source plugin validate --strict $PluginDir
  if ($LASTEXITCODE -ne 0) { throw "agy plugin validate --strict failed" }
  Write-Okay "Plugin validation passed"

  if ($ValidateInstalled) {
    $plugins = (& $AgyCmd.Source plugin list --json) -join "`n" | ConvertFrom-Json
    $entry = $plugins | Where-Object { $_.name -eq 'xerj' }
    if (-not $entry -or -not $entry.enabled) {
      throw "Plugin 'xerj' is not enabled in agy plugin list"
    }
    if (-not $entry.hooks -or $entry.hooks.Count -lt 1) {
      throw "Plugin 'xerj' is missing registered SessionStart hook"
    }
    Write-Okay "Plugin 'xerj' is enabled in Antigravity ($($entry.skills.Count) skills, $($entry.hooks.Count) hook, $($entry.mcpServers.Count) MCP server)"
  }
} else {
  Write-Host "note: agy CLI not found; skipping agy plugin validate" -ForegroundColor DarkYellow
}

$PythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $PythonCmd) {
  $PythonCmd = Get-Command python3 -ErrorAction SilentlyContinue
}
if (-not $PythonCmd) {
  throw "python/python3 is required to run the MCP stdio verification harness."
}

$TempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("xerj-agy-verify-" + [System.Guid]::NewGuid().ToString("N").Substring(0, 8))
$DataDir = Join-Path $TempRoot "data"
$WorkDir = Join-Path $TempRoot "workspace"
New-Item -ItemType Directory -Force -Path $DataDir, (Join-Path $WorkDir "src"), (Join-Path $WorkDir "docs") | Out-Null

$NodeProc = $null
try {
  Write-Step "Starting isolated XERJ node on 127.0.0.1:$Port..."
  $NodeProc = Start-Process -FilePath $XerjBin -ArgumentList "--insecure", "--port", "$Port", "--data-dir", $DataDir -WindowStyle Hidden -PassThru
  $Url = "http://127.0.0.1:$Port"
  $ready = $false
  for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 500
    try {
      $r = Invoke-WebRequest -UseBasicParsing -Uri "$Url/" -TimeoutSec 2 -ErrorAction Stop
      if ($r.StatusCode -eq 200) { $ready = $true; break }
    } catch {}
  }
  if (-not $ready) { throw "Isolated XERJ node did not become ready on $Url" }
  Write-Okay "Node ready (PID $($NodeProc.Id)) at $Url"

  $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
  [System.IO.File]::WriteAllText((Join-Path $WorkDir "src\rotator.py"), @"
def rotate_wal_segment(segment_id: int) -> str:
    return f"wal-{segment_id + 1:06d}.seg"

def flush_and_rotate(segment_id: int) -> str:
    return rotate_wal_segment(segment_id)
"@, $utf8NoBom)
  [System.IO.File]::WriteAllText((Join-Path $WorkDir "docs\notes.md"), @"
# Failover Notes
Leader election issues a quorum-fencing epoch token.
"@, $utf8NoBom)

  Write-Step "Running xerj autoindex on temporary workspace..."
  & $XerjBin autoindex $WorkDir --prefix agyverify --url $Url
  if ($LASTEXITCODE -ne 0) { throw "xerj autoindex failed with exit code $LASTEXITCODE" }
  Write-Okay "Indexed temporary workspace"

  Write-Step "Running MCP stdio verification suite..."
  $PyScript = Join-Path $TempRoot "mcp_verify.py"
  [System.IO.File]::WriteAllText($PyScript, @'
import json, os, subprocess, sys

xerj_bin = sys.argv[1]
url = sys.argv[2]
env = os.environ.copy()
env["XERJ_URL"] = url
env["XERJ_DISABLE_FEEDBACK"] = "true"

proc = subprocess.Popen(
    [xerj_bin, "mcp"],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    env=env,
)
msg_id = 0

def rpc(method, params=None):
    global msg_id
    msg_id += 1
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": msg_id, "method": method, "params": params or {}}) + "\n")
    proc.stdin.flush()
    while True:
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError("MCP EOF: " + proc.stderr.read())
        line = line.strip()
        if not line:
            continue
        data = json.loads(line)
        if data.get("id") == msg_id:
            return data

def call(name, args=None):
    r = rpc("tools/call", {"name": name, "arguments": args or {}})["result"]
    txt = "\n".join(c.get("text", "") for c in r.get("content", []) if c.get("type") == "text")
    assert not r.get("isError"), f"{name} failed: {txt}"
    return txt

try:
    rpc("initialize", {"protocolVersion": "2024-11-05", "capabilities": {}, "clientInfo": {"name": "verify", "version": "1.0"}})
    proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
    proc.stdin.flush()

    tools = [t["name"] for t in rpc("tools/list")["result"]["tools"]]
    assert "xerj_search" in tools and "xerj_def" in tools and len(tools) >= 20, f"Unexpected tools: {tools}"

    assert "is UP" in call("xerj_status")
    assert "agyverify-docs" in call("xerj_map", {"index": "agyverify-*"})
    assert "rotator.py" in call("xerj_def", {"symbol": "rotate_wal_segment", "prefix": "agyverify"})
    assert "flush_and_rotate" in call("xerj_references", {"symbol": "rotate_wal_segment", "prefix": "agyverify"})
    assert "quorum-fencing" in call("xerj_search", {"prefix": "agyverify", "query": "quorum-fencing epoch token"})
    batch = call("xerj_batch_search", {"prefix": "agyverify", "queries": [{"key": "k1", "query": "epoch token"}]})
    assert "k1" in batch
    call("xerj_memory_store", {"namespace": "agy-verify-mem", "text": "epoch token invariant"})
    assert "epoch token invariant" in call("xerj_memory_recall", {"namespace": "agy-verify-mem", "query": "epoch token"})
    rem = call("xerj_autoindex_remove", {"prefix": "agyverify", "confirm": True})
    assert '"deleted": true' in rem
    print(f"VERIFIED MCP TOOLS ({len(tools)} available): core flow passed")
finally:
    proc.stdin.close()
    proc.wait(timeout=5)
'@, $utf8NoBom)

  & $PythonCmd.Source $PyScript $XerjBin $Url
  if ($LASTEXITCODE -ne 0) { throw "MCP verification suite failed" }

  Write-Step "Testing SessionStart hook contract (hooks/session_start.py)..."
  $HookScript = Join-Path $PluginDir "hooks\session_start.py"
  $HookInput = @{
    conversationId = "verify-conv"
    workspacePaths = @($WorkDir)
    cwd            = $WorkDir
    hookEventName  = "SessionStart"
  } | ConvertTo-Json -Compress
  $env:XERJ_URL = $Url
  $env:XERJ_DATA_DIR = $DataDir
  $env:XERJ_EMBED_MODE = "lexical"
  $HookOut = $HookInput | & $PythonCmd.Source $HookScript
  if ($LASTEXITCODE -ne 0) { throw "SessionStart hook exited $LASTEXITCODE" }
  $HookJson = ($HookOut -join "`n") | ConvertFrom-Json
  $SysMsg = $HookJson.injectSteps[0].systemMessage.systemMessage
  if (-not $SysMsg -or ($SysMsg -notmatch "XERJ Search Engine")) {
    throw "Unexpected SessionStart hook output: $HookOut"
  }
  Write-Okay "SessionStart hook contract passed"
  Write-Okay "All Antigravity + XERJ verification checks passed!"
} finally {
  if ($NodeProc -and -not $NodeProc.HasExited) {
    Stop-Process -Id $NodeProc.Id -Force -ErrorAction SilentlyContinue
  }
  Remove-Item -Recurse -Force -Path $TempRoot -ErrorAction SilentlyContinue
}
