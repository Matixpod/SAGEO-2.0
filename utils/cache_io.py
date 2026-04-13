"""Read and write .seo-memory.json with version checking and atomic writes."""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.panel import Panel

from models import CACHE_VERSION, registry_from_json, registry_to_json

console = Console()


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------

def load_cache(cache_path: str) -> tuple[dict, str]:
    """Load and validate .seo-memory.json.

    Returns the raw cache dict and a status string:
      - "ok"              — cache loaded successfully
      - "missing"         — file does not exist
      - "corrupt"         — file exists but is not valid JSON
      - "version_mismatch"— cache_version differs from CACHE_VERSION

    On "corrupt" or "version_mismatch" the returned dict is {}.

    Args:
        cache_path: Absolute path to .seo-memory.json.

    Returns:
        Tuple of (cache_dict, status_string).
    """
    if not os.path.exists(cache_path):
        return {}, "missing"

    try:
        with open(cache_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (json.JSONDecodeError, OSError):
        console.print(
            Panel(
                "[yellow]Cache file is corrupt or unreadable — treating as first run.[/yellow]",
                title="[red]Cache Warning[/red]",
                border_style="red",
            )
        )
        return {}, "corrupt"

    if data.get("cache_version") != CACHE_VERSION:
        console.print(
            Panel(
                f"[yellow]Cache version mismatch "
                f"(found: {data.get('cache_version')!r}, expected: {CACHE_VERSION!r}).\n"
                "Invalidating entire cache — treating as first run.[/yellow]",
                title="[red]Cache Version Mismatch[/red]",
                border_style="red",
            )
        )
        return {}, "version_mismatch"

    return data, "ok"


def extract_registry_from_cache(cache_data: dict) -> dict:
    """Pull the global_registry out of cache data and convert types.

    Args:
        cache_data: Raw dict loaded by load_cache().

    Returns:
        In-memory global_registry with json_ld_types as set().
    """
    raw = cache_data.get("global_registry", {})
    return registry_from_json(raw) if raw else _empty_registry()


def _empty_registry() -> dict:
    """Return a fresh empty registry (avoids circular import with models)."""
    return {
        "json_ld_types": set(),
        "meta_tags": {},
        "canonical_urls": {},
        "h1_usage": [],
        "business_context": {},
    }


# ---------------------------------------------------------------------------
# Write
# ---------------------------------------------------------------------------

def write_cache_atomic(cache_path: str, data: dict) -> None:
    """Write cache data atomically using a tmp-file + rename pattern.

    Converts in-memory sets to lists before serialising.

    Args:
        cache_path: Absolute path to the target .seo-memory.json.
        data: Dict to serialise. Must include a top-level "global_registry" key.
    """
    serialisable = dict(data)
    if "global_registry" in serialisable:
        serialisable["global_registry"] = registry_to_json(
            serialisable["global_registry"]
        )
    serialisable["last_run"] = datetime.now(timezone.utc).isoformat()
    serialisable["cache_version"] = CACHE_VERSION

    dir_ = os.path.dirname(cache_path)
    with tempfile.NamedTemporaryFile(
        "w", dir=dir_, delete=False, suffix=".tmp", encoding="utf-8"
    ) as fh:
        json.dump(serialisable, fh, indent=2, default=list)
        tmp_path = fh.name

    os.replace(tmp_path, cache_path)


def ensure_gitignore(project_path: str, filename: str) -> None:
    """Append filename to .gitignore if not already listed.

    Args:
        project_path: Root of the analyzed project.
        filename: Filename or pattern to add (e.g. ".seo-memory.json").
    """
    gitignore_path = os.path.join(project_path, ".gitignore")

    if os.path.exists(gitignore_path):
        with open(gitignore_path, "r", encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        if filename in lines or f"/{filename}" in lines:
            return
        mode = "a"
    else:
        lines = []
        mode = "w"

    with open(gitignore_path, mode, encoding="utf-8") as fh:
        fh.write(f"\n{filename}\n")


def check_cache_age(cache_data: dict, max_age_days: int) -> bool:
    """Return True if the cache is older than max_age_days.

    Args:
        cache_data: Raw loaded cache dict.
        max_age_days: Maximum allowed age in days.

    Returns:
        True if the cache is stale (older than max_age_days), False otherwise.
    """
    last_run_str = cache_data.get("last_run")
    if not last_run_str:
        return False

    try:
        last_run = datetime.fromisoformat(last_run_str)
        if last_run.tzinfo is None:
            last_run = last_run.replace(tzinfo=timezone.utc)
        age = datetime.now(timezone.utc) - last_run
        return age.days > max_age_days
    except (ValueError, TypeError):
        return False
