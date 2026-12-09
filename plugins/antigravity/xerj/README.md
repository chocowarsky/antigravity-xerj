# XERJ Native Plugin for Antigravity

Always-on, zero-touch native Antigravity plugin bundle for
[XERJ](https://github.com/chocowarsky/xerj), the local-first Rust search engine
and MCP server for AI agents.

## Included

- `plugin.json` — Antigravity plugin manifest (strictly validated)
- `mcp_config.json` — Registers the `xerj` MCP server (`xerj mcp`)
- `hooks.json` & `hooks/session_start.py` — `SessionStart` hook that auto-starts the local loopback XERJ node (`--detach`), background-indexes safe workspaces, and injects the active prefix
- `rules/AGENTS.md` — Search-first routing rule (`xerj_def`, `xerj_references`, `xerj_hybrid_search`, `xerj_search`, `xerj_batch_search`, `xerj_memory_*`)
- `skills/`:
  - `xerj` — Code search, `xerj autoindex`, and reference coding
  - `xerj-hub` — Corpus Hub queries (`xerj_hub_find`, `xerj_hub_ask`, `xerj_hub_def`)
  - `xerj-memory` — Cross-session memory (`xerj_memory_*`) & Second Brain graph (`xerj_brain_*`)
  - `xerj-find` — Document search with file/page/slide/sheet citations
  - `xerj-index` — Incremental local document folder indexing

## Quick Install (Always-On "Ferrari" Setup)

Windows PowerShell (registers logon task `xerj-node`, starts neural node, indexes skills, installs plugin):

```powershell
pwsh ./scripts/install-antigravity.ps1
```

macOS / Linux (installs `xerj service`, starts neural node, indexes skills, installs plugin):

```bash
bash ./scripts/install-antigravity.sh
```

Or install only the plugin bundle directly via `agy` CLI:

```bash
agy plugin install https://github.com/chocowarsky/xerj/tree/main/plugins/antigravity/xerj
```
