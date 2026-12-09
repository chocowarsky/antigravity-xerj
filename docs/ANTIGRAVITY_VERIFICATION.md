# Antigravity Native XERJ Verification Receipt

Recorded on **2026-12-09** against **`chocowarsky/antigravity-xerj`** (`main`) using official release binary **`xerj v1.0.0-rc.105`** on **Windows 11 (`x86_64`)** with **Google Antigravity (`agy.exe`)** and **Python 3.14**.

## 1. Pre-Fix Audit: Failing Controls Observed Before Fixes

| Defect Found | Observed Failing Evidence Before Fix | Fix Applied |
|---|---|---|
| `find_existing_prefix()` always returned `None` | `session_start.py` queried `doc_kind: "dataset"` for `root`/`prefix` (absent in `autoindex-catalog` schema) and its `doc_kind: "run"` fallback omitted `"prefix"` and returned `None`, causing duplicate `agy-*` indices on already-indexed repos. | Updated `find_existing_prefix()` in `plugins/antigravity/xerj/hooks/session_start.py` to query `doc_kind: "run"` with `size: 200`, `prefix`, normalized `root`, and live `prefix_has_indices()` confirmation. |
| `xerj_sources` misused for prefix discovery | Calling `xerj_sources` on a live node with 35 active autoindex indices returned `{"sources":[]}` (it lists Postgres CDC streams only). | Replaced `xerj_sources` prefix instructions with `xerj_map` / `xerj_status` in `rules/AGENTS.md`, `skills/xerj-find/SKILL.md`, and `session_start.py`. |
| Repo `hooks.json` & `mcp_config.json` fragility | `agy plugin validate --strict https://github.com/.../plugins/antigravity/xerj` exited `1` when `%LOCALAPPDATA%\Programs\xerj` was not yet on the shell `PATH`; `hooks.json` used bare `python` (fails on POSIX `python3`-only hosts); `mcp_config.json` omitted `XERJ_EMBED_MODE=neural`. | Added cross-platform polyglot `hooks/run_session_start.cmd`, wired `hooks.json` to it, aligned `mcp_config.json` to `http://127.0.0.1:9200` + `XERJ_EMBED_MODE=neural`, and updated `install-antigravity.*`. |
| `-WithModel` dropped `--facts-model-dir` | `scripts/install-antigravity.ps1 -WithModel` downloaded the Query-1 bundle via `get.ps1` but omitted `--facts-model-dir` / `XERJ_FACTS_MODEL_DIR` from `schtasks`, `xerj-node.vbs`, `Start-Process`, and `mcp_config.json`. | Wired `--facts-model-dir` and `XERJ_FACTS_MODEL_DIR` in `install-antigravity.ps1`, added `--with-model` / `--model-dir` to `install-antigravity.sh`, and honored `XERJ_FACTS_MODEL_DIR` in `session_start.py`. |
| Loopback auth (`admin.key`) unsupported | `session_start.py` and installers hardcoded `--insecure` and sent unauthenticated catalog requests. | Added `resolve_auth_header()` (`XERJ_AUTH`, `XERJ_API_KEY`, `<data-dir>/admin.key`) to `session_start.py` and `-Secure` / `--secure` flags to installers. |
| `verify-antigravity.ps1` coverage gap | Docstring claimed `JSONL, CSV, PDF` ingestion and full MCP checks, yet only created `.py` + `.md` and tested 9 of 25 tools in `lexical` mode only. | Replaced with `tests/antigravity/verify_e2e.py` + `scripts/verify-antigravity.ps1` & `.sh` covering all 25 MCP tools, `neural` BERT mode, Python/TS/MD/JSONL/CSV/PDF fixtures, `index_stale` reanchoring, and `SessionStart` matrix. |
| Windows docs used `pwsh` | `pwsh` is not installed on stock Windows 11 (`pwsh -> MISSING`); `powershell.exe` 5.1 is built-in. | Updated `docs/ANTIGRAVITY.md` and `plugins/antigravity/xerj/README.md` to use `powershell -ExecutionPolicy Bypass -File ...`. |

## 2. Reproducible Verification Commands & Measured Results

### A. Plugin Reinstall & Strict Native Validation

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-antigravity.ps1 -SkipBinaryInstall -Force -SkipSkillsIndex
$env:Path = "$env:LOCALAPPDATA\Programs\xerj;$env:Path"
agy plugin validate --strict .\plugins\antigravity\xerj
agy plugin validate --strict "$HOME\.gemini\config\plugins\xerj"
```

Observed output:
- `Validating xerj`: `skills 5 · agents 0 · rules 1 · hooks 1 · mcpServers 1 · sidecars 0` → **`Validation passed`** (exit `0`) for both repo source and installed `~/.gemini/config/plugins/xerj`.
- `agy plugin list --json` confirms `"name": "xerj"`, `"enabled": true`, `"version": "1.1.0"`, 5 skills (`xerj`, `xerj-find`, `xerj-hub`, `xerj-index`, `xerj-memory`), 1 rule (`AGENTS.md`), 1 MCP server (`xerj`), and 1 hook (`xerj-session-bootstrap`).

### B. Full 25-Tool Neural E2E + Hook State Matrix + Benchmark

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify-antigravity.ps1 -ValidateInstalled -Neural -Benchmark
```

Observed exit code: **`0`** (`Duration: 33s` on isolated loopback port `9299`, `--embed-mode neural`).

**Verified capabilities:**
1. **Multi-format `xerj autoindex`:** Python (`src/rotator.py`), TypeScript (`src/auth.ts`), Markdown (`docs/failover.md`, `docs/runbook.md`), JSONL (`data/events.jsonl`), CSV (`data/metrics.csv`), and text-layer PDF (`docs/policy.pdf`) indexed and retrieved accurately.
2. **Neural BERT (`sentence-transformers/all-MiniLM-L6-v2`) semantic recall:** `xerj_semantic_search` with zero-keyword-overlap query `"token expiration renewal"` retrieved `src/auth.ts` (`renewSessionToken`).
3. **All 25 official MCP tools verified over stdio JSON-RPC (`tools/list` = 25):**
   - Core & discovery: `xerj_status` (`10.95 ms`), `xerj_map` (`14.92 ms`), `xerj_index_budget` (`624.39 ms`), `xerj_sources` (`0.52 ms`, confirmed empty on autoindex-only node).
   - Code navigation: `xerj_def` (`22.44 ms`), `xerj_references` (`11.8 ms`), `xerj_code_search` (`18.27 ms` on isolated git corpus), `xerj_def` live `index_stale` reanchoring (`9.36 ms`, `reanchored: true`, `indexed_line: 1` → `line: 6`).
   - Search & planning: `xerj_search` (`9.75 ms` MD, `9.07 ms` PDF, `8.87 ms` JSONL, `8.44 ms` CSV), `xerj_semantic_search` (`8.33 ms`), `xerj_hybrid_search` (`8.07 ms`), `xerj_vector_search` (`1.06 ms`), `xerj_batch_search` (`2.83 ms`), `xerj_plan` (`1.6 ms` + `422` abstention verified on unknown field).
   - Memory & Second Brain: `xerj_memory_store` (`44.98 ms`), `xerj_memory_recall` (`8.98 ms`), `xerj_brain_overview` (`3.01 ms`), `xerj_brain_link` (`0.96 ms`), `xerj_brain_ego` (`1.75 ms`), `xerj_brain_unlink` (`1.16 ms`).
   - Hub, feedback & cleanup: `xerj_hub_find` (`0.22 ms`), `xerj_hub_ask` (`0.17 ms`), `xerj_hub_def` (`0.18 ms`), `xerj_field_report` (`confirm: false`, `0.14 ms`), `xerj_corpus_feedback` (`confirm: false`, `0.11 ms`), `xerj_autoindex_remove` (`confirm: false` refused; `confirm: true` deleted in `123.01 ms`).
4. **Payload efficiency:** `workspace_raw_bytes: 1409` vs `xerj_def_response_bytes: 607` (`2.32×` reduction on the micro-fixture).
5. **`SessionStart` hook matrix:**
   - Warm custom-prefix reuse (`custom-agy-ws` detected via `doc_kind: "run"` without duplicate `agy-*` re-indexing, `161.44 ms`).
   - Polyglot `hooks/run_session_start.cmd` invocation via `cmd.exe` (`252.07 ms`).
   - Missing binary fail-open (`exit 0` + actionable `injectSteps` install prompt).
   - `.xerj-no-autoindex` opt-out safety gate.
   - Authenticated loopback node (`admin.key` without `--insecure`) auto-detected and reused (`auth-custom`).

### C. Repo-Source Lexical Verification & Live Workspace (`ZenQuiz`) Receipt

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify-antigravity.ps1
xerj gain
```

Observed output:
- Repo-source `verify-antigravity.ps1` (`--embed-mode lexical`): **all checks passed** (`exit 0`).
- Live Antigravity session on `ZenQuiz` (`agy-zenquiz-7bc838`, `all-MiniLM-L6-v2` neural mode):
  - `SessionStart` hook injected `<SYSTEM_MESSAGE>` automatically at conversation start.
  - `xerj_brain_overview` on `zenquiz`: `2516` nodes, `438` edges (`samedir@2`, `sequence@2`, `pathcite@1`, `mdlink@2`), `embedder: "sentence-transformers/all-MiniLM-L6-v2"`.
  - `xerj gain`: `19` user searches served (`84.0%` hit rate), `p50 29ms · p95 85ms`.

## 3. Cross-Platform & Rust Engine CI Proof (`antigravity-plugin.yml`)

Verified on GitHub Actions workflow **`Antigravity Native Plugin Verification`** (run `48337563063`, commit `058fab21f`):

- **`Plugin & 25-Tool MCP E2E (ubuntu-latest)`** — **passed** (`23s`, `verify-antigravity.sh --benchmark` against `xerj v1.0.0-rc.105`)
- **`Plugin & 25-Tool MCP E2E (windows-latest)`** — **passed** (`1m40s`, `verify-antigravity.ps1 -Benchmark` against `xerj v1.0.0-rc.105`)
- **`Rust xerj init Antigravity tests`** — **passed** (`2m2s`, `cargo test --locked -p xerj-autoindex init::` on `ubuntu-latest`)

## 4. Explicit Boundaries & Scope Notes

- **Local Windows host:** `cargo`/`rustc` is not installed on this local Windows machine, so `engine/crates/xerj-autoindex/src/init.rs` was compiled and verified on `ubuntu-latest` CI (`cargo test --locked -p xerj-autoindex init::`, run `48337563063`).
- **XERJ Query-1 (`xerj_facts_ask`):** CLI/installer wiring (`--facts-model-dir` / `XERJ_FACTS_MODEL_DIR`) is implemented in `install-antigravity.ps1`/`.sh` and `session_start.py`; live `/_facts` execution requires installing with `-WithModel` / `--with-model`.
