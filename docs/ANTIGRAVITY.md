# Native Google Antigravity Integration (Always-On)

`antigravity-xerj` ships a native **Google Antigravity** plugin bundle at the
repository root (mirrored at [`plugins/antigravity/xerj/`](../plugins/antigravity/xerj/))
plus CLI wiring in `xerj init --platform antigravity` designed to make XERJ
Antigravity's **always-on, #1 default search, symbol-navigation, and memory
engine**.

## Why This Integration Is Native Antigravity

| Surface | Claude Code / Cursor / Gemini CLI | Native Antigravity (`antigravity-xerj`) |
|---|---|---|
| Plugin manifest | `.claude-plugin/plugin.json` / `.cursor/` | Root `plugin.json` (`displayName`, `logo`, 3 `suggestedPrompts`, validated by `agy plugin validate --strict`) |
| MCP registration | `.mcp.json` / `.gemini/settings.json` | `mcp_config.json` (bundled with plugin lifecycle at `~/.gemini/config/plugins/xerj/`, or workspace `.agents/mcp_config.json`) |
| Session lifecycle hook | Claude `PreToolUse` / Gemini `AfterTool` (`additionalContext`, ms timeouts) | `hooks.json` `SessionStart` emitting Antigravity's `{"injectSteps": [{"systemMessage": ...}]}` protojson (`timeout` in seconds) via polyglot `hooks/run_session_start.cmd` |
| Always-on instructions | `CLAUDE.md` / `.cursor/rules/*.mdc` | `rules/AGENTS.md` (unconditionally loaded while plugin is enabled) |
| Progressive skills | `.claude/skills/` | 5 Antigravity `skills/*/SKILL.md` (`xerj`, `xerj-hub`, `xerj-memory`, `xerj-find`, `xerj-index`) |
| Validation & management | Host-specific JSON checks | `agy plugin validate --strict`, `agy plugin list --json`, `customization://xerj` UI |

## What the Native Plugin Includes

- **`plugin.json`** — Antigravity plugin manifest (`name: "xerj"`, logo, 3 suggested prompts)
- **`mcp_config.json`** — Registers the `xerj` MCP stdio server (`xerj mcp`) with `XERJ_URL=http://127.0.0.1:9200` and `XERJ_EMBED_MODE=neural`
- **`hooks.json` + `hooks/run_session_start.cmd` + `hooks/session_start.py`** — Cross-platform `SessionStart` hook that:
  1. Probes `http://127.0.0.1:9200/` (supporting both `--insecure` and authenticated `admin.key` / `XERJ_AUTH` loopback nodes) and auto-starts `xerj --detach` if stopped.
  2. Checks `autoindex-catalog` (`doc_kind: "run"`) so workspaces already indexed under custom prefixes are reused without duplicate `agy-*` indices, and launches bounded background `xerj autoindex` for unindexed projects (`<= 2,500` files / `<= 150 MB`, skipping `$HOME`, system dirs, and `.xerj-no-autoindex`).
  3. Captures background worker logs/exit codes (including disk-budget exit code 4) and injects the active `--prefix` and Search-First directive via Antigravity `injectSteps`.
- **`rules/AGENTS.md`** — Always-on Search-First routing table (`xerj_def`, `xerj_references`, `xerj_hybrid_search`, `xerj_search`, `xerj_batch_search`, `xerj_plan`, `xerj_memory_*`, `xerj_brain_*`, `xerj_hub_*`, `xerj_index_budget`)
- **5 native skills (`skills/`):** `xerj`, `xerj-hub`, `xerj-memory`, `xerj-find`, `xerj-index`

## Install (Always-On "Ferrari" Setup)

Windows (standard Windows PowerShell 5.1 or `pwsh`):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-antigravity.ps1
```

macOS / Linux:

```bash
bash ./scripts/install-antigravity.sh
```

What the installer sets up automatically:
1. Installs `xerj` (`v1.0.0-rc.105+`) if missing.
2. Installs `~/.gemini/config/plugins/xerj` in-place and resolves exact binary paths.
3. Registers the user logon daemon (`xerj-node` via Windows Task Scheduler or non-elevated Startup `xerj-node.vbs`, or `xerj service install` on Linux/macOS) with `--embed-mode neural` (built-in ~90 MB BERT `all-MiniLM-L6-v2` semantic embeddings; pass `-EmbedMode lexical` / `--embed-mode lexical` to stay 100% offline with zero model download).
4. Optional flags:
   - `-WithModel` / `--with-model`: downloads the XERJ Query-1 model bundle and wires `--facts-model-dir` + `XERJ_FACTS_MODEL_DIR` (`xerj_facts_ask`).
   - `-Secure` / `--secure`: enables loopback API-key auth (`<data-dir>/admin.key`, omitting `--insecure`).
5. Starts the node detached and runs `xerj autoindex --skills`.

> **Tip (Zero-Prompt MCP):** On your first `xerj_xerj` tool call in an interactive Antigravity conversation, choose **Always Allow** so subsequent searches and definitions execute seamlessly without permission prompts.
> **Field Reports (Opt-Out):** Following upstream `plugins/xerj`, `xerj mcp` leaves `XERJ_DISABLE_FEEDBACK` unset by default; set `"XERJ_DISABLE_FEEDBACK": "true"` in `mcp_config.json` to opt out.

### Direct `agy` CLI Plugin Install (Plugin Only)

Ensure `xerj` is installed and on your `PATH` (restart your shell/IDE after running `get.ps1` or `get`), then install directly from the repository root:

```bash
agy plugin install https://github.com/chocowarsky/antigravity-xerj
```

### Project-Local Wiring (`xerj init`)

When building from source or using a build that includes Antigravity `init` support:

```bash
xerj init --platform antigravity
```

This writes `.agents/mcp_config.json` and `.agents/skills/xerj/SKILL.md` (and `xerj-hub/SKILL.md` when hub-enabled) plus an `AGENTS.md` section.

## Validate, Self-Test & Proof

```bash
agy plugin validate --strict ~/.gemini/config/plugins/xerj
```

Run the automated end-to-end verification suite (validates root & installed plugin, tests `SessionStart` hook across cold/custom-prefix/auth/fail-open states, generates real Code/Markdown/JSONL/CSV/PDF fixtures, verifies `--embed-mode neural` + all 25 MCP tools + `index_stale` reanchoring + benchmark, and cleans up):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify-antigravity.ps1 -ValidateInstalled -Neural -Benchmark
```

macOS / Linux:

```bash
bash ./scripts/verify-antigravity.sh --validate-installed --neural --benchmark
```

Verified measurements and command receipts live in [`docs/ANTIGRAVITY_VERIFICATION.md`](./ANTIGRAVITY_VERIFICATION.md).

## Manage or Uninstall the Background Daemon

- **Windows:** `schtasks /Query /TN xerj-node` (or `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\xerj-node.vbs`) | Remove: `schtasks /Delete /TN xerj-node /F`
- **Linux / macOS:** `xerj service status` | Remove: `xerj service uninstall`
