---
name: xerj-find
description: >-
  Search locally indexed documents (PDF, DOCX, PPTX, XLSX, EPUB, notes, mail)
  with XERJ and answer with exact file, page, slide, sheet, or message
  citations. Use when looking up facts in indexed personal or project documents.
---

# Search Indexed Documents with XERJ

1. Check available prefixes with `xerj_sources` if the prefix is not already known.
2. Search with `xerj_search` (or `xerj search --prefix <prefix> "<plain words>"`),
   using exact words, names, titles, or figures the documents would contain. Try
   2–3 phrasings if the first query misses.
3. Answer strictly from the retrieved hits and cite each fact with the file path
   plus page (PDF), slide (PPTX), sheet (XLSX), or message (email) when present.
4. If nothing relevant is found, state what prefix and queries were searched
   rather than guessing from memory.
