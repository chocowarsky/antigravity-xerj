# XERJ Native Plugin for Antigravity

Always-on, zero-touch native Antigravity plugin bundle for
[`antigravity-xerj`](https://github.com/chocowarsky/antigravity-xerj), the
Antigravity-native fork of [`xerj-org/xerj`](https://github.com/xerj-org/xerj).

## Included

- `plugin.json` — Antigravity plugin manifest (strictly validated)
- `mcp_config.json` — Registers the `xerj` MCP server (`xerj mcp`)
- `hooks.json`, `hooks/run_session_start.cmd`, `hooks/session_start.py` — Cross-platform `SessionStart` hook emitting Antigravity `injectSteps` protojson to auto-start the local loopback node (`--detach`), background-index safe workspaces, detect existing custom prefixes, and inject the active prefix
- `rules/AGENTS.md` — Always-on Search-First routing rule (`xerj_def`, `xerj_references`, `xerj_hybrid_search`, `xerj_search`, `xerj_batch_search`, `xerj_plan`, `xerj_memory_*`, `xerj_brain_*`, `xerj_hub_*`)
- `skills/`:
  - `xerj` — Code search, `xerj autoindex`, and reference coding
  - `xerj-hub` — Corpus Hub queries (`xerj_hub_find`, `xerj_hub_ask`, `xerj_hub_def`)
  - `xerj-memory` — Cross-session memory (`xerj_memory_*`) & Second Brain graph (`xerj_brain_*`)
  - `xerj-find` — Document search with file/page/slide/sheet citations
  - `xerj-index` — Incremental local document folder indexing

## Quick Install (Always-On "Ferrari" Setup)

Windows (PowerShell 5.1+ or `pwsh`):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-antigravity.ps1
```

macOS / Linux:

```bash
bash ./scripts/install-antigravity.sh
```

Or install directly from the repository root via `agy` CLI (after installing `xerj` on `PATH`):

```bash
agy plugin install https://github.com/chocowarsky/antigravity-xerj
```
