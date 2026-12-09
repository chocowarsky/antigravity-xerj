# XERJ Native Plugin for Antigravity

Native Antigravity plugin bundle for [XERJ](https://github.com/chocowarsky/xerj),
the local-first Rust search engine and MCP server for AI agents.

## Included

- `plugin.json` — Antigravity plugin manifest (strictly validated)
- `mcp_config.json` — Registers the `xerj` MCP server (`xerj mcp`)
- `rules/AGENTS.md` — Search-first guidance (`xerj_def`, `xerj_references`, `xerj_search`, `xerj_batch_search`)
- `skills/`:
  - `xerj` — Code search, `xerj autoindex`, and reference coding
  - `xerj-hub` — Corpus Hub queries (`xerj_hub_find`, `xerj_hub_ask`, `xerj_hub_def`)
  - `xerj-memory` — Cross-session memory (`xerj_memory_*`) & Second Brain graph (`xerj_brain_*`)
  - `xerj-find` — Document search with file/page/slide/sheet citations
  - `xerj-index` — Incremental local document folder indexing

## Quick Install

### Option 1: One-command installer (installs `xerj` binary + Antigravity plugin)

Windows PowerShell:

```powershell
pwsh ./scripts/install-antigravity.ps1
```

macOS / Linux:

```bash
bash ./scripts/install-antigravity.sh
```

### Option 2: Install plugin directly via `agy` CLI

```bash
agy plugin install https://github.com/chocowarsky/xerj/tree/main/plugins/antigravity/xerj
```

Then start a local XERJ node:

```bash
xerj --insecure --data-dir ~/xerj-data
```
