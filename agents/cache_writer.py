"""Cache Writer — merges fresh + cached analyses, writes .seo-memory.json atomically."""

from __future__ import annotations

import os
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

from models import AgentState, CACHE_FILENAME
from utils.cache_io import ensure_gitignore, write_cache_atomic
from utils.file_discovery import make_relative
from utils.hasher import md5_file

console = Console()


def _build_file_hashes(
    file_analyses: dict,
    current_hashes: dict,
    project_path: str,
) -> dict:
    """Build the file_hashes section of the cache from current hashes.

    Uses current_hashes (keyed by absolute path) and returns a dict keyed
    by relative path (matching how file_analyses is keyed).

    Args:
        file_analyses: Mapping of rel_path → FileAnalysis.
        current_hashes: Mapping of abs_path → md5_hex from Cache Manager.
        project_path: Project root for relative path conversion.

    Returns:
        Dict of {rel_path: md5_hex} for all analyzed files.
    """
    rel_hashes: dict = {}
    for abs_path, hex_hash in current_hashes.items():
        rel_path = make_relative(abs_path, project_path)
        rel_hashes[rel_path] = hex_hash
    return rel_hashes


def run_cache_writer(state: AgentState) -> dict:
    """Cache Writer node — no LLM calls.

    Merges fresh FileAnalysis objects with cached ones (for unchanged files),
    then writes the complete .seo-memory.json atomically.

    Also ensures .seo-memory.json is in the project's .gitignore.

    Args:
        state: Current AgentState after all file agents have completed.

    Returns:
        Empty dict (cache writing is a side-effect only node).
    """
    # Dry-run: skip all file writes
    if state.get("dry_run", False):
        return {}

    project_path = state["project_path"]
    cache_path = state["cache_path"]
    file_analyses = state.get("file_analyses", {})
    current_hashes = state.get("current_hashes", {})
    global_registry = state.get("global_registry", {})
    business_context = state.get("business_context", {})
    cache_data = state.get("cache_data", {})

    # --- Build file_hashes for cache ---
    file_hashes = _build_file_hashes(file_analyses, current_hashes, project_path)

    # --- Remove deleted files from cached analyses ---
    active_rel_paths = set(file_hashes.keys())
    clean_analyses: dict = {
        rel: analysis
        for rel, analysis in file_analyses.items()
        if rel in active_rel_paths
    }

    # --- Compose cache payload ---
    cache_payload = {
        "cache_version": "1.0",
        "project_path": project_path,
        "business_context": business_context,
        "file_hashes": file_hashes,
        "file_analyses": clean_analyses,
        "global_registry": global_registry,
    }

    # --- Atomic write ---
    try:
        write_cache_atomic(cache_path, cache_payload)
        console.print(
            Panel(
                f"[green]Cache written:[/green] {cache_path}\n"
                f"[green]Files saved:[/green] {len(clean_analyses)}",
                title="Cache Writer",
                border_style="green",
            )
        )
    except OSError as exc:
        console.print(f"[red]Failed to write cache: {exc}[/red]")

    # --- Ensure .gitignore ---
    try:
        ensure_gitignore(project_path, CACHE_FILENAME)
    except OSError as exc:
        console.print(f"[yellow]Could not update .gitignore: {exc}[/yellow]")

    return {}
