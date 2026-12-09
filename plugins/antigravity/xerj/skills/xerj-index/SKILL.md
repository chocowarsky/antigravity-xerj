---
name: xerj-index
description: >-
  Index a local folder of documents (PDF, Word, PowerPoint, Excel, EPUB, notes,
  mail exports) with XERJ under a chosen prefix so it can be searched with
  citations. Use when preparing a document folder for local search.
---

# Index a Local Document Folder with XERJ

1. Choose a short lowercase prefix (letters, digits, and dashes only, e.g.
   `contracts`, `notes`, `mail`).
2. Run a dry-run estimate first on large folders:
   `xerj autoindex "<folder>" --prefix <prefix> --dry-run`
3. Index incrementally:
   `xerj autoindex "<folder>" --prefix <prefix>`
   Re-runs are incremental and pick up only changed files. If exit code `4`
   prints disk-budget plans, present the options to the user before re-running
   with `--yes` or `--plan <name>`. Never pass `--drop-indexed` without user
   confirmation.
4. Report indexed file counts, skipped files/reasons, and the prefix to query.
   If `xerj` is missing or the node is down, provide the start instructions
   instead of working around it.
