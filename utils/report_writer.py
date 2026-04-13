"""Markdown report assembly helpers used by the Orchestrator."""

from __future__ import annotations

from datetime import datetime, timezone

from models import FileAnalysis, Recommendation

# Priority emoji map for per-file headers
_PRIORITY_EMOJI = {"high": "🔴", "medium": "🟡", "low": "🟢"}
_CATEGORY_LABEL = {"SEO": "SEO", "AEO": "AEO", "GEO": "GEO"}


def build_report_header(
    analyzed_count: int,
    cached_count: int,
    business_context: dict,
) -> str:
    """Render the report title block and business context summary.

    Args:
        analyzed_count: Number of files that were re-analyzed by LLM.
        cached_count: Number of files loaded from cache.
        business_context: Confirmed BusinessContext dict.

    Returns:
        Markdown string for the header section.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines: list[str] = [
        "# SEO/AEO/GEO Analysis Report",
        f"_Generated: {timestamp} | Files analyzed: {analyzed_count} new/changed, "
        f"{cached_count} from cache_",
        "",
        "## Business Context Summary",
        "",
    ]

    if business_context:
        bc = business_context
        lines += [
            f"- **Industry:** {bc.get('industry', 'N/A')}",
            f"- **Product/Service:** {bc.get('product_or_service', 'N/A')}",
            f"- **Target Audience:** {bc.get('target_audience', 'N/A')}",
            f"- **USP:** {bc.get('usp', 'N/A')}",
            f"- **Location:** {bc.get('location', 'N/A')}",
            f"- **Tone:** {bc.get('tone', 'N/A')}",
            f"- **Conversion Goal:** {bc.get('conversion_goal', 'N/A')}",
            f"- **Existing Keywords:** "
            + ", ".join(bc.get("existing_keywords", []) or ["N/A"]),
        ]
    else:
        lines.append("_Business context not available._")

    lines.append("")
    return "\n".join(lines)


def build_file_section(analysis: FileAnalysis, project_path: str) -> str:
    """Render the per-file recommendations section.

    Args:
        analysis: Completed FileAnalysis for one file.
        project_path: Project root (used to make path relative if needed).

    Returns:
        Markdown string for one file section.
    """
    rel_path = analysis["file_path"]
    cache_tag = "_(from cache — unchanged)_" if analysis.get("from_cache") else "_(re-analyzed)_"
    icon = "📦" if analysis.get("from_cache") else "🔄"

    lines: list[str] = [
        f"### {icon} {rel_path} {cache_tag}",
        "",
    ]

    recommendations: list[Recommendation] = analysis.get("recommendations", [])
    if not recommendations:
        lines.append("_No recommendations — file looks good._")
        lines.append("")
        return "\n".join(lines)

    for rec in recommendations:
        priority = rec.get("priority", "low").upper()
        category = rec.get("category", "SEO")
        change = rec.get("change", "")
        reason = rec.get("reason", "")
        example = rec.get("example", "")

        lines.append(f"- **[{priority} | {category}]** {change}")
        if reason:
            lines.append(f"  - _Why:_ {reason}")
        if example:
            lines.append(f"  - _Example:_ `{example}`")

    lines.append("")
    return "\n".join(lines)


def build_per_file_section(
    file_analyses: dict,
    analyzed_files: list[str],
    cached_files: list[str],
) -> str:
    """Render the full ## Per-File Recommendations section.

    Analyzed (re-processed) files are listed first, then cached files.

    Args:
        file_analyses: Mapping of file_path → FileAnalysis for all files.
        analyzed_files: Paths that were freshly analyzed.
        cached_files: Paths that came from cache.

    Returns:
        Markdown section string.
    """
    lines: list[str] = ["## Per-File Recommendations", ""]

    ordered = list(analyzed_files) + list(cached_files)
    for path in ordered:
        analysis = file_analyses.get(path)
        if analysis:
            lines.append(build_file_section(analysis, ""))

    return "\n".join(lines)


def build_cache_status_section(
    analyzed_count: int,
    cached_count: int,
    last_run: str | None,
) -> str:
    """Render the ## Cache Status footer section.

    Args:
        analyzed_count: Files freshly analyzed.
        cached_count: Files loaded from cache.
        last_run: ISO timestamp of the previous run, or None.

    Returns:
        Markdown string for the cache status section.
    """
    last_run_label = last_run or "N/A"
    return (
        "## Cache Status\n"
        f"_{cached_count} files loaded from cache | "
        f"{analyzed_count} files re-analyzed | "
        f"Last full run: {last_run_label}_\n"
    )
