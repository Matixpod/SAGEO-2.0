"""Business Context Agent — auto-scans homepage, synthesizes context, CLI confirmation."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import anthropic
from bs4 import BeautifulSoup
from rich.console import Console
from rich.panel import Panel

from models import (
    AgentState,
    BusinessContext,
    FILE_AGENT_MODEL,
    FILE_AGENT_MAX_TOKENS,
)

console = Console()

_CANDIDATE_FILENAMES = (
    "index.html",
    "index.jsx",
    "index.tsx",
    "index.astro",
    "page.tsx",
    "page.jsx",
    "layout.html",
    "layout.tsx",
    "layout.jsx",
    "layout.astro",
    "about.html",
    "about.tsx",
    "contact.html",
    "contact.tsx",
)

_MIN_SIGNALS = 3  # if fewer signals found, ask user targeted questions

_SYSTEM_PROMPT = """You are an expert business analyst specializing in digital marketing and SEO.
Your task is to synthesize business context from fragments of a website's source code.

Analyze the provided content carefully and extract:
- Industry / niche
- Product or service offered
- Target audience
- Unique selling proposition (USP)
- Location (city/country or "global")
- Tone of voice (formal / casual / technical / friendly)
- Keywords already present on the site
- Primary conversion goal

Respond ONLY with a valid JSON object matching this exact schema — no explanation:
{
  "industry": "...",
  "product_or_service": "...",
  "target_audience": "...",
  "usp": "...",
  "location": "...",
  "tone": "formal|casual|technical|friendly",
  "existing_keywords": ["keyword1", "keyword2"],
  "conversion_goal": "...",
  "confirmed_by_user": false
}
"""


def _find_candidate_files(project_path: str) -> list[str]:
    """Locate homepage/about/layout files for context scanning.

    Args:
        project_path: Root project directory.

    Returns:
        List of absolute paths to candidate files (up to 5 most relevant).
    """
    candidates: list[str] = []

    for dirpath, dirnames, filenames in os.walk(project_path):
        # Prune irrelevant dirs early
        dirnames[:] = [
            d for d in dirnames
            if d not in {"node_modules", ".git", "dist", ".next", "out", "build", ".cache"}
        ]
        for fname in filenames:
            if fname.lower() in _CANDIDATE_FILENAMES:
                candidates.append(os.path.join(dirpath, fname))

    # Prioritise shallower paths (closer to root = more likely homepage)
    candidates.sort(key=lambda p: p.count(os.sep))
    return candidates[:5]


def _extract_text_signals(file_path: str) -> dict:
    """Parse a frontend file and extract SEO-relevant text signals.

    Args:
        file_path: Absolute path to an HTML/JSX/TSX/Astro file.

    Returns:
        Dict with keys: title, description, h1_h3, json_ld, og_tags.
    """
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as fh:
            raw = fh.read()
    except OSError:
        return {}

    soup = BeautifulSoup(raw, "html.parser")
    signals: dict = {}

    tag = soup.find("title")
    if tag:
        signals["title"] = tag.get_text(strip=True)

    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc:
        signals["description"] = meta_desc.get("content", "")

    headings = []
    for level in ("h1", "h2", "h3"):
        for h in soup.find_all(level):
            text = h.get_text(strip=True)
            if text:
                headings.append(f"<{level}>{text}</{level}>")
    if headings:
        signals["headings"] = headings[:10]

    scripts = soup.find_all("script", attrs={"type": "application/ld+json"})
    if scripts:
        signals["json_ld"] = [s.get_text(strip=True)[:500] for s in scripts]

    og_tags = {}
    for meta in soup.find_all("meta"):
        prop = meta.get("property", "") or meta.get("name", "")
        if prop.startswith("og:") or prop.startswith("twitter:"):
            og_tags[prop] = meta.get("content", "")
    if og_tags:
        signals["og_tags"] = og_tags

    return signals


def _count_signals(signals_list: list[dict]) -> int:
    """Count meaningful signals across all scanned files.

    Args:
        signals_list: List of signal dicts from _extract_text_signals.

    Returns:
        Total count of non-empty signal values.
    """
    count = 0
    for signals in signals_list:
        count += len([v for v in signals.values() if v])
    return count


def _ask_targeted_questions() -> dict:
    """Prompt the user for business context when auto-scan finds too little.

    Returns:
        Dict with user-supplied answers merged into the context.
    """
    console.print(
        Panel(
            "[yellow]Auto-scan found very little content. "
            "Please answer a few questions to build the business context.[/yellow]",
            title="Business Context — Manual Input Required",
            border_style="yellow",
        )
    )

    def ask(prompt: str) -> str:
        return input(f"  {prompt}: ").strip()

    return {
        "industry": ask("What industry/niche is this site in?"),
        "product_or_service": ask("What product or service does this site offer?"),
        "target_audience": ask("Who is the target audience?"),
        "usp": ask("What is the unique selling proposition (USP)?"),
        "location": ask("Location (city/country or 'global')?"),
        "tone": ask("Tone of voice (formal/casual/technical/friendly)?"),
        "existing_keywords": ask("Key search terms (comma-separated)?").split(","),
        "conversion_goal": ask("Primary conversion goal (e.g. 'contact form', 'purchase')?"),
        "confirmed_by_user": False,
    }


def _call_context_llm(signals_summary: str, client: anthropic.Anthropic) -> dict:
    """Call the LLM to synthesize BusinessContext from scanned signals.

    Retries once after 5 s on API error.

    Args:
        signals_summary: JSON string of all extracted signals.
        client: Anthropic client instance.

    Returns:
        Parsed BusinessContext dict (confirmed_by_user=False).

    Raises:
        RuntimeError: If both attempts fail.
    """
    user_prompt = (
        "Here are content fragments extracted from a website. "
        "Synthesize the BusinessContext JSON:\n\n"
        f"{signals_summary}"
    )

    attempts = 0
    max_attempts = 2
    while attempts < max_attempts:
        try:
            response = client.messages.create(
                model=FILE_AGENT_MODEL,
                max_tokens=FILE_AGENT_MAX_TOKENS,
                system=_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            text = response.content[0].text.strip()
            # Strip markdown code fences if present
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text.strip())
        except anthropic.RateLimitError as exc:
            console.print(f"[yellow]Rate limit exceeded for Business Context. Pausing for 60s to reset...[/yellow]")
            time.sleep(60)
        except anthropic.APIError as exc:
            attempts += 1
            console.print(f"[red]Business context LLM error (attempt {attempts}): {exc}[/red]")
            if attempts < max_attempts:
                time.sleep(5)
        except json.JSONDecodeError as exc:
            attempts += 1
            console.print(f"[red]Failed to parse LLM business context response: {exc}[/red]")
            if attempts < max_attempts:
                time.sleep(5)

    raise RuntimeError("Business Context Agent: LLM call failed after retry.")


def _confirm_with_user(context: dict) -> dict:
    """Show the synthesised context to the user and allow corrections.

    Args:
        context: Draft BusinessContext dict.

    Returns:
        BusinessContext dict with confirmed_by_user=True.
    """
    lines = [
        f"  Industry:         {context.get('industry')}",
        f"  Product/Service:  {context.get('product_or_service')}",
        f"  Target Audience:  {context.get('target_audience')}",
        f"  USP:              {context.get('usp')}",
        f"  Location:         {context.get('location')}",
        f"  Tone:             {context.get('tone')}",
        f"  Keywords:         {', '.join(context.get('existing_keywords') or [])}",
        f"  Conversion Goal:  {context.get('conversion_goal')}",
    ]
    console.print(
        Panel("\n".join(lines), title="Business Context — Please Confirm", border_style="blue")
    )

    answer = input("  Accept? Press Enter to confirm, or type corrections: ").strip()
    if answer:
        console.print("[yellow]Applying your corrections via a follow-up question...[/yellow]")
        # Simple approach: ask user to describe corrections as a JSON patch
        console.print(
            "  Enter JSON overrides (e.g. {\"industry\": \"legal services\"}), or press Enter to skip:"
        )
        patch_str = input("  > ").strip()
        if patch_str:
            try:
                patch = json.loads(patch_str)
                context.update(patch)
            except json.JSONDecodeError:
                console.print("[yellow]Could not parse JSON patch — using auto-detected values.[/yellow]")

    context["confirmed_by_user"] = True
    return context


def run_business_context_agent(state: AgentState) -> dict:
    """Business Context Agent node.

    - First run: scans candidate files, calls LLM, prompts user.
    - Repeat runs: loads from cache (unless --refresh-context).

    Args:
        state: Current AgentState.

    Returns:
        Partial state dict with updated business_context and global_registry.
    """
    # Dry-run: skip all LLM calls and interactive prompts
    if state.get("dry_run", False):
        return {"business_context": {}, "global_registry": state.get("global_registry", {})}

    refresh = state.get("refresh_context", False)
    cache_data = state.get("cache_data", {})
    global_registry = state.get("global_registry", {})

    # --- Load from cache if available and not refreshing ---
    cached_bc = cache_data.get("business_context") or {}
    if cached_bc and not refresh:
        console.print("[green]Business context loaded from cache.[/green]")
        global_registry["business_context"] = cached_bc
        return {
            "business_context": cached_bc,
            "global_registry": global_registry,
        }

    project_path = state["project_path"]

    # --- Auto-scan ---
    console.print("[blue]Scanning project for business context signals...[/blue]")
    candidate_files = _find_candidate_files(project_path)

    all_signals: list[dict] = []
    for fp in candidate_files:
        signals = _extract_text_signals(fp)
        if signals:
            all_signals.append({"file": fp, **signals})

    signal_count = _count_signals(all_signals)

    if signal_count < _MIN_SIGNALS:
        context = _ask_targeted_questions()
    else:
        signals_summary = json.dumps(all_signals, indent=2, ensure_ascii=False)[:4000]
        client = anthropic.Anthropic()
        context = _call_context_llm(signals_summary, client)

    # --- User confirmation ---
    context = _confirm_with_user(context)

    global_registry["business_context"] = context
    return {
        "business_context": context,
        "global_registry": global_registry,
    }
