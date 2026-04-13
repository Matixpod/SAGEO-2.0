# System Architecture — SEO/AEO/GEO Multi-Agent Analyzer

## Overview

A multi-agent pipeline built on LangGraph StateGraph. One orchestrator synthesizes
the full picture; smaller file agents analyze individual files in parallel.
A cache layer ensures unchanged files are never re-analyzed.

---

## Agent Execution Order

```
CLI Entry (analyze.py)
        │
        ▼
[1] Cache Manager          ← no LLM call
        │
        ▼
[2] Business Context Agent ← claude-sonnet-4-6
        │ (skipped if cache valid and no --refresh-context)
        ▼
[3] File Agents (parallel) ← claude-sonnet-4-6, one per changed file
        │ via LangGraph Send() API
        ▼
[4] Cache Writer           ← no LLM call
        │
        ▼
[5] Orchestrator           ← claude-opus-4-6
        │
        ▼
    report.md + .seo-memory.json
```

---

## State Flow

### Cache Manager
- Reads `.seo-memory.json` from project root (if exists)
- Computes MD5 hash for every relevant file
- Splits files into `files_to_analyze` (new/changed) and `files_to_skip` (cached)
- Pre-populates `state["file_analyses"]` with cached results for skipped files
- Pre-seeds `global_registry` from ALL cached analyses (so parallel agents see full picture)

### Business Context Agent
- First run: scans homepage, /about, /contact, meta tags, JSON-LD, H1-H3, sitemap.xml
- Synthesizes `BusinessContext` object
- Prints brief to CLI → user confirms or enriches via `input()`
- Subsequent runs: loads from cache silently unless `--refresh-context` passed
- Saves to `global_registry["business_context"]`

### File Agents (parallel fan-out)
- Spawned via `Send()` for every file in `files_to_analyze`
- BEFORE analysis: reads `global_registry` (knows what's already used project-wide)
- AFTER analysis: writes discoveries back to `global_registry`:
  - `json_ld_types` — schema @types already used
  - `meta_tags` — which file owns which tag
  - `canonical_urls` — canonical per URL
  - `h1_usage` — H1 text per file
- Returns `FileAnalysis` object

### Cache Writer
- Merges fresh + cached `file_analyses`
- Writes updated `.seo-memory.json` atomically (write to tmp → rename)
- Appends `.seo-memory.json` to `.gitignore` if not already present

### Orchestrator
- Receives: ALL file analyses + final `global_registry` + `BusinessContext`
- Detects global conflicts and missing elements across the whole project
- ALWAYS runs — even if 0 files changed (a cached change can still cause a global conflict)
- Produces final `report.md`

---

## Key Design Decisions

| Decision | Reason |
|---|---|
| `global_registry` seeded from ALL cached analyses before parallel agents start | Agents need full project picture, not just their own file |
| Orchestrator always runs even if 0 files changed | Global conflicts can be detected from cached data alone |
| On file agent failure: keep old cached result, log, continue | Pipeline must never crash mid-run |
| Business Context loaded from cache on repeat runs | Avoids redundant LLM call and repetitive CLI prompts |
| Cache written atomically (tmp → rename) | Prevents corrupt cache on interrupted writes |
| `.seo-memory.json` excluded from git | Prevents committing LLM outputs and API cost artifacts |

---

## CLI Flags

| Flag | Behavior |
|---|---|
| _(none)_ | Normal run — use cache where possible |
| `--force` | Ignore cache — re-analyze all files |
| `--refresh-context` | Re-run Business Context Agent only |
| `--dry-run` | Show plan + cost estimate — no API calls |

---

## Module Structure

```
analyze.py                  ← CLI entry point, argparse
agents/
  cache_manager.py          ← hash comparison, cache read/seed
  business_context.py       ← auto-scan + interactive CLI confirmation
  file_agent.py             ← per-file SEO/AEO/GEO analysis
  cache_writer.py           ← merge results, write .seo-memory.json
  orchestrator.py           ← global synthesis, report generation
graph.py                    ← LangGraph StateGraph + Send() fan-out definition
models.py                   ← AgentState TypedDict, FileAnalysis, BusinessContext
utils/
  file_discovery.py         ← recursive glob, skip rules (node_modules etc.)
  hasher.py                 ← MD5 file hashing
  report_writer.py          ← Markdown report assembly helpers
  cache_io.py               ← .seo-memory.json read/write + version check
ARCHITECTURE.md             ← this file
DATA_MODELS.md              ← data structures reference
CODING_RULES.md             ← implementation rules for the coding agent
CHECKLIST.md                ← SEO/AEO/GEO checklist used inside agent prompts
```
