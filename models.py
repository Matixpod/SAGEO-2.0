"""Data models, TypedDicts, constants, and shared utilities for the SEO/AEO/GEO analyzer."""

from __future__ import annotations

import json
import re
from typing import Annotated, TypedDict


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

CACHE_VERSION = "1.0"
CACHE_FILENAME = ".seo-memory.json"
CACHE_MAX_AGE_DAYS = 30

ORCHESTRATOR_MODEL = "claude-opus-4-6"
FILE_AGENT_MODEL = "claude-sonnet-4-6"
ORCHESTRATOR_MAX_TOKENS = 8000
FILE_AGENT_MAX_TOKENS = 4000

SKIP_DIRS = {"node_modules", ".git", "dist", ".next", "out", "build", ".cache"}
ANALYZE_EXTENSIONS = {".html", ".jsx", ".tsx", ".astro", ".vue"}
JS_EXTENSIONS = {".js", ".ts"}  # only if they contain JSON-LD schema patterns
MAX_FILES_WITHOUT_CONFIRMATION = 50

JSONLD_SIGNALS = ("application/ld+json", "schema.org")

# Approximate token estimates for cost guard
TOKENS_PER_FILE_AGENT = 2000
TOKENS_ORCHESTRATOR = 6000
COST_PER_1K_TOKENS_USD = 0.003  # conservative blended estimate


# ---------------------------------------------------------------------------
# TypedDicts
# ---------------------------------------------------------------------------

class Issue(TypedDict):
    """A single SEO/AEO/GEO issue found in a file."""

    type: str        # e.g. "missing_meta_description", "duplicate_h1"
    severity: str    # "high" | "medium" | "low"
    description: str # human-readable explanation


class Recommendation(TypedDict):
    """A single actionable recommendation for a file."""

    priority: str   # "high" | "medium" | "low"
    category: str   # "SEO" | "AEO" | "GEO"
    change: str     # what to do, specific and actionable
    reason: str     # why — must reference BusinessContext or global_registry
    example: str    # before/after snippet or concrete suggestion


class FileAnalysis(TypedDict):
    """Full analysis result for a single file."""

    file_path: str          # relative path from project root
    file_hash: str          # MD5 hash at time of analysis
    analyzed_at: str        # ISO 8601 timestamp
    from_cache: bool        # True if loaded from .seo-memory.json

    seo_issues: list[Issue]
    aeo_issues: list[Issue]
    geo_issues: list[Issue]
    recommendations: list[Recommendation]


class BusinessContext(TypedDict):
    """Business context synthesized from homepage scan + user confirmation."""

    industry: str               # e.g. "e-commerce", "legal services", "SaaS"
    product_or_service: str     # what is being sold or offered
    target_audience: str        # who the customers are
    usp: str                    # unique selling proposition
    location: str               # city/country or "global"
    tone: str                   # "formal", "casual", "technical", "friendly"
    existing_keywords: list[str]# keywords already present on the site
    conversion_goal: str        # e.g. "contact form", "purchase", "newsletter signup"
    confirmed_by_user: bool     # True once user accepted via CLI input()


# ---------------------------------------------------------------------------
# Reducers for parallel state updates (required by LangGraph Send() fan-out)
# ---------------------------------------------------------------------------

def merge_file_analyses(left: dict, right: dict) -> dict:
    """Merge two file_analyses dicts; right wins on key conflict.

    Used as the reducer for concurrent writes from parallel file agents.
    """
    merged = dict(left or {})
    merged.update(right or {})
    return merged


def merge_global_registry(left: dict, right: dict) -> dict:
    """Merge two global_registry dicts across concurrent file-agent writes.

    Unions json_ld_types (sets), merges meta_tags / canonical_urls dicts
    (first writer wins per key), deduplicates h1_usage entries, and
    preserves whichever business_context is non-empty.
    """
    if not left:
        return right or {}
    if not right:
        return left

    left_types = left.get("json_ld_types") or set()
    right_types = right.get("json_ld_types") or set()
    if not isinstance(left_types, set):
        left_types = set(left_types)
    if not isinstance(right_types, set):
        right_types = set(right_types)

    merged_meta = dict(left.get("meta_tags") or {})
    for tag, owner in (right.get("meta_tags") or {}).items():
        merged_meta.setdefault(tag, owner)

    merged_canonical = dict(left.get("canonical_urls") or {})
    for url, owner in (right.get("canonical_urls") or {}).items():
        merged_canonical.setdefault(url, owner)

    seen: set[tuple[str, str]] = set()
    combined_h1: list[dict] = []
    for item in (left.get("h1_usage") or []) + (right.get("h1_usage") or []):
        key = (item.get("file", ""), item.get("h1_text", ""))
        if key not in seen:
            seen.add(key)
            combined_h1.append(item)

    return {
        "json_ld_types": left_types | right_types,
        "meta_tags": merged_meta,
        "canonical_urls": merged_canonical,
        "h1_usage": combined_h1,
        "business_context": (
            right.get("business_context") or left.get("business_context") or {}
        ),
    }


class AgentState(TypedDict):
    """Shared LangGraph state passed between all nodes.

    Note: file_analyses and global_registry use Annotated reducers because
    parallel file-agent nodes write to them concurrently via Send().
    """

    project_path: str           # absolute path to the analyzed project
    framework: str              # detected frontend framework (e.g. "nextjs-app")
    cache_path: str             # absolute path to .seo-memory.json
    cache_data: dict            # raw loaded cache, or {} if no cache exists
    cache_version: str          # must match CACHE_VERSION constant ("1.0")

    business_context: dict      # confirmed BusinessContext (see BusinessContext)

    file_list: list[str]        # all relevant files found in project
    files_to_analyze: list[str] # new or changed files — will call LLM
    files_to_skip: list[str]    # unchanged files — loaded from cache

    current_hashes: dict                                     # abs_path → md5
    file_analyses: Annotated[dict, merge_file_analyses]      # rel_path → FileAnalysis
    global_registry: Annotated[dict, merge_global_registry]  # shared mutable registry

    report: str                 # final Markdown report string
    dry_run: bool               # if True, skip all LLM calls
    force: bool                 # if True, ignore cache, analyze everything
    refresh_context: bool       # if True, re-run Business Context Agent


# ---------------------------------------------------------------------------
# Default global_registry factory
# ---------------------------------------------------------------------------

def make_empty_registry() -> dict:
    """Return an empty global_registry with all expected keys.

    Returns:
        dict: A fresh registry with empty collections for each tracked key.
    """
    return {
        "json_ld_types": set(),
        "meta_tags": {},
        "canonical_urls": {},
        "h1_usage": [],
        "business_context": {},
    }


# ---------------------------------------------------------------------------
# Structured output parser
# ---------------------------------------------------------------------------

def extract_analysis(response_text: str) -> dict:
    """Extract and parse the JSON object inside <analysis>...</analysis> tags.

    Args:
        response_text: Raw text returned by the LLM.

    Returns:
        Parsed dict from the <analysis> block.

    Raises:
        ValueError: If no <analysis> block is found.
        json.JSONDecodeError: If the block content is not valid JSON.
    """
    match = re.search(r"<analysis>(.*?)</analysis>", response_text, re.DOTALL)
    if not match:
        raise ValueError("No <analysis> block found in model response")
    return json.loads(match.group(1).strip())


# ---------------------------------------------------------------------------
# Registry serialisation helpers
# ---------------------------------------------------------------------------

def registry_to_json(registry: dict) -> dict:
    """Convert in-memory registry (set → list) for JSON serialisation.

    Args:
        registry: The in-memory global_registry dict.

    Returns:
        A copy safe for json.dump().
    """
    out = dict(registry)
    out["json_ld_types"] = list(registry.get("json_ld_types", set()))
    return out


def registry_from_json(data: dict) -> dict:
    """Convert loaded JSON registry (list → set) for in-memory use.

    Args:
        data: Dict loaded from .seo-memory.json's global_registry section.

    Returns:
        Registry with json_ld_types as a set().
    """
    out = dict(data)
    out["json_ld_types"] = set(data.get("json_ld_types", []))
    return out
