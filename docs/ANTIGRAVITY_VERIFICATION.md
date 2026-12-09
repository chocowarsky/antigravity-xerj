# Antigravity Native XERJ Verification Receipt

Recorded on **2026-12-09** against **`chocowarsky/antigravity-xerj`** (`main`) using official release binary **`xerj v1.0.0-rc.105`** and compiled fork binaries on **Windows 11 (`x86_64`)** (with **Google Antigravity `agy.exe`** and **Python 3.14**) plus **GitHub Actions CI (`ubuntu-latest`, `windows-latest`)**.

## 1. Pre-Fix Audit: Failing Controls Observed Before Fixes

| Defect Found | Observed Failing Evidence Before Fix | Fix Applied |
|---|---|---|
| `find_existing_prefix()` always returned `None` | `session_start.py` queried `doc_kind: "dataset"` for `root`/`prefix` (absent in `autoindex-catalog` schema) and its `doc_kind: "run"` fallback omitted `"prefix"` and returned `None`, causing duplicate `agy-*` indices on already-indexed repos. | Updated `find_existing_prefix()` in `hooks/session_start.py` (and mirrored under `plugins/antigravity/xerj/`) to query `doc_kind: "run"` with `size: 200`, `prefix`, normalized `root`, and live `prefix_has_indices()` confirmation. |
| `xerj_sources` misused for prefix discovery | Calling `xerj_sources` on a live node with 35 active autoindex indices returned `{"sources":[]}` (it lists Postgres CDC streams only). | Replaced `xerj_sources` prefix instructions with `xerj_map` / `xerj_status` in `rules/AGENTS.md`, `skills/xerj-find/SKILL.md`, and `hooks/session_start.py`. |
| Repo root & manifest portability | Root of fork did not expose Antigravity native `plugin.json`/`skills/`/`rules/`/`hooks/`/`mcp_config.json`; `hooks.json` used bare `python`; `mcp_config.json` omitted `XERJ_EMBED_MODE=neural`. | Promoted the Antigravity native plugin bundle to repo root (`plugin.json`, `mcp_config.json`, `hooks.json`, `hooks/`, `rules/AGENTS.md`, `skills/`, `assets/logo.svg`), kept `plugins/antigravity/xerj/` synchronized, wired cross-platform `hooks/run_session_start.cmd`, and defaulted `XERJ_EMBED_MODE=neural`. |
| `-WithModel` / Query-1 installer gaps | `scripts/install-antigravity.ps1 -WithModel` failed to skip running locked `xerj.exe` or forward `--facts-model-dir` / `XERJ_FACTS_MODEL_DIR` into `schtasks`, `xerj-node.vbs`, `Start-Process`, and `mcp_config.json`. | Wired `--facts-model-dir` and `XERJ_FACTS_MODEL_DIR` across `install-antigravity.ps1`/`.sh` and `session_start.py`; fixed `-WithModel` in `install-antigravity.ps1` to download & SHA-256 verify `xerj-model-bundle-v1-*.tar.gz` even when `xerj.exe` is already running. |
| Loopback auth (`admin.key`) unsupported | `session_start.py` and installers hardcoded `--insecure` and sent unauthenticated catalog requests. | Added `resolve_auth_header()` (`XERJ_AUTH`, `XERJ_API_KEY`, `<data-dir>/admin.key`) to `session_start.py` and `-Secure` / `--secure` flags to installers. |
| `verify-antigravity.ps1` coverage gap | Original check tested 9 of 25 tools in lexical mode only and omitted PDF/JSONL/CSV fixtures, Query-1, Hub online, local `judge`, `[rerank]`/`proxy`, and live Postgres CDC. | Implemented `tests/antigravity/verify_e2e.py` + `scripts/verify-antigravity.ps1`/`.sh` covering all 26 MCP tools, built-in BERT `neural` mode, multi-format autoindex, signed Hub pull, `judge`, loopback `proxy`/`rerank`, Query-1 `/_facts`, `SessionStart` matrix, and Postgres CDC. |
| Windows docs used `pwsh` | `pwsh` is absent on stock Windows 11 (`powershell.exe` 5.1 is built-in). | Updated `README.md`, `docs/ANTIGRAVITY.md`, and plugin docs to use `powershell -ExecutionPolicy Bypass -File ...`. |

## 2. Reproducible Verification Commands & Measured Results

### A. Plugin Reinstall & Strict Native Validation (Local & Repo Root URL)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install-antigravity.ps1 -WithModel -SkipSkillsIndex -Force
$env:Path = "$env:LOCALAPPDATA\Programs\xerj;$env:Path"
agy plugin validate --strict .
agy plugin validate --strict https://github.com/chocowarsky/antigravity-xerj
agy plugin validate --strict "$HOME\.gemini\config\plugins\xerj"
```

Observed results:
- Model bundle SHA-256 verified and extracted to `%LOCALAPPDATA%\xerj\model` (`bundle.json` present).
- `agy plugin validate --strict` passed (`exit 0`): `skills 5 · agents 0 · rules 1 · hooks 1 · mcpServers 1 · sidecars 0`.
- `agy plugin list --json` confirms `"name": "xerj"`, `"enabled": true`, 5 skills (`xerj`, `xerj-find`, `xerj-hub`, `xerj-index`, `xerj-memory`), 1 rule (`AGENTS.md`), 1 MCP server (`xerj`), and 1 hook (`xerj-session-bootstrap`).

### B. Full 26-Tool Neural + Query-1 + Hub Online + Rerank/Proxy + Hook Matrix (Windows 11)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify-antigravity.ps1 -ValidateInstalled -Neural -HubOnline -WithModel -Benchmark
```

Observed exit code: **`0`** (`Duration: 54s` on isolated loopback ports, primary node `http://127.0.0.1:9299` in `--embed-mode neural`, verified against `xerj v1.0.0-rc.105`):

1. **Multi-format `xerj autoindex` (`custom-agy-ws`):** Python (`src/rotator.py`), TypeScript (`src/auth.ts`), Markdown (`docs/failover.md`, `docs/runbook.md`), JSONL (`data/events.jsonl`), CSV (`data/metrics.csv`), and text-layer PDF (`docs/policy.pdf`) indexed and retrieved accurately.
2. **Built-in Neural BERT (`sentence-transformers/all-MiniLM-L6-v2`):** Zero-keyword-overlap query `"token expiration renewal"` on `xerj_semantic_search` (`8.39 ms`) retrieved `src/auth.ts` (`renewSessionToken`).
3. **Online Signed Corpus Hub (`12-factor-agents`):** Verified Hub index fetch/restore checksum validation and exercised live `xerj_hub_find` (`15.79 ms`), `xerj_hub_ask` (`38.14 ms`), and `xerj_hub_def` (`40.47 ms`).
4. **All 26 MCP tools verified over stdio JSON-RPC (`tools/verified = 26`):**
   - Core & discovery: `xerj_status` (`5.28 ms`), `xerj_map` (`12.41 ms`), `xerj_index_budget` (`615.55 ms`), `xerj_sources` (`0.54 ms`), `xerj_autoindex_remove` (`confirm: false` refused; `confirm: true` deleted in `136.34 ms`).
   - Code navigation & `index_stale`: `xerj_def` (`20.73 ms`), `xerj_references` (`11.62 ms`), `xerj_code_search` (`17.81 ms`), `xerj_def` live `index_stale` reanchoring (`10.65 ms`, `reanchored: true`, `indexed_line: 1` -> `line: 6`).
   - Search, local `judge`, planning: `xerj_search` (`9.28 ms` MD, `9.70 ms` PDF, `9.20 ms` JSONL, `8.44 ms` CSV), `xerj_search` with local zero-token `judge: true` (`9.22 ms`), `xerj_semantic_search` (`8.39 ms`), `xerj_hybrid_search` (`8.16 ms`), `xerj_vector_search` (`0.99 ms`), `xerj_batch_search` (`2.79 ms`), `xerj_plan` (`1.57 ms` + `422` abstention verified on unknown field).
   - Memory & Second Brain: `xerj_memory_store` (`35.43 ms`), `xerj_memory_recall` (`8.97 ms`), `xerj_brain_overview` (`3.15 ms`), `xerj_brain_link` (`1.09 ms`), `xerj_brain_ego` (`1.85 ms`), `xerj_brain_unlink` (`1.00 ms`).
   - Hub & feedback: `xerj_hub_find` (`15.79 ms`), `xerj_hub_ask` (`38.14 ms`), `xerj_hub_def` (`40.47 ms`), `xerj_field_report` (`confirm: false`, `0.18 ms`), `xerj_corpus_feedback` (`confirm: false`, `0.11 ms`).
   - **26th tool — XERJ Query-1 (`xerj_facts_ask`):** Tested against `GET /_facts` (`"model": {"state": "loaded"}`), `POST /_facts/verify-team/_bulk` ingestion, and stdio MCP call (`153.67 ms`, `"final_status": "ANSWER"`, `"final_answer": 2`, `tools_count: 26`).
5. **Loopback `--embed-mode proxy` + `[rerank]` wire verification:** Configured loopback HTTP stubs for `/v1/embeddings` (`4` calls observed) and TypeSafe System One `/v1/systemone` (`1` call observed, `_xerj.embed_mode == "proxy"`, `_rerank.applied == true`).
6. **Payload efficiency:** `workspace_raw_bytes: 1409` vs `xerj_def_response_bytes: 607` (`2.32×` reduction on the micro-fixture).
7. **`SessionStart` hook matrix:**
   - Warm custom-prefix reuse (`custom-agy-ws` detected via `doc_kind: "run"` without duplicate `agy-*` re-indexing, `167.31 ms`).
   - Polyglot `hooks/run_session_start.cmd` invocation via `cmd.exe` (`236.78 ms`).
   - Missing binary fail-open (`exit 0` + actionable `injectSteps` install prompt).
   - `.xerj-no-autoindex` opt-out safety gate.
   - Authenticated loopback node (`admin.key` without `--insecure`) auto-detected and reused (`auth-custom`).

## 3. GitHub Actions CI Proof (`.github/workflows/antigravity-plugin.yml`)

Verified green across **all 4 workflow jobs** on run **`48352324252`** (commit `259b0d556`):

- **`Plugin & 25-Tool MCP E2E (ubuntu-latest)`** — **passed (`22s`)**: POSIX syntax & manifest checks, official release binary install, 25-tool E2E + local `judge`, online signed Corpus Hub (`12-factor-agents`), loopback `--embed-mode proxy` + `[rerank]` wire test, and `SessionStart` matrix.
- **`Plugin & 25-Tool MCP E2E (windows-latest)`** — **passed (`1m50s`)**: Windows syntax checks, official release binary install, 25-tool E2E + local `judge`, online signed Corpus Hub (`12-factor-agents`), loopback `--embed-mode proxy` + `[rerank]` wire test, and `SessionStart` matrix.
- **`Live Postgres CDC (xerj_sources) E2E`** — **passed (`32s`)**: Real PostgreSQL with `wal_level = logical` on `ubuntu-latest`, `xerj_sources` `connect` -> `streaming` (`connect_ms: 1.76`), initial snapshot + live `INSERT INTO public.orders` replication (`live_replicated: true`) verified via `xerj_search`, followed by `delete` (`deleted: true`).
- **`Rust xerj init & Fork Binary E2E`** — **passed (`5m45s`)**: `cargo test --locked -p xerj-autoindex init::`, built fork `xerj` binary (`cargo build --locked -p xerj-server --bin xerj`), verified `xerj init --platform antigravity --dry-run` / write / idempotent rerun, and passed the full 25-tool + `SessionStart` E2E suite against the compiled fork binary.

## 4. Explicit Boundaries & Scope Notes

- **External paid SaaS credentials (`proxy` / `rerank`):** Embedding proxy (`/v1/embeddings`) and rerank (`/v1/systemone`) wire stages are verified using real XERJ server HTTP calls against isolated loopback HTTP stubs (`127.0.0.1`) rather than live paid third-party cloud API keys.
- **macOS GitHub Actions runner availability:** Hosted `macos-latest` runners experienced free-tier queue starvation (`The job was not acquired by Runner of type hosted even after multiple attempts` after 15m) and `macos-14` returned `The configuration 'macos-14-arm64-us-default' is not supported`. POSIX scripts (`install-antigravity.sh`, `verify-antigravity.sh`, `hooks/run_session_start.cmd`, `session_start.py`) are verified on `ubuntu-latest`; native macOS execution remains unverified on CI until macOS runner capacity is available.
- **Fork `CI` workflow scope:** Verification focuses on `antigravity-plugin.yml` (`Antigravity Native Plugin Verification`) and fork-scoped `xerj-autoindex` / `xerj-server` targets. Upstream's repository-wide `CI` workflow (`ci.yml`) still reports independent upstream/cargo-audit/ONNX-test/rustfmt failures outside the Antigravity native plugin scope (e.g., `48341318314`).
