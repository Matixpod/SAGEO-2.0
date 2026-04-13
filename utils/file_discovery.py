"""Recursive file discovery with skip-directory and extension rules.

Also hosts framework detection helpers used by the File Agent to resolve
layout chains (Next.js App Router) and imported components.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from models import ANALYZE_EXTENSIONS, JS_EXTENSIONS, JSONLD_SIGNALS, SKIP_DIRS


def _contains_jsonld_signal(file_path: str) -> bool:
    """Return True if the file contains JSON-LD or schema.org references."""
    max_bytes = 524_288  # 512 KB
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as fh:
            content = fh.read(max_bytes)
        return any(signal in content for signal in JSONLD_SIGNALS)
    except OSError:
        return False


def _should_skip_dir(dir_name: str) -> bool:
    return dir_name in SKIP_DIRS


def discover_files(project_path: str) -> list[str]:
    """Recursively discover all relevant frontend files under project_path."""
    root = Path(project_path).resolve()
    found: list[str] = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not _should_skip_dir(d)]
        for filename in filenames:
            file_path = os.path.join(dirpath, filename)
            suffix = Path(filename).suffix.lower()
            if suffix in ANALYZE_EXTENSIONS:
                found.append(file_path)
            elif suffix in JS_EXTENSIONS and _contains_jsonld_signal(file_path):
                found.append(file_path)

    return sorted(found)


def make_relative(file_path: str, project_path: str) -> str:
    """Convert an absolute file path to a path relative to project_path."""
    return os.path.relpath(file_path, project_path).replace(os.sep, "/")


# ---------------------------------------------------------------------------
# Framework detection
# ---------------------------------------------------------------------------

def detect_framework(project_root: str) -> str:
    """Detect the frontend framework from directory structure.

    Returns one of: "nextjs-app", "nextjs-pages", "astro", "unknown".
    """
    root = Path(project_root)
    candidates = [
        ("nextjs-app", root / "src" / "app"),
        ("nextjs-app", root / "app"),
        ("nextjs-pages", root / "src" / "pages"),
        ("nextjs-pages", root / "pages"),
        ("astro", root / "src" / "layouts"),
    ]
    for name, path in candidates:
        if path.is_dir():
            # For nextjs-pages only if a package.json mentions next (avoid false positive on /pages dir).
            if name == "nextjs-pages":
                pkg = root / "package.json"
                if not pkg.is_file():
                    continue
                try:
                    if "next" not in pkg.read_text(encoding="utf-8", errors="ignore"):
                        continue
                except OSError:
                    continue
            return name
    return "unknown"


def _app_router_root(project_root: str) -> Path | None:
    """Return the Next.js App Router root directory if present."""
    root = Path(project_root)
    for candidate in (root / "src" / "app", root / "app"):
        if candidate.is_dir():
            return candidate
    return None


def is_page_file(file_path: str) -> bool:
    """Return True if this file is a Next.js page entry point."""
    name = Path(file_path).name.lower()
    return name in {"page.tsx", "page.jsx", "page.ts", "page.js"}


def is_layout_file(file_path: str) -> bool:
    """Return True if this file is a Next.js layout entry point."""
    name = Path(file_path).name.lower()
    return name in {"layout.tsx", "layout.jsx", "layout.ts", "layout.js"}


def find_layout_chain(file_path: str, project_root: str) -> list[str]:
    """Return ordered list of layout files wrapping file_path.

    Walks from src/app (or app) down toward the target file, collecting any
    layout.{tsx,jsx,ts,js} encountered. Returned paths are absolute and ordered
    root-most first.

    Args:
        file_path: Absolute path to the page or route file.
        project_root: Absolute project root.

    Returns:
        Ordered list of absolute layout file paths. Empty if not an App Router
        project or no layouts exist.
    """
    app_root = _app_router_root(project_root)
    if app_root is None:
        return []

    target = Path(file_path).resolve()
    try:
        target.relative_to(app_root)
    except ValueError:
        return []

    chain: list[str] = []
    current = app_root
    # Collect layout at app_root first
    for ext in (".tsx", ".jsx", ".ts", ".js"):
        candidate = current / f"layout{ext}"
        if candidate.is_file():
            chain.append(str(candidate))
            break

    # Walk segments down to the file's directory
    rel_parts = target.relative_to(app_root).parts[:-1]  # exclude filename
    for part in rel_parts:
        current = current / part
        for ext in (".tsx", ".jsx", ".ts", ".js"):
            candidate = current / f"layout{ext}"
            if candidate.is_file():
                chain.append(str(candidate))
                break

    return chain


# ---------------------------------------------------------------------------
# Import resolution and component traversal
# ---------------------------------------------------------------------------

_IMPORT_RE = re.compile(
    r"""import\s+
        (?:
            (?P<default>\w+)\s*(?:,\s*\{[^}]*\})?         # default (optionally with named)
          | \*\s+as\s+\w+                                  # namespace
          | \{(?P<named>[^}]+)\}                           # named-only
          | (?P<bare_default>\w+)                          # default alone
        )?
        \s*(?:from\s*)?['"](?P<src>[^'"]+)['"]\s*;?""",
    re.VERBOSE,
)

_EXTENSIONS = (".tsx", ".jsx", ".ts", ".js", ".vue", ".astro")


def _load_tsconfig_alias(project_root: str) -> dict[str, str]:
    """Return a minimal aliases map. Supports @/ → src/ (the most common setup).

    Full tsconfig.paths parsing is out of scope; we handle the ubiquitous @/ alias.
    """
    root = Path(project_root)
    if (root / "src").is_dir():
        return {"@/": str(root / "src") + os.sep}
    return {}


def _resolve_import_path(
    source: str,
    from_file: str,
    project_root: str,
    aliases: dict[str, str],
) -> str | None:
    """Resolve an import specifier to an absolute file path, if local."""
    # Skip third-party packages
    if not (source.startswith(".") or source.startswith("/") or source.startswith("@/")):
        return None

    # Alias handling
    base: Path
    if source.startswith("@/"):
        alias_root = aliases.get("@/")
        if not alias_root:
            return None
        base = Path(alias_root) / source[2:]
    elif source.startswith("/"):
        base = Path(project_root) / source.lstrip("/")
    else:
        base = Path(from_file).parent / source

    base = base.resolve()

    # Direct extension match
    if base.is_file():
        return str(base)
    for ext in _EXTENSIONS:
        candidate = Path(str(base) + ext)
        if candidate.is_file():
            return str(candidate)
    # Index file
    if base.is_dir():
        for ext in _EXTENSIONS:
            candidate = base / f"index{ext}"
            if candidate.is_file():
                return str(candidate)
    return None


def find_imported_components(
    file_path: str,
    project_root: str,
    depth: int = 1,
) -> dict[str, str]:
    """Return {component_name: resolved_abs_path} for local imports in file_path.

    Only follows local imports (relative or `@/`-aliased). Third-party packages
    are ignored. Depth is bounded — depth=1 reads only the direct imports of
    file_path.

    Args:
        file_path: Absolute path to the file whose imports should be resolved.
        project_root: Absolute project root.
        depth: Recursion depth. 1 means "only this file's direct imports".

    Returns:
        Dict mapping the last path segment (component name) to its abs path.
    """
    if depth < 1:
        return {}

    try:
        content = Path(file_path).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return {}

    aliases = _load_tsconfig_alias(project_root)
    resolved: dict[str, str] = {}

    for match in _IMPORT_RE.finditer(content):
        src = match.group("src")
        if not src:
            continue
        path = _resolve_import_path(src, file_path, project_root, aliases)
        if not path:
            continue
        name = Path(path).stem
        resolved[name] = path

    return resolved
