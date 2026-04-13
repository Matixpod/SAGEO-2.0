# SAGEO 2.0 — SEO/AEO/GEO Multi-Agent Analyzer

A multi-agent pipeline built on LangGraph StateGraph that analyzes frontend web projects for **SEO** (Search Engine Optimization), **AEO** (Answer Engine Optimization), and **GEO** (Generative Engine Optimization) issues and opportunities.

It uses a combination of an Orchestrator agent to synthesize the full picture and smaller File Agents that analyze individual files in parallel. A smart caching layer ensures unchanged files are never unnecessarily re-analyzed, saving API costs and time.

## Features

- **Multi-Agent Architecture**:
  - **Business Context Agent**: Scans key pages and synthesizes a business context, allowing for interactive user confirmation.
  - **File Agents**: Parallel fan-out execution to analyze individual changed files concurrently.
  - **Orchestrator**: Detects global conflicts, missing elements across the whole project, and produces the final report.
- **Smart Caching**: Computes MD5 hashes for relevant files and caches results in `.seo-memory.json`.
- **Comprehensive Analysis**: Detects issues and provides actionable recommendations across SEO, AEO, and GEO categories.
- **Dry-Run Mode**: See the analysis plan and framework detection without spending any API tokens.

## Prerequisites

- Python 3.8+
- An Anthropic API key

## Usage

Run the analyzer by pointing it to your frontend web project directory:

```bash
python analyze.py /path/to/your/frontend/project --api-key sk-ant-...
```

If you do not provide the `--api-key` flag, the CLI will securely prompt you to enter it.

### CLI Flags

| Flag | Description |
|---|---|
| `project_path` | **(Required)** Path to the frontend project directory to analyze. |
| `--force` | Ignore cache — re-analyze all files. |
| `--refresh-context` | Re-run the Business Context Agent even if context is cached. |
| `--dry-run` | Show analysis plan, framework detection, and cost estimate — no API calls or file writes. |
| `--api-key` | Anthropic API key. If not provided, you will be prompted securely. |

## How it Works

1. **Cache Manager**: Reads `.seo-memory.json`, computes file hashes, and determines which files need analysis versus which can be skipped.
2. **Business Context Agent**: Synthesizes a `BusinessContext` object from the project's key pages (first run only, then cached). Prompts the user for confirmation.
3. **File Agents**: Spawned in parallel to analyze new or changed files, sharing a global registry of schema types, meta tags, and canonical URLs.
4. **Cache Writer**: Merges fresh and cached results, writing an updated `.seo-memory.json`.
5. **Orchestrator**: Synthesizes everything into a comprehensive `seo-report.md` saved to the target project directory.

## Documentation

- [Architecture Details](ARCHITECTURE.md)
- [Data Models](DATA_MODELS.md)
- [Coding Rules](CODING_RULES.md)
- [SEO/AEO/GEO Checklist](CHECKLIST.md)
