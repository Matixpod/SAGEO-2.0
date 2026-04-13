"""Lightweight extractors for Next.js/TSX file contents.

These run without a real JS parser — they're regex-based heuristics used to
give File Agents structural context (layout metadata, JSON-LD schemas, H1 text
in child components) before the LLM call. Deliberately conservative: prefer
under-detection over hallucinated matches.
"""

from __future__ import annotations

import re
from pathlib import Path

_METADATA_EXPORT_RE = re.compile(
    r"export\s+(?:const|let|var|async\s+function|function)\s+(?:generateMetadata|metadata)\b",
)
_METADATA_FIELD_RE = re.compile(r"(?<![A-Za-z_])([a-zA-Z_][\w]*)\s*:")
_JSONLD_TYPE_RE = re.compile(r'"@type"\s*:\s*"([^"]+)"')
_JSONLD_SCRIPT_RE = re.compile(
    r"application/ld\+json|schema\.org",
    re.IGNORECASE,
)
_H1_RE = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.IGNORECASE | re.DOTALL)
_H2_RE = re.compile(r"<h2\b[^>]*>(.*?)</h2>", re.IGNORECASE | re.DOTALL)

# Sub-type → canonical parent type mapping for schema equivalence.
# Incomplete on purpose — covers the common local-business sub-types.
SCHEMA_PARENT_MAP = {
    "HVACBusiness": "LocalBusiness",
    "Plumber": "LocalBusiness",
    "Electrician": "LocalBusiness",
    "Attorney": "LocalBusiness",
    "Dentist": "LocalBusiness",
    "MedicalBusiness": "LocalBusiness",
    "AutomotiveBusiness": "LocalBusiness",
    "ProfessionalService": "LocalBusiness",
    "Restaurant": "LocalBusiness",
    "Store": "LocalBusiness",
    "NewsArticle": "Article",
    "BlogPosting": "Article",
    "TechArticle": "Article",
}


def _safe_read(path: str, max_bytes: int = 131_072) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return fh.read(max_bytes)
    except OSError:
        return ""


def extract_layout_context(layout_path: str) -> dict:
    """Extract metadata export presence and JSON-LD @type values from a layout file.

    Returns:
        {
          "file": abs_path,
          "has_metadata_export": bool,
          "metadata_fields": list[str],     # best-effort field names
          "json_ld_types": list[str],       # @type values found
          "has_json_ld": bool,
        }
    """
    content = _safe_read(layout_path)
    has_metadata = bool(_METADATA_EXPORT_RE.search(content))

    metadata_fields: list[str] = []
    if has_metadata:
        # Look only in the metadata block — naive slice from the export keyword onward
        m = _METADATA_EXPORT_RE.search(content)
        if m:
            tail = content[m.end(): m.end() + 4000]
            # Grab property names from the nearest object literal
            brace_start = tail.find("{")
            if brace_start != -1:
                depth = 0
                end = brace_start
                for i, ch in enumerate(tail[brace_start:], start=brace_start):
                    if ch == "{":
                        depth += 1
                    elif ch == "}":
                        depth -= 1
                        if depth == 0:
                            end = i + 1
                            break
                block = tail[brace_start:end]
                metadata_fields = sorted(set(_METADATA_FIELD_RE.findall(block)))

    json_ld_types: list[str] = []
    has_json_ld = bool(_JSONLD_SCRIPT_RE.search(content))
    if has_json_ld:
        json_ld_types = sorted(set(_JSONLD_TYPE_RE.findall(content)))

    return {
        "file": layout_path,
        "has_metadata_export": has_metadata,
        "metadata_fields": metadata_fields,
        "json_ld_types": json_ld_types,
        "has_json_ld": has_json_ld,
    }


def extract_h1_from_content(content: str) -> str | None:
    """Return the first H1 text (whitespace-collapsed) or None."""
    m = _H1_RE.search(content)
    if not m:
        return None
    text = re.sub(r"<[^>]+>", " ", m.group(1))
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def find_h1_in_components(components: dict[str, str]) -> dict:
    """Search imported component files for an H1 element.

    Args:
        components: {component_name: abs_path} from find_imported_components.

    Returns:
        {
          "h1_text": str | None,
          "component_name": str | None,
          "component_file": str | None,
        }
    """
    for name, path in components.items():
        content = _safe_read(path)
        if not content:
            continue
        h1 = extract_h1_from_content(content)
        if h1:
            return {"h1_text": h1, "component_name": name, "component_file": path}
    return {"h1_text": None, "component_name": None, "component_file": None}


def normalise_schema_type(schema_type: str) -> set[str]:
    """Expand a schema @type to the set {self, canonical_parent_if_any}.

    Used to check "does HVACBusiness satisfy LocalBusiness?" — returns
    {"HVACBusiness", "LocalBusiness"} so callers can test membership.
    """
    out = {schema_type}
    parent = SCHEMA_PARENT_MAP.get(schema_type)
    if parent:
        out.add(parent)
    return out


def schema_present_in_registry(schema_type: str, registry_types: set[str]) -> bool:
    """Return True if schema_type (or any of its canonical parents) is in registry.

    Also treats a registry entry like 'HVACBusiness' as satisfying a query for
    'LocalBusiness' — so a page asking "is LocalBusiness present?" returns True.
    """
    if schema_type in registry_types:
        return True
    # Registry has a sub-type that satisfies the requested parent type
    for present in registry_types:
        if SCHEMA_PARENT_MAP.get(present) == schema_type:
            return True
    # Requested type has a parent that is present
    parent = SCHEMA_PARENT_MAP.get(schema_type)
    if parent and parent in registry_types:
        return True
    return False
