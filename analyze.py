"""CLI entry point for the SEO/AEO/GEO Multi-Agent Analyzer."""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

from models import CACHE_FILENAME, make_empty_registry

console = Console()


def _parse_args() -> argparse.Namespace:
    """Parse CLI arguments.

    Returns:
        Parsed Namespace with project_path, force, refresh_context, dry_run.
    """
    parser = argparse.ArgumentParser(
        prog="analyze",
        description="SEO/AEO/GEO Multi-Agent Analyzer — analyzes a frontend web project.",
    )
    parser.add_argument(
        "project_path",
        help="Path to the frontend project directory to analyze.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Ignore cache — re-analyze all files.",
    )
    parser.add_argument(
        "--refresh-context",
        action="store_true",
        default=False,
        dest="refresh_context",
        help="Re-run the Business Context Agent even if context is cached.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        dest="dry_run",
        help="Show analysis plan and cost estimate — no API calls or file writes.",
    )
    parser.add_argument(
        "--api-key",
        help="Anthropic API key. If not provided, you will be prompted securely.",
    )
    return parser.parse_args()


def _validate_project_path(raw_path: str) -> str:
    """Resolve and validate the project path.

    Args:
        raw_path: Raw path string from CLI argument.

    Returns:
        Absolute resolved path string.

    Raises:
        SystemExit: If the path does not exist or is not a directory.
    """
    path = Path(raw_path).resolve()
    if not path.exists():
        console.print(f"[red]Error: Path does not exist: {path}[/red]")
        raise SystemExit(1)
    if not path.is_dir():
        console.print(f"[red]Error: Path is not a directory: {path}[/red]")
        raise SystemExit(1)
    return str(path)


def _check_api_key(api_key_arg: str | None) -> None:
    """Verify or prompt for the ANTHROPIC_API_KEY.

    Args:
        api_key_arg: API key provided via CLI argument, if any.

    Raises:
        SystemExit: If the key is not provided.
    """
    if api_key_arg:
        os.environ["ANTHROPIC_API_KEY"] = api_key_arg
        return

    # If not provided via arg, ask for it securely
    key = getpass.getpass("Enter your Anthropic API Key (input will be hidden): ").strip()
    if not key:
        console.print("[red]API key is required to proceed.[/red]")
        raise SystemExit(1)
    os.environ["ANTHROPIC_API_KEY"] = key


def _build_initial_state(
    project_path: str,
    force: bool,
    refresh_context: bool,
    dry_run: bool,
) -> dict:
    """Construct the initial AgentState for the LangGraph run.

    Args:
        project_path: Absolute path to the project directory.
        force: Whether to ignore cache and re-analyze everything.
        refresh_context: Whether to re-run Business Context Agent.
        dry_run: Whether to skip all LLM calls.

    Returns:
        Complete initial AgentState dict.
    """
    cache_path = os.path.join(project_path, CACHE_FILENAME)
    return {
        "project_path": project_path,
        "framework": "unknown",
        "cache_path": cache_path,
        "cache_data": {},
        "cache_version": "1.0",
        "business_context": {},
        "file_list": [],
        "files_to_analyze": [],
        "files_to_skip": [],
        "current_hashes": {},
        "file_analyses": {},
        "global_registry": make_empty_registry(),
        "report": "",
        "dry_run": dry_run,
        "force": force,
        "refresh_context": refresh_context,
    }


def main() -> None:
    """CLI entry point — parses arguments, validates inputs, runs the graph."""
    args = _parse_args()

    project_path = _validate_project_path(args.project_path)

    if not args.dry_run:
        _check_api_key(args.api_key)

    console.print(
        Panel(
            f"[bold]Project:[/bold] {project_path}\n"
            f"[bold]Force:[/bold] {args.force}\n"
            f"[bold]Refresh Context:[/bold] {args.refresh_context}\n"
            f"[bold]Dry Run:[/bold] {args.dry_run}",
            title="SEO/AEO/GEO Analyzer",
            border_style="blue",
        )
    )

    initial_state = _build_initial_state(
        project_path=project_path,
        force=args.force,
        refresh_context=args.refresh_context,
        dry_run=args.dry_run,
    )

    # Up-front framework detection + layout chain preview for the dry-run. This
    # runs on every invocation (cheap: pure filesystem checks) so both dry-run
    # and real runs surface the same diagnostic.
    from utils.file_discovery import (
        detect_framework,
        discover_files,
        find_layout_chain,
        is_page_file,
        make_relative,
    )

    framework = detect_framework(project_path)
    initial_state["framework"] = framework

    files = discover_files(project_path)
    page_files = [f for f in files if is_page_file(f)]
    layout_map_lines: list[str] = []
    for page in page_files[:10]:
        chain = find_layout_chain(page, project_path)
        rel_page = make_relative(page, project_path)
        rel_chain = [make_relative(l, project_path) for l in chain]
        if rel_chain:
            layout_map_lines.append(f"{rel_page} ← {' → '.join(rel_chain)}")
        else:
            layout_map_lines.append(f"{rel_page} ← (no layouts)")

    layout_map = "\n".join(layout_map_lines) if layout_map_lines else "(no page files detected)"
    console.print(
        Panel(
            f"[bold]Detected framework:[/bold] {framework}\n"
            f"[bold]Pages found:[/bold] {len(page_files)} "
            f"(showing first {min(len(page_files), 10)})\n\n"
            f"{layout_map}",
            title="Framework Detection",
            border_style="cyan",
        )
    )

    # Import graph here to avoid circular imports at module level
    from graph import graph

    try:
        # max_concurrency limits parallel file agents so we don't blow past
        # Anthropic rate limits (30k input tokens/min on lower tiers).
        final_state = graph.invoke(initial_state, config={"max_concurrency": 3})
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user.[/yellow]")
        raise SystemExit(0)

    if args.dry_run:
        console.print("[green]Dry run complete — no files written.[/green]")
        return

    report_path = os.path.join(project_path, "seo-report.md")
    if os.path.exists(report_path):
        console.print(
            Panel(
                f"[green]Analysis complete![/green]\n"
                f"Report: [bold]{report_path}[/bold]",
                title="Done",
                border_style="green",
            )
        )
    else:
        console.print("[yellow]Analysis complete, but report file was not written.[/yellow]")


if __name__ == "__main__":
    main()
