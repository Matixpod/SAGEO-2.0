"""File Agent — per-file SEO/AEO/GEO analysis via claude-sonnet-4-6.

Builds structural context (layout chain, imported components) before the LLM
call so the agent can reason about Next.js App Router inheritance rules rather
than treating each file in isolation.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import anthropic
from rich.console import Console

from models import (
    AgentState,
    FILE_AGENT_MODEL,
    FILE_AGENT_MAX_TOKENS,
    extract_analysis,
    registry_to_json,
)
from utils.file_discovery import (
    detect_framework,
    find_imported_components,
    find_layout_chain,
    is_layout_file,
    is_page_file,
    make_relative,
)
from utils.framework_parsing import (
    extract_h1_from_content,
    extract_layout_context,
    find_h1_in_components,
    schema_present_in_registry,
)

console = Console()

_CHECKLIST_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "CHECKLIST.md")


def _load_checklist() -> str:
    try:
        with open(_CHECKLIST_PATH, "r", encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return "(CHECKLIST.md not found — proceed with general SEO/AEO/GEO best practices)"


def _build_system_prompt(
    business_context: dict,
    global_registry: dict,
    checklist: str,
    framework: str,
) -> str:
    bc_json = json.dumps(business_context, indent=2, ensure_ascii=False)
    registry_json = json.dumps(registry_to_json(global_registry), indent=2, ensure_ascii=False)

    framework_section = _framework_awareness_section(framework)

    return f"""You are an expert SEO/AEO/GEO analyst. You are analyzing a single file from a larger
frontend web project.

BUSINESS CONTEXT:
{bc_json}

GLOBAL REGISTRY (what already exists project-wide — do not recommend adding these):
{registry_json}

{framework_section}

SCHEMA TYPE VERIFICATION RULE:
Before recommending the addition of any JSON-LD schema type, you MUST confirm it is
not already present in global_registry["json_ld_types"] OR in the FILE CONTEXT block
below (which lists schemas discovered in parent layouts). If it is already there,
do NOT recommend adding it — instead, recommend improving the existing implementation
if gaps exist.

IMPORTANT: Schema sub-types count as their parent type.
"HVACBusiness" satisfies "LocalBusiness". "Attorney" satisfies "Organization".
"BlogPosting" satisfies "Article". Do not recommend adding LocalBusiness if
HVACBusiness already exists anywhere in the project.

YOUR TASK:
Analyze the file content provided and identify SEO, AEO, and GEO issues.
Use the following checklist:

{checklist}

CRITICAL RULES:
- Do NOT recommend adding a JSON-LD schema type that already exists in global_registry
  OR in the FILE CONTEXT (layout chain) block of the user message
- Do NOT recommend adding a meta tag that is already owned by another file in
  global_registry["meta_tags"] OR defined in a parent layout.tsx
- Do NOT report a page as "missing metadata" if its parent layout exports metadata —
  the FILE CONTEXT block will tell you
- If the FILE CONTEXT block reports an H1 in a child component, treat H1 as present
- Every recommendation's "reason" field MUST reference BusinessContext or global_registry
- Generic advice is not acceptable — be specific to this business and this file

RESPONSE FORMAT:
Respond ONLY with a JSON object inside <analysis> tags. No explanation outside the tags.

<analysis>
{{
  "seo_issues": [{{"type": "...", "severity": "high|medium|low", "description": "..."}}],
  "aeo_issues": [...],
  "geo_issues": [...],
  "json_ld_types_found": ["WebSite", "FAQPage"],
  "meta_tags_found": {{"og:title": true, "description": true}},
  "h1_found": "The exact H1 text or null",
  "canonical_url_found": "https://... or null",
  "recommendations": [
    {{
      "priority": "high|medium|low",
      "category": "SEO|AEO|GEO",
      "change": "Specific actionable change description",
      "reason": "Why — must reference BusinessContext or global_registry",
      "example": "Concrete before/after or code snippet"
    }}
  ]
}}
</analysis>"""


def _framework_awareness_section(framework: str) -> str:
    if framework == "nextjs-app":
        return """FRAMEWORK AWARENESS — NEXT.JS APP ROUTER RULES:
This project uses Next.js App Router (src/app/ directory structure):

1. METADATA INHERITANCE: metadata defined in layout.tsx applies to ALL child pages.
   Never report a page as "missing metadata" if its parent layout.tsx defines it.
   Always check the layout chain (in the FILE CONTEXT block) before making any
   metadata claim.

2. JSON-LD IN LAYOUT: JSON-LD schemas in layout.tsx apply site-wide.
   If layout.tsx defines Organization, WebSite, or FAQPage — these are NOT missing
   from the project. Do NOT recommend adding them to page files.
   Doing so would create duplicate conflicting entities — this actively harms SEO.

3. COMPONENT-RENDERED CONTENT: H1, H2, nav, and other semantic elements are often
   rendered by imported components, not directly in page.tsx. The FILE CONTEXT
   block will list any H1 discovered in imported components — treat that as the
   page's H1 and do NOT report it missing.

4. ROUTE SEGMENTS: Each directory in src/app/ is a route segment. layout.tsx in a
   subdirectory (e.g., src/app/blog/layout.tsx) wraps only that segment's pages,
   while src/app/layout.tsx is the root layout wrapping everything."""
    if framework == "nextjs-pages":
        return """FRAMEWORK AWARENESS — NEXT.JS PAGES ROUTER RULES:
This project uses Next.js Pages Router (src/pages/ or pages/):
- _app.tsx and _document.tsx are the global wrappers.
- Each page is standalone — metadata is defined per page via next/head or
  getStaticProps. Do not assume inheritance between page files."""
    if framework == "astro":
        return """FRAMEWORK AWARENESS — ASTRO RULES:
This project uses Astro. Check src/layouts/ for base layouts whose frontmatter
metadata applies to all pages using that layout. The FILE CONTEXT block surfaces
relevant layouts."""
    return """FRAMEWORK AWARENESS — GENERIC:
Framework could not be auto-detected. Apply the general rule: before reporting
an element as missing, verify against global_registry and parent wrapper files
(where the FILE CONTEXT block will surface them)."""


def _read_file_content(file_path: str, max_bytes: int = 131_072) -> str:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as fh:
        content = fh.read(max_bytes)
    if os.path.getsize(file_path) > max_bytes:
        content += "\n\n[NOTE: File truncated at 128 KB for analysis]"
    return content


def _build_file_context_block(
    file_path: str,
    project_path: str,
    framework: str,
    file_content: str,
) -> dict:
    """Pre-compute structural context for this file.

    Returns a dict with:
        is_page, is_layout, layout_chain (list of relpaths),
        inherited_metadata_fields (set → list),
        inherited_json_ld_types (set → list),
        h1_in_components (dict | None),
        aliases,
    """
    context = {
        "framework": framework,
        "is_page": is_page_file(file_path),
        "is_layout": is_layout_file(file_path),
        "layout_chain": [],
        "inherited_metadata_fields": [],
        "inherited_json_ld_types": [],
        "h1_in_components": None,
        "own_h1_text": extract_h1_from_content(file_content),
    }

    if framework != "nextjs-app":
        return context

    chain = find_layout_chain(file_path, project_path)
    # If this file is itself a layout, exclude itself from "inherited" set
    chain = [p for p in chain if os.path.abspath(p) != os.path.abspath(file_path)]
    context["layout_chain"] = [make_relative(p, project_path) for p in chain]

    meta_fields: set[str] = set()
    jsonld_types: set[str] = set()
    for layout_path in chain:
        lc = extract_layout_context(layout_path)
        if lc["has_metadata_export"]:
            meta_fields.update(lc["metadata_fields"] or ["<metadata>"])
        jsonld_types.update(lc["json_ld_types"])

    context["inherited_metadata_fields"] = sorted(meta_fields)
    context["inherited_json_ld_types"] = sorted(jsonld_types)

    if context["is_page"] and not context["own_h1_text"]:
        components = find_imported_components(file_path, project_path, depth=1)
        if components:
            found = find_h1_in_components(components)
            if found["h1_text"]:
                context["h1_in_components"] = {
                    "h1_text": found["h1_text"],
                    "component_name": found["component_name"],
                    "component_file": make_relative(found["component_file"], project_path),
                }

    return context


def _render_file_context_for_prompt(context: dict) -> str:
    lines = ["FILE CONTEXT (auto-extracted before LLM analysis):"]
    lines.append(f"- framework: {context['framework']}")
    lines.append(f"- is_page: {context['is_page']}")
    lines.append(f"- is_layout: {context['is_layout']}")

    if context["layout_chain"]:
        lines.append("- layout_chain (ordered root→nearest):")
        for path in context["layout_chain"]:
            lines.append(f"    - {path}")
        if context["inherited_metadata_fields"]:
            lines.append(
                "- inherited_metadata_fields (already defined by parent layouts — "
                "do NOT report missing): "
                + ", ".join(context["inherited_metadata_fields"])
            )
        else:
            lines.append("- inherited_metadata_fields: (none)")
        if context["inherited_json_ld_types"]:
            lines.append(
                "- inherited_json_ld_types (already present site-wide via layout — "
                "do NOT recommend adding): "
                + ", ".join(context["inherited_json_ld_types"])
            )
        else:
            lines.append("- inherited_json_ld_types: (none)")

    if context["own_h1_text"]:
        lines.append(f"- own_h1_text: {context['own_h1_text']!r}")
    elif context["h1_in_components"]:
        h1c = context["h1_in_components"]
        lines.append(
            f"- h1_in_child_component: {h1c['h1_text']!r} "
            f"(rendered by {h1c['component_name']} at {h1c['component_file']}) — "
            "treat H1 as PRESENT, do NOT report missing"
        )
    else:
        lines.append("- own_h1_text: null, h1_in_child_component: null")

    return "\n".join(lines)


def _update_registry_from_analysis(registry: dict, analysis: dict, rel_path: str) -> dict:
    for schema_type in analysis.get("json_ld_types_found", []):
        registry["json_ld_types"].add(schema_type)
    for tag in (analysis.get("meta_tags_found") or {}):
        if tag not in registry["meta_tags"]:
            registry["meta_tags"][tag] = rel_path
    canonical = analysis.get("canonical_url_found")
    if canonical:
        registry["canonical_urls"][canonical] = rel_path
    h1 = analysis.get("h1_found")
    if h1:
        registry["h1_usage"].append({"file": rel_path, "h1_text": h1})
    return registry


def _filter_false_positive_recommendations(
    analysis: dict,
    context: dict,
    global_registry: dict,
) -> tuple[dict, list[str]]:
    """Drop recommendations that contradict auto-extracted context.

    Returns (filtered_analysis, list_of_removal_reasons).
    """
    removed: list[str] = []
    clean_recs: list[dict] = []

    registry_types = set(global_registry.get("json_ld_types") or set())
    inherited_types = set(context.get("inherited_json_ld_types") or [])
    inherited_meta = set(context.get("inherited_metadata_fields") or [])
    h1_in_component = context.get("h1_in_components") is not None
    own_h1 = context.get("own_h1_text")

    for rec in analysis.get("recommendations", []):
        change = (rec.get("change") or "").lower()
        category = (rec.get("category") or "").upper()

        # 1. Filter JSON-LD schema recs that are already present
        if "schema" in change or "json-ld" in change or "json ld" in change:
            matched = None
            for stype in list(registry_types) + list(inherited_types):
                if stype.lower() in change:
                    matched = stype
                    break
            if matched is None:
                # Also honour sub-type parents mentioned in rec text
                for probe in ("localbusiness", "organization", "website", "faqpage", "person", "article"):
                    if probe in change and schema_present_in_registry(
                        probe.capitalize() if probe != "faqpage" else "FAQPage",
                        registry_types | inherited_types,
                    ):
                        matched = probe
                        break
            if matched:
                removed.append(
                    f"{category} recommendation dropped — schema '{matched}' already "
                    f"present in registry/layout chain: {rec.get('change', '')!r}"
                )
                continue

        # 2. Filter metadata recs for page files whose layout already defines it
        if context.get("is_page") and ("metadata" in change or "meta tag" in change
                                         or "meta description" in change
                                         or "title tag" in change
                                         or "og:" in change):
            if inherited_meta:
                removed.append(
                    f"{category} recommendation dropped — metadata is inherited from "
                    f"parent layout: {rec.get('change', '')!r}"
                )
                continue

        # 3. Filter "missing H1" recs when a child component has one
        if ("h1" in change and ("missing" in change or "add" in change or "no h1" in change)) and (
            h1_in_component or own_h1
        ):
            removed.append(
                f"{category} recommendation dropped — H1 is present (in-file or child "
                f"component): {rec.get('change', '')!r}"
            )
            continue

        clean_recs.append(rec)

    analysis["recommendations"] = clean_recs

    # If agent claimed H1 missing but we found one via component traversal, correct it
    if not analysis.get("h1_found") and h1_in_component:
        analysis["h1_found"] = context["h1_in_components"]["h1_text"]

    return analysis, removed


def run_file_agent(state: dict) -> dict:
    """File Agent node — analyzes one file for SEO/AEO/GEO issues."""
    file_path: str = state["file_path"]
    project_path: str = state["project_path"]
    business_context: dict = state.get("business_context", {})
    global_registry: dict = state.get("global_registry", {})
    cache_data: dict = state.get("cache_data", {})

    rel_path = make_relative(file_path, project_path)
    checklist = _load_checklist()
    framework = detect_framework(project_path)

    console.print(f"[blue]Analyzing:[/blue] {rel_path}")

    try:
        content = _read_file_content(file_path)
    except OSError as exc:
        console.print(f"[red]Cannot read {rel_path}: {exc}[/red]")
        return {}

    file_context = _build_file_context_block(file_path, project_path, framework, content)
    context_block = _render_file_context_for_prompt(file_context)

    system_prompt = _build_system_prompt(business_context, global_registry, checklist, framework)
    user_prompt = (
        f"File: {rel_path}\n\n"
        f"{context_block}\n\n"
        f"Content:\n```\n{content}\n```"
    )

    client = anthropic.Anthropic()
    analysis_raw: dict | None = None

    attempts = 0
    max_attempts = 2
    while attempts < max_attempts:
        try:
            response = client.messages.create(
                model=FILE_AGENT_MODEL,
                max_tokens=FILE_AGENT_MAX_TOKENS,
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )
            analysis_raw = extract_analysis(response.content[0].text)
            break
        except anthropic.RateLimitError as exc:
            console.print(f"[yellow]Rate limit exceeded for {rel_path}. Pausing for 60s to reset...[/yellow]")
            time.sleep(60)
        except anthropic.APIError as exc:
            attempts += 1
            console.print(f"[red]API error for {rel_path} (attempt {attempts}): {exc}[/red]")
            if attempts < max_attempts:
                time.sleep(5)
        except (ValueError, Exception) as exc:
            attempts += 1
            console.print(f"[red]Parse error for {rel_path} (attempt {attempts}): {exc}[/red]")
            if attempts < max_attempts:
                time.sleep(5)

    if analysis_raw is None:
        console.print(f"[yellow]Using previous cached result for {rel_path} (analysis failed).[/yellow]")
        cached_analyses = cache_data.get("file_analyses", {})
        if rel_path in cached_analyses:
            fallback = dict(cached_analyses[rel_path])
            fallback["from_cache"] = True
            return {"file_analyses": {rel_path: fallback}}
        return {}

    # Post-processing: strip recommendations that contradict structural context
    analysis_raw, removed = _filter_false_positive_recommendations(
        analysis_raw, file_context, global_registry
    )
    if removed:
        console.print(
            f"[yellow]Filtered {len(removed)} false-positive recommendation(s) "
            f"for {rel_path}[/yellow]"
        )

    from utils.hasher import md5_file
    try:
        file_hash = md5_file(file_path)
    except OSError:
        file_hash = ""

    file_analysis = {
        "file_path": rel_path,
        "file_hash": file_hash,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "from_cache": False,
        "seo_issues": analysis_raw.get("seo_issues", []),
        "aeo_issues": analysis_raw.get("aeo_issues", []),
        "geo_issues": analysis_raw.get("geo_issues", []),
        "recommendations": analysis_raw.get("recommendations", []),
        "json_ld_types_found": analysis_raw.get("json_ld_types_found", []),
        "meta_tags_found": analysis_raw.get("meta_tags_found", {}),
        "h1_found": analysis_raw.get("h1_found"),
        "canonical_url_found": analysis_raw.get("canonical_url_found"),
        "removed_recommendations": removed,
        "layout_chain": file_context["layout_chain"],
        "inherited_metadata_fields": file_context["inherited_metadata_fields"],
        "inherited_json_ld_types": file_context["inherited_json_ld_types"],
        "h1_in_components": file_context["h1_in_components"],
    }

    delta_registry = _update_registry_from_analysis(
        {
            "json_ld_types": set(),
            "meta_tags": {},
            "canonical_urls": {},
            "h1_usage": [],
            "business_context": {},
        },
        analysis_raw,
        rel_path,
    )

    console.print(
        f"[green]Done:[/green] {rel_path} — "
        f"{len(file_analysis['recommendations'])} recommendation(s), "
        f"{len(removed)} filtered"
    )

    return {
        "file_analyses": {rel_path: file_analysis},
        "global_registry": delta_registry,
    }
