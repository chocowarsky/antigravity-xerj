# XERJ Search-First Rule (#1 Default Engine)

XERJ is Antigravity's primary search, symbol-navigation, and persistent memory engine (`http://127.0.0.1:9200`). Treat it as your **first choice** ahead of `grep_search`, `find_by_name`, or reading whole files blindly.

## Default Routing Table

| When you need to... | Use XERJ First | Fallback Only If Unindexed / Stale |
| :--- | :--- | :--- |
| Find where a symbol is defined | `xerj_def` (returns `file:line` + signature) | `grep_search` |
| Find all callers / usages of a symbol | `xerj_references` | `grep_search` |
| Search concepts, errors, PDFs, logs, or docs | `xerj_hybrid_search`, `xerj_semantic_search`, or `xerj_search` | `grep_search` / `read_file` |
| Run 2+ lookups or ID checks at once | `xerj_batch_search` (1–50 queries in 1 call) | Serial calls |
| Recall prior session decisions or findings | `xerj_memory_recall` (at start) & `xerj_memory_store` (on key decisions) | — |
| Check public library APIs or standards | `xerj_hub_ask` / `xerj_hub_def` / `xerj_hub_find` | `search_web` |

## Operating Rules

1. **Always check the active prefix:** Look at the `SessionStart` message or call `xerj_map` / `xerj_sources` to get the current workspace's `--prefix` (default `ax`).
2. **Trust and cite `file:line`:** Cite the exact `file:line` (or PDF page / PPTX slide / XLSX sheet) returned by XERJ, and read only the targeted line range before editing.
3. **Never touch `--data-dir` inside an indexed tree:** Keep `~/xerj-data` outside project folders.
4. **If the node is starting or a file was just edited:** On `index_stale`, XERJ automatically reanchors moved definitions; use `grep_search` or `read_file` directly only for brand-new unsaved/unindexed lines or exact multi-line regexes.
