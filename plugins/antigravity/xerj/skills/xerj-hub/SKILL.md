---
name: xerj-hub
description: >-
  Query XERJ Corpus Hub packs for public libraries, standards, regulations, and
  advisory feeds without cloning repositories (xerj_hub_find, xerj_hub_ask,
  xerj_hub_def, xerj ask, xerj hub pull). Use when you need exact APIs,
  signatures, or standards from public sources you cannot safely quote from
  memory.
---

# XERJ Corpus Hub

Pick the right source before searching:

- **Hub (`xerj_hub_*` / `xerj ask`):** Public libraries at pinned commits,
  standards, regulations, or advisory feeds.
- **Local (`xerj_search` / `xerj_def`):** This project's code or private files.
- **Neither:** Facts you already verified directly in open files.

## Workflow

1. **Sync catalogue if needed (shell):**
   If MCP reports no cached catalogue, run `xerj hub sync` once.
2. **Discover matching corpora:**
   Call `xerj_hub_find` with `{ "question": "<topic>" }`.
3. **Pull a pack if not cached locally (shell):**
   MCP hub tools read only packs already on this machine. If a pack is missing,
   run `xerj hub pull <slug>` first.
4. **Query exact answers or definitions:**
   - `xerj_hub_ask` (`{ "question": "...", "corpus": "<slug>" }`) for cited passages.
   - `xerj_hub_def` (`{ "slug": "<slug>", "symbol": "<SYMBOL>" }`) for an exact
     definition, signature, or constant value.
   - Or from CLI: `xerj "<question>"` / `xerj ask --def <SYMBOL> --corpus <slug>`.

## Reporting

State the corpus slug, pin date, licence, and `file:line` for every claim based
on a Hub result. If the Hub returns no match, say so rather than guessing from
memory.
