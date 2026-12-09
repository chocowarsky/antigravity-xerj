# Native Google Antigravity Integration (Always-On)

This fork ships a native **Google Antigravity** plugin bundle at
[`plugins/antigravity/xerj/`](../plugins/antigravity/xerj/) designed to make
XERJ Antigravity's **always-on, #1 default search, symbol-navigation, and memory
engine**.

## What the Native Plugin Includes

- **`plugin.json`** — Antigravity plugin manifest (`name: "xerj"`, logo, 3 suggested prompts)
- **`mcp_config.json`** — Registers the `xerj` MCP stdio server (`xerj mcp`)
- **`hooks.json` + `hooks/session_start.py`** — `SessionStart` hook that:
  1. Probes `http://127.0.0.1:9200/` and auto-starts `xerj --detach` if stopped.
  2. Checks if the current workspace is indexed and launches a safe, bounded background `xerj autoindex` for new projects (`<= 2,500` files / `<= 150 MB`, skipping `$HOME` and `.xerj-no-autoindex`).
  3. Injects the active `--prefix` and Search-First directive into the session.
- **`rules/AGENTS.md`** — Always-on Search-First routing table (`xerj_def`, `xerj_references`, `xerj_hybrid_search`, `xerj_search`, `xerj_batch_search`, `xerj_memory_*`, `xerj_hub_*`)
- **5 native skills (`skills/`):** `xerj`, `xerj-hub`, `xerj-memory`, `xerj-find`, `xerj-index`

## Install (Always-On "Ferrari" Setup)

Windows (PowerShell):

```powershell
pwsh ./scripts/install-antigravity.ps1
```

macOS / Linux:

```bash
bash ./scripts/install-antigravity.sh
```

What the installer sets up automatically:
1. Installs `xerj` (`v1.0.0-rc.105+`) if missing.
2. Installs `~/.gemini/config/plugins/xerj` in-place and resolves exact binary paths.
3. Registers the user logon daemon (`xerj-node` via Windows Task Scheduler, or `xerj service install` on Linux/macOS) with `--embed-mode neural` (built-in ~90 MB BERT `all-MiniLM-L6-v2` semantic embeddings; pass `-EmbedMode lexical` / `--embed-mode lexical` to stay 100% offline with zero model download).
4. Starts the node detached and runs `xerj autoindex --skills`.

> **Tip (Zero-Prompt MCP):** On your first `xerj_xerj` tool call in an interactive Antigravity conversation, choose **Always Allow** so subsequent searches and definitions execute seamlessly without permission prompts.

### Direct `agy` CLI Plugin Install (Plugin Only)

```bash
agy plugin install https://github.com/chocowarsky/xerj/tree/main/plugins/antigravity/xerj
```

## Validate & Self-Test

```bash
agy plugin validate --strict ~/.gemini/config/plugins/xerj
```

Run the automated end-to-end self-test (validates plugin, tests `SessionStart` hook, boots an isolated node on port `9299`, runs autoindex + MCP tools, and cleans up):

```powershell
pwsh ./scripts/verify-antigravity.ps1 -ValidateInstalled
```

## Manage or Uninstall the Background Daemon

- **Windows:** `schtasks /Query /TN xerj-node` | Remove: `schtasks /Delete /TN xerj-node /F`
- **Linux / macOS:** `xerj service status` | Remove: `xerj service uninstall`
