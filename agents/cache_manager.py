"""Cache Manager — hashes files, splits into analyze/skip, seeds global_registry."""

from __future__ import annotations

import os
from datetime import datetime, timezone

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from models import (
    AgentState,
    CACHE_FILENAME,
    CACHE_MAX_AGE_DAYS,
    MAX_FILES_WITHOUT_CONFIRMATION,
    TOKENS_PER_FILE_AGENT,
    TOKENS_ORCHESTRATOR,
    COST_PER_1K_TOKENS_USD,
    make_empty_registry,
)
from utils.cache_io import (
    check_cache_age,
    extract_registry_from_cache,
    load_cache,
)
from utils.file_discovery import discover_files, make_relative
from utils.hasher import hash_file_list

console = Console()


def _seed_registry_from_cache(cache_data: dict) -> dict:
    """Build global_registry pre-populated from all cached file analyses.

    This gives parallel file agents the full project picture before they start.

    Args:
        cache_data: Raw loaded cache dict.

    Returns:
        Populated global_registry dict.
    """
    registry = extract_registry_from_cache(cache_data)

    cached_analyses: dict = cache_data.get("file_analyses", {})
    for _path, analysis in cached_analyses.items():
        for schema_type in analysis.get("json_ld_types_found", []):
            registry["json_ld_types"].add(schema_type)
        for tag, owner in (analysis.get("meta_tags_found") or {}).items():
            if tag not in registry["meta_tags"]:
                registry["meta_tags"][tag] = analysis.get("file_path", _path)
        canonical = analysis.get("canonical_url_found")
        if canonical:
            registry["canonical_urls"][canonical] = analysis.get("file_path", _path)
        h1 = analysis.get("h1_found")
        if h1:
            registry["h1_usage"].append(
                {"file": analysis.get("file_path", _path), "h1_text": h1}
            )

    return registry


def _show_dry_run_table(
    files_to_analyze: list[str],
    files_to_skip: list[str],
    project_path: str,
) -> None:
    """Display a Rich Table with per-file status and token estimates.

    Args:
        files_to_analyze: Files that would be sent to LLM.
        files_to_skip: Files that would be loaded from cache.
        project_path: Project root for relative paths.
    """
    table = Table(title="Dry Run — Analysis Plan", show_lines=True)
    table.add_column("File", style="cyan", no_wrap=False)
    table.add_column("Status", justify="center")
    table.add_column("Est. tokens", justify="right")

    for fp in sorted(files_to_analyze):
        rel = make_relative(fp, project_path)
        table.add_row(rel, "[yellow]🔄 will analyze[/yellow]", f"~{TOKENS_PER_FILE_AGENT:,}")

    for fp in sorted(files_to_skip):
        rel = make_relative(fp, project_path)
        table.add_row(rel, "[green]✅ cached[/green]", "—")

    console.print(table)

    total_tokens = len(files_to_analyze) * TOKENS_PER_FILE_AGENT + TOKENS_ORCHESTRATOR
    est_cost = (total_tokens / 1000) * COST_PER_1K_TOKENS_USD
    console.print(
        f"\n[bold]Total estimated tokens:[/bold] {total_tokens:,}  "
        f"[bold]Approx. cost:[/bold] ${est_cost:.4f} USD\n"
    )


def run_cache_manager(state: AgentState) -> dict:
    """Cache Manager node — no LLM calls.

    Responsibilities:
    1. Discover all relevant files in the project.
    2. Load and validate .seo-memory.json.
    3. Hash all discovered files.
    4. Split files into files_to_analyze vs files_to_skip.
    5. Pre-seed global_registry from ALL cached analyses.
    6. Pre-populate file_analyses with cached FileAnalysis objects.

    Args:
        state: Current AgentState.

    Returns:
        Partial state dict with updated fields.
    """
    project_path = state["project_path"]
    cache_path = state["cache_path"]
    force = state.get("force", False)
    dry_run = state.get("dry_run", False)

    # --- Discover files ---
    file_list = discover_files(project_path)
    rel_paths = {fp: make_relative(fp, project_path) for fp in file_list}

    # --- Load cache ---
    cache_data, cache_status = load_cache(cache_path)

    if cache_status == "missing":
        console.print("[blue]First run — no cache found.[/blue]")
    elif cache_status == "ok":
        if check_cache_age(cache_data, CACHE_MAX_AGE_DAYS):
            console.print(
                Panel(
                    f"[yellow]Cache is older than {CACHE_MAX_AGE_DAYS} days. "
                    "Consider running with --force to refresh.[/yellow]",
                    title="Cache Age Warning",
                    border_style="yellow",
                )
            )

    # --- Hash current files ---
    current_hashes = hash_file_list(file_list)

    cached_hashes: dict = cache_data.get("file_hashes", {})
    cached_analyses: dict = cache_data.get("file_analyses", {})

    # --- Split files ---
    files_to_analyze: list[str] = []
    files_to_skip: list[str] = []
    file_analyses: dict = {}

    for abs_path, rel_path in rel_paths.items():
        current_hash = current_hashes.get(abs_path, "")
        cached_hash = cached_hashes.get(rel_path, "")

        is_new = rel_path not in cached_hashes
        is_changed = (not is_new) and (current_hash != cached_hash)

        if force or is_new or is_changed:
            files_to_analyze.append(abs_path)
        else:
            files_to_skip.append(abs_path)
            # Pre-populate from cache
            cached = cached_analyses.get(rel_path)
            if cached:
                cached["from_cache"] = True
                file_analyses[rel_path] = cached

    # --- Check for deleted files ---
    known_paths = set(rel_paths.values())
    for cached_rel in list(cached_analyses.keys()):
        if cached_rel not in known_paths:
            console.print(
                f"[yellow]File deleted since last run: {cached_rel}[/yellow]"
            )

    # --- Dry-run: show plan and exit ---
    if dry_run:
        _show_dry_run_table(files_to_analyze, files_to_skip, project_path)
        return {
            "file_list": file_list,
            "files_to_analyze": [],  # signal: no LLM work
            "files_to_skip": files_to_skip,
            "current_hashes": current_hashes,
            "file_analyses": file_analyses,
            "global_registry": make_empty_registry(),
            "cache_data": cache_data,
        }

    # --- Cost guard ---
    if len(files_to_analyze) > MAX_FILES_WITHOUT_CONFIRMATION:
        total_tokens = (
            len(files_to_analyze) * TOKENS_PER_FILE_AGENT + TOKENS_ORCHESTRATOR
        )
        est_cost = (total_tokens / 1000) * COST_PER_1K_TOKENS_USD
        console.print(
            Panel(
                f"[yellow]{len(files_to_analyze)} files to analyze.\n"
                f"Estimated tokens: {total_tokens:,}\n"
                f"Estimated cost: ${est_cost:.4f} USD[/yellow]",
                title="[red]Cost Warning[/red]",
                border_style="red",
            )
        )
        confirm = input("Continue? [y/N] ").strip().lower()
        if confirm != "y":
            raise SystemExit("Aborted by user.")

    # --- Seed global_registry from ALL cached analyses ---
    global_registry = _seed_registry_from_cache(cache_data)

    # Status summary
    console.print(
        Panel(
            f"[green]Files to analyze:[/green] {len(files_to_analyze)}\n"
            f"[green]Files from cache:[/green] {len(files_to_skip)}\n"
            f"[blue]Cache status:[/blue] {cache_status}",
            title="Cache Manager",
            border_style="blue",
        )
    )

    return {
        "file_list": file_list,
        "files_to_analyze": files_to_analyze,
        "files_to_skip": files_to_skip,
        "current_hashes": current_hashes,
        "file_analyses": file_analyses,
        "global_registry": global_registry,
        "cache_data": cache_data,
    }
