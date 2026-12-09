---
name: xerj-memory
description: >-
  Store and recall persistent cross-session agent knowledge and document
  relationship graphs in XERJ (xerj_memory_store, xerj_memory_recall,
  xerj_brain_overview, xerj_brain_ego, xerj_brain_link). Use when saving project
  decisions, debugging lessons, or architecture context across sessions.
---

# XERJ Agent Memory & Brain Graph

XERJ provides local persistent memory namespaces (`/_memory/{namespace}`) and a
relationship graph (`/_graph`) over indexed documents and notes.

## Long-Term Memory

- **Recall prior context (`xerj_memory_recall`):** At the start of a task on an
  ongoing project, recall relevant notes from the project's memory namespace
  before rediscovering constraints.
- **Store durable findings (`xerj_memory_store`):** Save verified architectural
  decisions, environment quirks, resolved root causes, and user conventions—not
  transient scratch output or secrets.

## Relationship Graph (Second Brain)

- **`xerj_brain_overview`:** Inspect top graph hubs and clusters across an
  indexed corpus.
- **`xerj_brain_ego`:** Inspect 1-hop or 2-hop evidence-backed links around a
  specific document, symbol, or entity.
- **`xerj_brain_link` / `xerj_brain_unlink`:** Record or remove explicit links
  between entities when mapping dependencies or investigation threads.
