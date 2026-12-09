# Native Google Antigravity Integration

This fork ships a native **Google Antigravity** plugin bundle at
[`plugins/antigravity/xerj/`](../plugins/antigravity/xerj/) and one-command
installers for Windows, macOS, and Linux.

## What the Native Plugin Includes

- **`plugin.json`** — Antigravity plugin manifest (`name: "xerj"`, logo, 3 suggested prompts)
- **`mcp_config.json`** — Registers the `xerj` MCP stdio server (`xerj mcp`)
- **`rules/AGENTS.md`** — Search-first guidance (`xerj_def`, `xerj_references`, `xerj_search`, `xerj_batch_search`)
- **5 native skills (`skills/`):**
  - `xerj` — Code search, `xerj autoindex`, and reference coding
  - `xerj-hub` — Corpus Hub lookup (`xerj_hub_find`, `xerj_hub_ask`, `xerj_hub_def`)
  - `xerj-memory` — Cross-session memory (`xerj_memory_*`) and Second Brain graph (`xerj_brain_*`)
  - `xerj-find` — Document search with file/page/slide/sheet citations
  - `xerj-index` — Incremental local document folder indexing

## Install

### Option A: One-command installer (installs binary + native plugin)

Windows (PowerShell):

```powershell
pwsh ./scripts/install-antigravity.ps1
```

Pass `-StartNode` to also start a loopback XERJ node automatically.

macOS / Linux:

```bash
bash ./scripts/install-antigravity.sh
```

Pass `--start-node` to also start a loopback XERJ node automatically.

### Option B: Direct install via `agy` CLI

1. Install the `xerj` binary (`irm https://xerj.org/get.ps1 | iex` on Windows, or `curl -fsSL https://xerj.org/get | sh` on macOS/Linux).
2. Install the plugin directly from GitHub:

```bash
agy plugin install https://github.com/chocowarsky/xerj/tree/main/plugins/antigravity/xerj
```

3. Start a local node (keep `--data-dir` outside any folder you index):

```bash
xerj --insecure --data-dir ~/xerj-data
```

## Validate

```bash
agy plugin validate --strict ~/.gemini/config/plugins/xerj
```

Run the end-to-end self-test (validates the plugin, starts an isolated temporary
node on port `9299`, autoindexes sample files, exercises MCP tools, and cleans up):

```powershell
pwsh ./scripts/verify-antigravity.ps1 -ValidateInstalled
```
