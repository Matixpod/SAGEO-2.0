"""Orchestrator Agent — global synthesis, conflict detection, report generation."""

from __future__ import annotations

import json
import os
import time

import anthropic
from rich.console import Console
from rich.panel import Panel

from models import (
    AgentState,
    ORCHESTRATOR_MODEL,
    ORCHESTRATOR_MAX_TOKENS,
    registry_to_json,
)
from utils.file_discovery import detect_framework
from utils.framework_parsing import schema_present_in_registry
from utils.report_writer import build_cache_status_section

console = Console()

_CHECKLIST_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "CHECKLIST.md")
_REPORT_FILENAME = "seo-report.md"


def _load_checklist_global_section() -> str:
    """Extract only the Global-Level Checks section from CHECKLIST.md.

    Returns:
        The global checks section text, or full checklist if section not found.
    """
    try:
        with open(_CHECKLIST_PATH, "r", encoding="utf-8") as fh:
            content = fh.read()
    except OSError:
        return "(CHECKLIST.md not found)"

    marker = "## Global-Level Checks"
    idx = content.find(marker)
    if idx != -1:
        return content[idx:]
    return content


def _build_orchestrator_system_prompt(
    business_context: dict,
    global_registry: dict,
    all_analyses_json: str,
    checklist_global: str,
) -> str:
    """Compose the orchestrator system prompt.

    Args:
        business_context: Confirmed BusinessContext dict.
        global_registry: Final accumulated global_registry.
        all_analyses_json: JSON string of all FileAnalysis objects.
        checklist_global: Global-level checks section of CHECKLIST.md.

    Returns:
        System prompt string for the Orchestrator.
    """
    bc_json = json.dumps(business_context, indent=2, ensure_ascii=False)
    registry_json = json.dumps(registry_to_json(global_registry), indent=2, ensure_ascii=False)

    return f"""You are a senior SEO strategist performing a global analysis pass across an entire
frontend web project. You have received individual file analyses from specialist agents.

BUSINESS CONTEXT:
{bc_json}

GLOBAL REGISTRY (accumulated from all file agents):
{registry_json}

ALL FILE ANALYSES:
{all_analyses_json}

YOUR TASK:
1. Detect global conflicts (e.g., duplicate schema types, conflicting canonicals)
2. Detect missing site-wide elements (e.g., no Organization schema anywhere)
3. Identify AEO and GEO gaps that only become visible at the project level
4. Synthesize all file-level recommendations into a prioritized Markdown report

Use the global checks section of this checklist:
{checklist_global}

Generate the complete seo-report.md content following EXACTLY this report format:

# SEO/AEO/GEO Analysis Report
_Generated: <ISO timestamp> | Files analyzed: X new/changed, Y from cache_

## Business Context Summary
<summary of BusinessContext in plain language>

## Global Issues
<conflicts, missing site-wide elements — orchestrator findings only>

## Per-File Recommendations

### 🔄 path/to/file.html _(re-analyzed)_
- **[HIGH | SEO]** Add missing meta description
  - _Why:_ <reason referencing BusinessContext>
  - _Example:_ `<meta name="description" content="...">`

### 📦 path/to/other.html _(from cache — unchanged)_
- **[MEDIUM | GEO]** Add Person schema for the author byline
  - _Why:_ ...
  - _Example:_ ...

## What's Already Done Well
<positive findings — NEVER skip this section>

## Recommended Implementation Order
1. [HIGH priority items across all files]
2. [MEDIUM priority items]
3. [LOW priority items]

## Cache Status
_X files loaded from cache | Y files re-analyzed | Last full run: <date>_

IMPORTANT:
- Include EVERY recommendation from every file analysis — do not summarize or omit
- The "Why" for each recommendation MUST reference BusinessContext or global_registry data
- Include the "What's Already Done Well" section even if brief
- If 0 files were changed, note "No files changed since last run — report based on cached data"
"""


# ---------------------------------------------------------------------------
# Validation pass — deterministic post-filter on LLM recommendations
# ---------------------------------------------------------------------------

# Map canonical schema names to loose regex fragments used to detect them in
# free-text recommendation "change" fields. Intentionally conservative.
_SCHEMA_DETECT_TERMS = (
    "LocalBusiness", "Organization", "WebSite", "WebPage", "FAQPage",
    "BreadcrumbList", "Article", "NewsArticle", "BlogPosting", "Product",
    "Review", "AggregateRating", "Person", "Event", "Recipe", "HowTo",
    "Service", "HVACBusiness", "Plumber", "Electrician", "Attorney",
    "Dentist", "MedicalBusiness", "AutomotiveBusiness", "ProfessionalService",
    "Restaurant", "Store",
)

_METADATA_FIELD_TERMS = {
    "title", "description", "keywords", "openGraph", "twitter",
    "robots", "canonical", "alternates", "icons", "authors",
    "viewport", "themeColor", "colorScheme",
}


def _schema_types_in_text(text: str) -> list[str]:
    """Return schema type names mentioned in the recommendation text."""
    lower = text.lower()
    hits: list[str] = []
    for term in _SCHEMA_DETECT_TERMS:
        if term.lower() in lower:
            hits.append(term)
    return hits


def _metadata_fields_in_text(text: str) -> list[str]:
    """Return metadata field names mentioned in the recommendation text."""
    lower = text.lower()
    hits: list[str] = []
    for field in _METADATA_FIELD_TERMS:
        if field.lower() in lower:
            hits.append(field)
    return hits


def _is_add_schema_rec(rec: dict) -> bool:
    """Heuristic: does this recommendation propose adding/creating a schema?"""
    text = (rec.get("change") or "").lower()
    return any(k in text for k in ("add ", "create ", "include ", "implement "))


def _is_missing_h1_rec(rec: dict) -> bool:
    text = (rec.get("change") or "").lower()
    return "h1" in text and any(k in text for k in ("add", "missing", "create", "include"))


def validate_recommendations(
    file_analyses: dict,
    global_registry: dict,
    project_structure: dict,
) -> tuple[dict, list[str]]:
    """Post-filter LLM-produced recommendations against known project state.

    Three deterministic corrections, each logged:
      1. Remove "add schema X" when X (or its sub-type) is already in the
         global registry. Sub-type equivalence is handled by
         ``schema_present_in_registry`` — e.g. an existing HVACBusiness
         satisfies a "missing LocalBusiness" recommendation.
      2. Remove "add metadata field F" when F is already defined in any
         layout in the page's layout chain (Next.js App Router inheritance).
      3. Flag "missing H1" recommendations for pages whose imported
         components already render an H1.

    Args:
        file_analyses: rel_path → FileAnalysis dict.
        global_registry: accumulated global registry (json_ld_types is a set).
        project_structure: {
            "framework": str,
            "layout_chains": {rel_path: [abs_layout_path, ...]},
        }

    Returns:
        (cleaned_file_analyses, removed_log_lines)
    """
    registry_types = global_registry.get("json_ld_types") or set()
    if not isinstance(registry_types, set):
        registry_types = set(registry_types)

    cleaned: dict = {}
    removed_log: list[str] = []

    for rel_path, analysis in file_analyses.items():
        updated = dict(analysis)
        recs = list(analysis.get("recommendations") or [])
        kept: list[dict] = []

        inherited_meta: set[str] = set(analysis.get("inherited_metadata_fields") or [])
        component_h1 = (analysis.get("h1_in_components") or {}).get("h1_text")
        layout_chain = project_structure.get("layout_chains", {}).get(rel_path, [])

        for rec in recs:
            change = rec.get("change") or ""
            priority = (rec.get("priority") or "?").upper()
            category = rec.get("category") or "?"
            reason_removed: str | None = None

            if _is_add_schema_rec(rec):
                for schema_type in _schema_types_in_text(change):
                    if schema_present_in_registry(schema_type, registry_types):
                        reason_removed = (
                            f"schema '{schema_type}' already present in global registry "
                            f"(types: {sorted(registry_types)})"
                        )
                        break

            if reason_removed is None and inherited_meta:
                for field in _metadata_fields_in_text(change):
                    if field in inherited_meta:
                        layout_hint = layout_chain[0] if layout_chain else "layout chain"
                        reason_removed = (
                            f"metadata '{field}' inherited from {layout_hint}"
                        )
                        break

            if reason_removed is None and component_h1 and _is_missing_h1_rec(rec):
                comp = (analysis.get("h1_in_components") or {}).get("component_name") or "child component"
                reason_removed = (
                    f"H1 rendered by imported component '{comp}' (text: \"{component_h1}\")"
                )

            if reason_removed is not None:
                log_line = (
                    f"⚠️ Removed: [{priority} | {category}] {change} "
                    f"— already present in {rel_path}: {reason_removed}"
                )
                removed_log.append(log_line)
                console.print(f"[yellow]{log_line}[/yellow]")
            else:
                kept.append(rec)

        updated["recommendations"] = kept
        cleaned[rel_path] = updated

    return cleaned, removed_log


def _build_project_structure(state: AgentState) -> dict:
    """Aggregate per-file structural context into a project-wide summary."""
    file_analyses = state.get("file_analyses", {}) or {}
    layout_chains = {
        rel: list(fa.get("layout_chain") or [])
        for rel, fa in file_analyses.items()
    }
    framework = state.get("framework")
    if not framework:
        project_path = state.get("project_path") or ""
        framework = detect_framework(project_path) if project_path else "unknown"
    return {
        "framework": framework,
        "layout_chains": layout_chains,
    }


def _format_validation_section(removed_log: list[str]) -> str:
    """Render the Validation Corrections section for the report."""
    if not removed_log:
        return (
            "\n\n## Validation Corrections\n\n"
            "_No corrections required — every file-agent recommendation passed verification._\n"
        )
    lines = ["\n\n## Validation Corrections", ""]
    lines.append(
        "_The following recommendations were auto-removed after verification "
        "against the project's layout chain, imported components, and global "
        "schema registry:_"
    )
    lines.append("")
    for entry in removed_log:
        lines.append(f"- {entry}")
    lines.append("")
    return "\n".join(lines)


def _trim_analyses_for_prompt(file_analyses: dict, max_chars: int = 80_000) -> str:
    """Serialise file analyses to JSON, trimming if over the character limit.

    Args:
        file_analyses: Mapping of rel_path → FileAnalysis.
        max_chars: Approximate character budget.

    Returns:
        JSON string, truncated with a notice if needed.
    """
    full = json.dumps(file_analyses, indent=2, ensure_ascii=False)
    if len(full) <= max_chars:
        return full

    # Trim: include all files but truncate their content
    trimmed: dict = {}
    for path, analysis in file_analyses.items():
        slim = dict(analysis)
        # Keep all recommendations but truncate issues lists
        slim["seo_issues"] = analysis.get("seo_issues", [])[:5]
        slim["aeo_issues"] = analysis.get("aeo_issues", [])[:5]
        slim["geo_issues"] = analysis.get("geo_issues", [])[:5]
        trimmed[path] = slim

    result = json.dumps(trimmed, indent=2, ensure_ascii=False)
    if len(result) > max_chars:
        result = result[:max_chars] + "\n... [truncated — too many files for single prompt]"
    return result


def run_orchestrator(state: AgentState) -> dict:
    """Orchestrator node — always runs, produces the final seo-report.md.

    Args:
        state: Final AgentState after Cache Writer has run.

    Returns:
        Partial state dict with updated "report" field.
    """
    # Dry-run: skip LLM call and report write
    if state.get("dry_run", False):
        return {"report": ""}

    project_path = state["project_path"]
    business_context = state.get("business_context", {})
    global_registry = state.get("global_registry", {})
    file_analyses = state.get("file_analyses", {})
    files_to_analyze = state.get("files_to_analyze", [])
    files_to_skip = state.get("files_to_skip", [])
    cache_data = state.get("cache_data", {})

    analyzed_count = len(files_to_analyze)
    cached_count = len(files_to_skip)
    last_run = cache_data.get("last_run")

    # Deterministic validation pass — filters LLM false positives before we
    # hand the analyses to the Orchestrator LLM. Also feeds a dedicated
    # "Validation Corrections" section into the final report.
    project_structure = _build_project_structure(state)
    file_analyses, removed_log = validate_recommendations(
        file_analyses, global_registry, project_structure
    )
    if removed_log:
        console.print(
            f"[yellow]Validation removed {len(removed_log)} recommendation(s) "
            f"already satisfied by the codebase.[/yellow]"
        )

    checklist_global = _load_checklist_global_section()
    all_analyses_json = _trim_analyses_for_prompt(file_analyses)

    console.print("[blue]Orchestrator: generating final report...[/blue]")

    system_prompt = _build_orchestrator_system_prompt(
        business_context,
        global_registry,
        all_analyses_json,
        checklist_global,
    )

    user_prompt = (
        f"Project has {analyzed_count} newly analyzed files and {cached_count} cached files.\n"
        f"Generate the complete seo-report.md now."
    )

    validation_section = _format_validation_section(removed_log)

    if not file_analyses:
        console.print("[yellow]No file analyses available — generating minimal report.[/yellow]")
        report = _minimal_report(analyzed_count, cached_count, last_run)
        report += validation_section
        return _write_and_return(report, project_path)

    client = anthropic.Anthropic()

    attempts = 0
    max_attempts = 2
    while attempts < max_attempts:
        try:
            response = client.messages.create(
                model=ORCHESTRATOR_MODEL,
                max_tokens=ORCHESTRATOR_MAX_TOKENS,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            report = response.content[0].text.strip()
            break
        except anthropic.RateLimitError as exc:
            console.print(f"[yellow]Rate limit exceeded in Orchestrator. Pausing for 60s to reset...[/yellow]")
            time.sleep(60)
        except anthropic.APIError as exc:
            attempts += 1
            console.print(f"[red]Orchestrator API error (attempt {attempts}): {exc}[/red]")
            if attempts < max_attempts:
                time.sleep(5)
            else:
                report = _minimal_report(analyzed_count, cached_count, last_run)

    report = report + validation_section
    return _write_and_return(report, project_path)


def _minimal_report(analyzed: int, cached: int, last_run: str | None) -> str:
    """Fallback report when the LLM call fails or no analyses exist.

    Args:
        analyzed: Number of files analyzed.
        cached: Number of files from cache.
        last_run: ISO timestamp of last run.

    Returns:
        Minimal valid report Markdown string.
    """
    from datetime import datetime, timezone
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cache_status = build_cache_status_section(analyzed, cached, last_run)
    return (
        f"# SEO/AEO/GEO Analysis Report\n"
        f"_Generated: {ts} | Files analyzed: {analyzed} new/changed, {cached} from cache_\n\n"
        "## Global Issues\n\n"
        "_Report generation failed — please re-run the analyzer._\n\n"
        f"{cache_status}"
    )


def _write_and_return(report: str, project_path: str) -> dict:
    """Write the report to seo-report.md and return state update.

    Args:
        report: Full Markdown report string.
        project_path: Project root directory to write into.

    Returns:
        State partial dict with "report" set.
    """
    report_path = os.path.join(project_path, _REPORT_FILENAME)
    try:
        with open(report_path, "w", encoding="utf-8") as fh:
            fh.write(report)
        console.print(
            Panel(
                f"[green]Report written:[/green] {report_path}",
                title="Orchestrator",
                border_style="green",
            )
        )
    except OSError as exc:
        console.print(f"[red]Failed to write report: {exc}[/red]")

    return {"report": report}
