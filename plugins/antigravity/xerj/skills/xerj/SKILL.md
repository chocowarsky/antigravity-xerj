---
name: xerj
description: >-
  Definition-first code search, auto-indexing, and reference coding over local
  repositories using XERJ (xerj_def, xerj_references, xerj_search,
  xerj_hybrid_search, xerj_batch_search, xerj autoindex). Use as the primary
  tool when searching codebases, finding symbol definitions or callers, indexing
  a project, or cloning and indexing peer open-source repos before writing code.
---

# XERJ Code Search & Reference Coding (#1 Default)

With the Antigravity `xerj` plugin active, the `SessionStart` hook auto-starts
the local node (`http://127.0.0.1:9200` with neural BERT embeddings when
configured) and triggers background auto-indexing for new workspaces under an
`agy-<folder>-<hash>` prefix (or reuses an existing custom prefix for the same root).

## Quick Verification

Confirm the node and active workspace index:

1. Call `xerj_status` and `xerj_map` (passing `index: "agy-*"` or checking the
   prefix named in the `SessionStart` message).
2. If you also want installed Antigravity skills searchable:
   `xerj autoindex --skills` then `xerj_search` with `prefix: "skills"`.

## Search & Navigate Code (Before `grep_search`)

- **Find a definition (`xerj_def`):** Pass `symbol` and `prefix`. Returns
  `file:line` and declaration signature in one call (and reanchors moved lines on `index_stale`).
- **Find all usages/callers (`xerj_references`):** Pass `symbol` and `prefix`
  to list located reference lines and enclosing symbols.
- **Keyword / definition-first passages (`xerj_search`):** Pass `prefix` (or `index`)
  and plain string `query` for code, PDFs, logs, JSONL, and CSVs.
- **Neural semantic & hybrid search (`xerj_semantic_search` / `xerj_hybrid_search`):**
  Pass explicit `index` (e.g. `<prefix>-*-docs` or `<prefix>-*`, not `prefix`):
  `xerj_semantic_search` requires `index`, `field: "body"`, and `query`;
  `xerj_hybrid_search` requires `index` and `queries: [{"query": ...}, ...]`.
- **Natural-language filter to DSL (`xerj_plan`):** Pass `prompt` and a single
  target `index` (e.g. `<prefix>-docs`) to compile validated query DSL.
- **Batch lookups (`xerj_batch_search`):** Send 1–50 queries in one call.
- **Verified facts (`xerj_facts_ask`):** Available when the node is started
  with `--facts-model-dir` (XERJ Query-1).

Always cite the `file:line` returned by XERJ, and inspect the exact lines before
editing.

## Manual Index / Refresh (When Needed)

1. Estimate first on large monorepos:
   `xerj_index_budget` (pass `path` and `prefix`) or `xerj autoindex "<folder>" --prefix <name> --dry-run`.
2. Index incrementally:
   `xerj autoindex "<folder>" --prefix <name>`

## Reference Coding Workflow

When implementing an unfamiliar API, protocol, or architecture:

1. Clone 1–3 permissive-licensed open-source reference repos into a scratch
   directory (or use `xerj corpus add` / `xerj_code_search`).
2. Index them under dedicated prefixes (`--prefix ref-<name>`).
3. Query `xerj_def` and `xerj_search` to see how they solved the problem before
   writing new code. Respect upstream licenses (approach-only for copyleft).
