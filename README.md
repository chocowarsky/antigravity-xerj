<div align="center">

<img src="assets/logo.svg" alt="antigravity-xerj logo" width="88" height="88" />

# antigravity-xerj (`xerj`)

[![Antigravity CI](https://github.com/chocowarsky/antigravity-xerj/actions/workflows/antigravity-plugin.yml/badge.svg)](https://github.com/chocowarsky/antigravity-xerj/actions/workflows/antigravity-plugin.yml)
[![Upstream](https://img.shields.io/badge/upstream-xerj--org%2Fxerj-ffc400?style=flat-square)](https://github.com/xerj-org/xerj)
[![Antigravity Native](https://img.shields.io/badge/Antigravity-native%20plugin-1f6feb?style=flat-square)](./docs/ANTIGRAVITY.md)
[![MCP Tools](https://img.shields.io/badge/MCP-25%20tools%20verified-00b3a4?style=flat-square)](./docs/ANTIGRAVITY_VERIFICATION.md)
[![Rust](https://img.shields.io/badge/engine-Rust%20v1.0.0--rc.105-000000?style=flat-square&logo=rust)](./engine)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue?style=flat-square)](./LICENSE)

> **Antigravity-native fork of [`xerj-org/xerj`](https://github.com/xerj-org/xerj)** · Always-on local AI search engine (neural BERT `all-MiniLM-L6-v2` + BM25 + hybrid) · **25 verified MCP tools** · `SessionStart` auto-wake & workspace auto-index hook · **5 progressive skills** · Search-First `rules/AGENTS.md` · `xerj init --platform antigravity` · Cross-platform CI-verified E2E suite.

</div>

---

## What is this?

`antigravity-xerj` turns XERJ from a generic standalone CLI/MCP binary into a **first-class, zero-touch native Google Antigravity plugin and engine fork**. Install once and Antigravity automatically wakes the local XERJ daemon, discovers or safely auto-indexes your active workspace, enforces Search-First symbol navigation before blind `grep`/`read_file` scans, and persists cross-session agent memory + Second Brain links locally.

Four layers work together natively inside Antigravity:

- **Wake & Index (`hooks/session_start.py` + `hooks/run_session_start.cmd`)** — Fires on Antigravity `SessionStart` using native `injectSteps` protojson (`{"injectSteps":[{"systemMessage":...}]}`), starts the detached local node if stopped, detects custom existing prefixes (`doc_kind: "run"`) without duplicating indices, safely auto-indexes new bounded workspaces (`<= 2,500` files / `<= 150 MB`), and supports both `--insecure` and authenticated `admin.key` loopback nodes.
- **Navigate & Search (`rules/AGENTS.md` + `skills/xerj*`)** — Always-on routing rule + 5 progressive skills teaching `xerj_def` (with live `index_stale` reanchoring), `xerj_references`, `xerj_search` (Code, Markdown, JSONL, CSV, text-layer PDF), `xerj_semantic_search` / `xerj_hybrid_search` (neural BERT), `xerj_batch_search`, `xerj_plan`, `xerj_code_search`, and `xerj_hub_*`.
- **Remember & Link (`xerj_memory_*` + `xerj_brain_*`)** — Local persistent memory (`/_memory/{ns}`) and bi-temporal Second Brain evidence graphs (`/_graph/{brain}`) with `as_of` replay.
- **Wire & Prove (`xerj init --platform antigravity` + `tests/antigravity/verify_e2e.py`)** — Native Rust CLI project wiring (`.agents/mcp_config.json`, `.agents/skills/xerj*/SKILL.md`) plus an automated 25-tool E2E harness verified across Linux, Windows, and Rust CI.

---

## Quickstart

### Option A — Always-On Native Antigravity Setup (Recommended)

Windows (standard Windows PowerShell 5.1 or `pwsh`):

```powershell
git clone https://github.com/chocowarsky/antigravity-xerj.git
cd antigravity-xerj
powershell -ExecutionPolicy Bypass -File .\scripts\install-antigravity.ps1
```

macOS / Linux:

```bash
git clone https://github.com/chocowarsky/antigravity-xerj.git
cd antigravity-xerj
bash ./scripts/install-antigravity.sh
```

What this installs & configures automatically:
1. Installs official `xerj` (`v1.0.0-rc.105+`) if not already present.
2. Installs the native Antigravity plugin to `~/.gemini/config/plugins/xerj/` and runs `agy plugin validate --strict`.
3. Registers the background logon daemon (`xerj-node` Task Scheduler / Startup launcher on Windows; `xerj service install` on macOS/Linux) in `--embed-mode neural` (pass `-EmbedMode lexical` / `--embed-mode lexical` to stay 100% offline).
4. Optional flags: `-WithModel` / `--with-model` (wires `--facts-model-dir` for XERJ Query-1 `xerj_facts_ask`), `-Secure` / `--secure` (enables `admin.key` API-key auth).
5. Runs `xerj autoindex --skills` so installed Antigravity skills are searchable too.

If Windows cannot find `xerj`, check how you installed the binary. The PowerShell installer (`get.ps1`) uses `%LOCALAPPDATA%\Programs\xerj`. The shell installer uses `~/.local/bin`, including on Windows under Git Bash. Restart your terminal and editor after changing `PATH`.

### Option B — Direct `agy` CLI Install (Root Plugin)

After installing `xerj` on your `PATH`, install directly from the repository root:

```bash
agy plugin install https://github.com/chocowarsky/antigravity-xerj
```

*(Or from a local clone: `agy plugin install /path/to/antigravity-xerj`.)*

### Option C — Project-Local Wiring (`xerj init`)

When building from this fork's Rust engine (`engine/crates/xerj-autoindex/src/init.rs`):

```bash
xerj init --platform antigravity
```

This detects `.agents/` (or creates it with `--platform antigravity`) and writes `.agents/mcp_config.json`, `.agents/skills/xerj/SKILL.md`, `.agents/skills/xerj-hub/SKILL.md`, and an `AGENTS.md` section.

### Running a local node manually

Skip this step if the installer already started a service. Keep the node's data directory **outside any folder you will autoindex**. Otherwise the indexer can read its own changing storage. For example, keep the project in `~/my-project` and the data in `~/xerj-data`.

Start the authenticated node in a shell, then wait for first startup to create the key before running the client commands.

```sh
xerj --data-dir ~/xerj-data &
# After the node starts
export XERJ_API_KEY="$(cat ~/xerj-data/admin.key)"
xerj autoindex ~/my-project
```

For a disposable local test on a single-user machine, you can instead start a loopback-only node with `xerj --insecure --data-dir ~/xerj-data &`. This mode disables authentication and TLS. Keep it off shared hosts and networks.

---

## Why This Is Native Antigravity

| Surface | Upstream / Other Harnesses | `antigravity-xerj` (Native) |
|---|---|---|
| **Root Manifest** | `.claude-plugin/plugin.json` | Root [`plugin.json`](./plugin.json) (`displayName`, `logo`, 3 `suggestedPrompts`) passing `agy plugin validate --strict` |
| **MCP Config** | `.mcp.json` / `.cursor/mcp.json` | [`mcp_config.json`](./mcp_config.json) (`XERJ_URL=http://127.0.0.1:9200`, `XERJ_EMBED_MODE=neural`) |
| **Lifecycle Hook** | Claude `PreToolUse` / Gemini `AfterTool` | [`hooks.json`](./hooks.json) `SessionStart` via polyglot [`run_session_start.cmd`](./hooks/run_session_start.cmd) emitting `injectSteps` protojson |
| **Always-On Rule** | `CLAUDE.md` / `.cursor/rules/*.mdc` | [`rules/AGENTS.md`](./rules/AGENTS.md) Search-First routing table (active whenever plugin is enabled) |
| **Progressive Skills** | `.claude/skills/` | 5 skills in [`skills/`](./skills/): `xerj`, `xerj-find`, `xerj-hub`, `xerj-index`, `xerj-memory` |
| **Project CLI (`xerj init`)** | `claude`, `cursor`, `codex`, `gemini`, … | Added `Platform::Antigravity` (`.agents/mcp_config.json`, `.agents/skills/`) |

---

## Verified Proof & Benchmarks

Every claim in this fork is backed by automated, reproducible verification in [`docs/ANTIGRAVITY_VERIFICATION.md`](./docs/ANTIGRAVITY_VERIFICATION.md) and [`tests/antigravity/verify_e2e.py`](./tests/antigravity/verify_e2e.py):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify-antigravity.ps1 -ValidateInstalled -Neural -Benchmark
```

```bash
bash ./scripts/verify-antigravity.sh --benchmark
```

- **Plugin contract:** `agy plugin validate --strict` passes on repo root, `plugins/antigravity/xerj/`, and installed `~/.gemini/config/plugins/xerj/` (`skills 5 · rules 1 · hooks 1 · mcpServers 1`).
- **25/25 MCP tools verified:** `xerj_status`, `xerj_map`, `xerj_index_budget`, `xerj_def` (including live `index_stale` `reanchored: true`), `xerj_references`, `xerj_search` (Code, Markdown, JSONL, CSV, text-layer PDF), `xerj_semantic_search` (BERT zero-keyword recall), `xerj_hybrid_search`, `xerj_vector_search`, `xerj_batch_search`, `xerj_plan` (valid DSL + `422` abstention), `xerj_memory_store`, `xerj_memory_recall`, `xerj_brain_overview`, `xerj_brain_link`, `xerj_brain_ego`, `xerj_brain_unlink`, `xerj_sources`, `xerj_code_search`, `xerj_hub_find`, `xerj_hub_ask`, `xerj_hub_def`, `xerj_field_report`, `xerj_corpus_feedback`, `xerj_autoindex_remove`.
- **`SessionStart` hook matrix verified:** custom-prefix reuse (`doc_kind: "run"`), Windows/POSIX polyglot launcher, missing-binary fail-open, `.xerj-no-autoindex` opt-out, and authenticated loopback `admin.key` nodes.
- **GitHub Actions CI ([`.github/workflows/antigravity-plugin.yml`](./.github/workflows/antigravity-plugin.yml)):** verified green across `ubuntu-latest` (`verify-antigravity.sh`), `windows-latest` (`verify-antigravity.ps1`), and `cargo test --locked -p xerj-autoindex init::`.

---

## Documentation & Upstream Reference

- **Antigravity Integration Guide:** [`docs/ANTIGRAVITY.md`](./docs/ANTIGRAVITY.md)
- **Verification Receipt & Benchmarks:** [`docs/ANTIGRAVITY_VERIFICATION.md`](./docs/ANTIGRAVITY_VERIFICATION.md)
- **Upstream XERJ README & Engine Docs:** [`docs/UPSTREAM_README.md`](./docs/UPSTREAM_README.md) · [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md) · [`docs/UPSTREAM_AGENTS.md`](./docs/UPSTREAM_AGENTS.md) · [`CHANGELOG.md`](./CHANGELOG.md)
- **Upstream Repository:** [xerj-org/xerj](https://github.com/xerj-org/xerj) (Apache-2.0 [`LICENSE`](./LICENSE))
