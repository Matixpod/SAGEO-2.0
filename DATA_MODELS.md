# Data Models — SEO/AEO/GEO Multi-Agent Analyzer

All TypedDicts and data structures used across the system.
The coding agent must use these definitions exactly — do not improvise field names or types.

---

## AgentState (LangGraph StateGraph TypedDict)

```python
from typing import TypedDict

class AgentState(TypedDict):
    project_path: str           # absolute path to the analyzed project
    cache_path: str             # absolute path to .seo-memory.json
    cache_data: dict            # raw loaded cache, or {} if no cache exists
    cache_version: str          # must match CACHE_VERSION constant ("1.0")

    business_context: dict      # confirmed BusinessContext (see below)

    file_list: list[str]        # all relevant files found in project
    files_to_analyze: list[str] # new or changed files — will call LLM
    files_to_skip: list[str]    # unchanged files — loaded from cache

    current_hashes: dict        # { file_path: md5_hex_string }
    file_analyses: dict         # { file_path: FileAnalysis } — ALL files
    global_registry: dict       # shared mutable state across all agents

    report: str                 # final Markdown report string
    dry_run: bool               # if True, skip all LLM calls
    force: bool                 # if True, ignore cache, analyze everything
    refresh_context: bool       # if True, re-run Business Context Agent
```

---

## BusinessContext

```python
class BusinessContext(TypedDict):
    industry: str               # e.g. "e-commerce", "legal services", "SaaS"
    product_or_service: str     # what is being sold or offered
    target_audience: str        # who the customers are
    usp: str                    # unique selling proposition
    location: str               # city/country or "global"
    tone: str                   # "formal", "casual", "technical", "friendly"
    existing_keywords: list[str]# keywords already present on the site
    conversion_goal: str        # e.g. "contact form", "purchase", "newsletter signup"
    confirmed_by_user: bool     # True once user accepted via CLI input()
```

---

## FileAnalysis

```python
class FileAnalysis(TypedDict):
    file_path: str              # relative path from project root
    file_hash: str              # MD5 hash at time of analysis
    analyzed_at: str            # ISO 8601 timestamp
    from_cache: bool            # True if loaded from .seo-memory.json

    seo_issues: list[Issue]
    aeo_issues: list[Issue]
    geo_issues: list[Issue]
    recommendations: list[Recommendation]
```

---

## Issue

```python
class Issue(TypedDict):
    type: str                   # e.g. "missing_meta_description", "duplicate_h1"
    severity: str               # "high" | "medium" | "low"
    description: str            # human-readable explanation
```

---

## Recommendation

```python
class Recommendation(TypedDict):
    priority: str               # "high" | "medium" | "low"
    category: str               # "SEO" | "AEO" | "GEO"
    change: str                 # what to do, specific and actionable
    reason: str                 # why — must reference BusinessContext or global_registry
    example: str                # before/after snippet or concrete suggestion
```

---

## global_registry (dict shape)

```python
global_registry = {
    # Set of schema.org @type values already used anywhere in the project
    # e.g. {"WebSite", "FAQPage", "BreadcrumbList"}
    "json_ld_types": set(),

    # Which file "owns" each meta tag (only one file should own each)
    # e.g. {"og:title": "src/layout.html", "canonical": "src/pages/index.html"}
    "meta_tags": {},

    # Canonical URLs declared and which file declares them
    # e.g. {"https://example.com/about": "src/pages/about.html"}
    "canonical_urls": {},

    # All H1 tags found across the project
    # e.g. [{"file": "src/index.html", "h1_text": "Best SEO Agency in Warsaw"}]
    "h1_usage": [],

    # The confirmed BusinessContext object (set by Business Context Agent)
    "business_context": {},
}
```

---

## .seo-memory.json (cache file schema)

```json
{
  "cache_version": "1.0",
  "last_run": "2025-01-15T14:32:00Z",
  "project_path": "/absolute/path/to/project",
  "business_context": { "...BusinessContext fields..." },
  "file_hashes": {
    "src/index.html": "abc123def456...",
    "src/about.html": "789xyz..."
  },
  "file_analyses": {
    "src/index.html": { "...FileAnalysis fields..." },
    "src/about.html": { "...FileAnalysis fields..." }
  },
  "global_registry": {
    "json_ld_types": ["WebSite", "FAQPage"],
    "meta_tags": { "og:title": "src/layout.html" },
    "canonical_urls": { "https://example.com": "src/index.html" },
    "h1_usage": [{ "file": "src/index.html", "h1_text": "..." }],
    "business_context": { "...BusinessContext fields..." }
  }
}
```

> **Note:** `json_ld_types` is stored as a JSON array in the file (JSON has no Set type)
> but must be converted to `set()` when loaded into AgentState.

---

## CACHE_VERSION constant

```python
# In utils/cache_io.py
CACHE_VERSION = "1.0"
```

If the loaded cache has a different `cache_version`, invalidate the entire cache
and treat the run as a first run. Print a warning to the CLI.

---

## File agent structured output format

File agents must return JSON inside XML tags. The model is instructed to produce:

```xml
<analysis>
{
  "seo_issues": [...],
  "aeo_issues": [...],
  "geo_issues": [...],
  "recommendations": [
    {
      "priority": "high",
      "category": "AEO",
      "change": "Add FAQPage schema with 3 questions about pricing",
      "reason": "Target audience (small business owners) frequently searches 'how much does X cost'",
      "example": "<script type='application/ld+json'>{ \"@type\": \"FAQPage\", ... }</script>"
    }
  ]
}
</analysis>
```

Parse this with a dedicated extractor — never use `eval()` or rely on raw response text.

```python
import re, json

def extract_analysis(response_text: str) -> dict:
    match = re.search(r"<analysis>(.*?)</analysis>", response_text, re.DOTALL)
    if not match:
        raise ValueError("No <analysis> block found in model response")
    return json.loads(match.group(1).strip())
```
