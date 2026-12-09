# XERJ Search-First Rule

When the `xerj` MCP server is connected and a local XERJ node is running:

1. **Search before scanning whole files:** Prefer `xerj_def` (for exact symbol definitions), `xerj_references` (for call sites and usages), `xerj_search` / `xerj_hybrid_search` (for ranked passages), and `xerj_batch_search` (for multiple IDs or questions in one call) instead of broad recursive `grep` or reading whole files blindly.
2. **Scope by prefix:** Autoindexed folders live under `--prefix <name>` (default `ax`). Check `xerj_sources` when unsure which prefix holds the target codebase or document set.
3. **Cite real locations:** Cite the `file:line` (or PDF page / PPTX slide / XLSX sheet) returned by XERJ, and open the target line range when editing or verifying exact code.
4. **Public libraries vs. local files:** Use `xerj_hub_ask` / `xerj_hub_def` for public libraries, standards, or advisories in local Hub packs; use `xerj_search` / `xerj_def` for local projects and private files.
5. **Cross-session memory:** Use `xerj_memory_store` and `xerj_memory_recall` for durable project decisions, architecture notes, and findings across sessions.
6. **If the node is down:** Tell the user how to start the local node (`xerj --insecure --data-dir ~/xerj-data`) or start it if appropriate instead of silently guessing.
