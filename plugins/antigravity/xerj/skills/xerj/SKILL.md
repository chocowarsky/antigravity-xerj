---
name: xerj
description: >-
  Definition-first code search, auto-indexing, and reference coding over local
  repositories using XERJ (xerj_def, xerj_references, xerj_search,
  xerj_batch_search, xerj autoindex). Use when searching codebases, finding
  symbol definitions or callers, indexing a project, or cloning and indexing peer
  open-source repos before writing new code.
---

# XERJ Code Search & Reference Coding

Use XERJ instead of broad `grep` or reading whole files blindly whenever a local
XERJ node is running.

## Quick Verification

Confirm the node is reachable and see which prefixes are already indexed:

1. Call MCP `xerj_status` and `xerj_sources` (or run `xerj status` in a shell).
2. If the node is not running, start it on loopback:
   - Windows PowerShell: `Start-Process -WindowStyle Hidden xerj -ArgumentList '--insecure','--data-dir',"$HOME\xerj-data"`
   - macOS / Linux: `xerj --insecure --data-dir ~/xerj-data &`

## Index a Workspace or Reference Repo

1. Estimate first on large directories:
   `xerj autoindex "<folder>" --prefix <name> --dry-run`
2. Index incrementally (re-runs pick up only changed files):
   `xerj autoindex "<folder>" --prefix <name>`
3. Inspect the generated dataset and symbol map:
   Call MCP `xerj_map` or run `xerj autoindex map --prefix <name>`.

Keep `--data-dir` outside any folder you autoindex so the node does not index
its own storage.

## Search & Navigate Code

- **Find a definition (`xerj_def`):** Pass `symbol` (and `prefix` if not `ax`).
  Returns `file:line` and declaration signature in one call.
- **Find all usages/callers (`xerj_references`):** Pass `symbol` (and `prefix`)
  to list located reference lines and enclosing symbols.
- **Search passages (`xerj_search` / `xerj_hybrid_search`):** Query with domain
  identifiers or plain phrases; use `xerj_hybrid_search` when combining BM25
  keywords with semantic/vector retrieval.
- **Search many items at once (`xerj_batch_search`):** Send 1–50 queries in one
  call instead of serial searches.

Always cite the `file:line` returned by XERJ, and inspect the exact lines before
editing.

## Reference Coding Workflow

When implementing an unfamiliar API, protocol, or architecture:

1. Clone 1–3 relevant permissive-licensed open-source reference repos into a
   scratch directory.
2. Index them under dedicated prefixes (`--prefix ref-<name>`).
3. Query `xerj_def` and `xerj_search` to see how they solved the problem before
   writing new code. Respect upstream licenses (approach-only for copyleft).
