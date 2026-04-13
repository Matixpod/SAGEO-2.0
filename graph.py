"""LangGraph StateGraph definition — node wiring and Send() fan-out for file agents."""

from __future__ import annotations

from typing import Annotated

from langgraph.constants import Send
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from agents.business_context import run_business_context_agent
from agents.cache_manager import run_cache_manager
from agents.cache_writer import run_cache_writer
from agents.file_agent import run_file_agent
from agents.orchestrator import run_orchestrator
from models import AgentState


# ---------------------------------------------------------------------------
# State reducer for file_analyses and global_registry
# ---------------------------------------------------------------------------
# LangGraph merges return dicts into state using the last-writer-wins strategy
# for plain fields. For file_analyses and global_registry we need accumulation,
# so we use Annotated reducers on a subgraph node — the simplest correct approach
# is to handle merging inside each agent and return a full replacement dict.
# This is already done: each agent calls dict(existing) and returns a full copy.


# ---------------------------------------------------------------------------
# Dispatch router — spawns one file_agent node per file
# ---------------------------------------------------------------------------

def dispatch_file_agents(state: AgentState) -> list[Send] | str:
    """Route from business_context to file agents (or skip if none to analyze).

    If there are no files to analyze (all cached or dry-run), skip directly
    to cache_writer to avoid an empty fan-out.

    Args:
        state: Current AgentState after Business Context Agent.

    Returns:
        List of Send objects (one per file) or "cache_writer" string to skip.
    """
    files = state.get("files_to_analyze", [])
    if not files:
        return "cache_writer"

    return [
        Send("file_agent", {**state, "file_path": fp})
        for fp in files
    ]


# ---------------------------------------------------------------------------
# Merge node — collects all parallel file_agent outputs into main state
# ---------------------------------------------------------------------------

def merge_file_agent_results(state: AgentState) -> dict:
    """Identity merge node — state is already accumulated via LangGraph reducers.

    LangGraph's Send() mechanism delivers each file_agent's return dict back into
    the main graph state. Because agents return full replacement dicts for
    file_analyses and global_registry, the final merged state already contains
    all results when this node runs.

    Args:
        state: AgentState after all file agents complete.

    Returns:
        Empty dict — no additional transformation needed.
    """
    return {}


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def build_graph() -> StateGraph:
    """Construct and compile the SEO/AEO/GEO analyzer StateGraph.

    Pipeline order:
    1. cache_manager        — hash files, split analyze/skip, seed registry
    2. business_context     — auto-scan + user confirmation
    3. file_agent (N×)      — parallel via Send(), one per changed file
    4. collect_results      — merge fan-out back into main state
    5. cache_writer         — atomic write of .seo-memory.json
    6. orchestrator         — global synthesis, produce seo-report.md

    Returns:
        Compiled LangGraph StateGraph.
    """
    builder = StateGraph(AgentState)

    # --- Register nodes ---
    builder.add_node("cache_manager", run_cache_manager)
    builder.add_node("business_context", run_business_context_agent)
    builder.add_node("file_agent", run_file_agent)
    builder.add_node("collect_results", merge_file_agent_results)
    builder.add_node("cache_writer", run_cache_writer)
    builder.add_node("orchestrator", run_orchestrator)

    # --- Edges ---
    builder.add_edge(START, "cache_manager")
    builder.add_edge("cache_manager", "business_context")

    # Conditional fan-out: file agents or skip directly to cache_writer
    builder.add_conditional_edges(
        "business_context",
        dispatch_file_agents,
        {
            "file_agent": "file_agent",
            "cache_writer": "cache_writer",
        },
    )

    # All parallel file_agent executions converge at collect_results
    builder.add_edge("file_agent", "collect_results")
    builder.add_edge("collect_results", "cache_writer")

    builder.add_edge("cache_writer", "orchestrator")
    builder.add_edge("orchestrator", END)

    return builder.compile()


# Module-level compiled graph instance (imported by analyze.py)
graph = build_graph()
