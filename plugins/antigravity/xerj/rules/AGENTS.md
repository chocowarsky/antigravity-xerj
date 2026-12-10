# XERJ Search-First Rule (#1 Default Engine)

XERJ is Antigravity's primary search, symbol-navigation, and persistent memory engine (`http://127.0.0.1:9200`). Treat it as your **first choice** ahead of `grep_search`, `find_by_name`, or reading whole files blindly.

## Default Routing Table

| When you need to... | Primary Tool | Fallback / Notes |
| :--- | :--- | :--- |
| Find where a symbol is defined | `xerj_def` (returns `file:line` + signature) | `grep_search` / `Select-String` if unindexed or stale |
| Find all callers / usages of a symbol | `xerj_references` | `grep_search` / `Select-String` if unindexed |
| Search concepts, errors, PDFs, logs, or docs | `xerj_hybrid_search`, `xerj_semantic_search`, or `xerj_search` | Pass compact `size` / `max_tokens` to avoid payload dumps |
| Match exact CSS classes, `data-*` attrs, hyphenated strings, or regexes | `grep_search` / `rg` / `Select-String` directly | XERJ tokenizes on `-`, so exact substring grep is faster and noiseless |
| Natural-language filter into validated DSL | `xerj_plan` (on a single target index, e.g. `*-docs`) | Manual DSL |
| Run 2+ lookups or ID checks at once | `xerj_batch_search` (1–50 queries in 1 call) | Serial calls |
| Recall prior session decisions or findings | `xerj_memory_recall` (at start) & `xerj_memory_store` (on key decisions) | — |
| Inspect document/entity relationship graph | `xerj_brain_overview`, `xerj_brain_ego`, `xerj_brain_link` | — |
| Check public library APIs or standards | `xerj_hub_ask` / `xerj_hub_def` / `xerj_hub_find` | `search_web` |
| Estimate index size before indexing | `xerj_index_budget` (pass `path`) | — |

## Operating Rules

1. **Always check the active prefix or index:** Read the `SessionStart` message or call `xerj_map` / `xerj_status` to inspect autoindexed prefixes and index names (`xerj_sources` is only for live database CDC streams via `xerj connect`, not autoindexed folders).
2. **Respect exact tool parameters:** `xerj_search`, `xerj_def`, and `xerj_references` accept `prefix` or `index`; `xerj_semantic_search` requires `index` + `field` (typically `"body"`); `xerj_hybrid_search` requires `index` + `queries: [{"query": ...}]`; `xerj_plan` requires a concrete index name when multiple datasets share a prefix.
3. **Trust and cite `file:line`:** Cite the exact `file:line` (or PDF page / PPTX slide / XLSX sheet) returned by XERJ, and read only the targeted line range before editing.
4. **Never put `--data-dir` inside an indexed tree:** Keep `~/xerj-data` outside project folders.
5. **Hybrid routing (XERJ + exact grep):** On `index_stale`, `xerj_def` automatically reanchors moved definitions (`reanchored: true`). Use `grep_search` / `rg` / `Select-String` directly for exact literal substrings (CSS selectors, `data-*` attributes, hyphenated tokens where XERJ splits on `-`), brand-new unsaved/unindexed lines, or multi-line regexes—and keep `size` / `max_tokens` tight on `xerj_search` so responses stay inline instead of spilling to `output.txt`.
