---
name: xerj-find
description: >-
  Search locally indexed documents (PDF, DOCX, PPTX, XLSX, EPUB, notes, mail)
  with XERJ and answer with exact file, page, slide, sheet, or message
  citations. Use when looking up facts in indexed personal or project documents.
---

# Search Indexed Documents with XERJ

1. Check available autoindexed prefixes and index names with `xerj_map` (or `xerj_status` if no catalog exists yet). Do not use `xerj_sources` for local folder prefixes (`xerj_sources` is only for live database CDC streams).
2. Search with `xerj_search` (or `xerj search --prefix <prefix> "<plain words>"`),
   using exact words, names, titles, or figures the documents would contain. Try
   2–3 phrasings if the first query misses. For meaning-based search on a neural
   node, pass `index` and `field: "body"` to `xerj_semantic_search` or
   `xerj_hybrid_search`.
3. Answer strictly from the retrieved hits and cite each fact with the file path
   plus page (PDF), slide (PPTX), sheet (XLSX), or message (email) when present.
4. If nothing relevant is found, state what prefix and queries were searched
   rather than guessing from memory.
