# Coding Rules — SEO/AEO/GEO Multi-Agent Analyzer

Rules the coding agent must follow without exception.
When in doubt, choose the more explicit, more readable option.

---

## Non-negotiable rules

### LLM calls
- Use the `anthropic` Python SDK directly for ALL model calls — never LangChain wrappers
- Always pass `model`, `max_tokens`, `system`, and `messages` explicitly
- Model assignments are fixed:
  - `claude-opus-4-6` → Orchestrator only
  - `claude-sonnet-4-6` → Business Context Agent + all File Agents
- Wrap every API call in try/except — catch `anthropic.APIError` and log with `rich`

```python
# CORRECT
client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-sonnet-4-6",
    max_tokens=4000,
    system=system_prompt,
    messages=[{"role": "user", "content": user_prompt}]
)

# WRONG — never do this
from langchain_anthropic import ChatAnthropic
```

### Structured output parsing
- File agents always return JSON inside `<analysis>` XML tags
- Always parse with the `extract_analysis()` utility from `models.py`
- Never use `eval()`, never use loose string splitting on model output

### CLI output
- Use `rich` for ALL user-facing output — no bare `print()` except in debug mode
- Use `rich.progress.Progress` for file-by-file progress
- Use `rich.panel.Panel` for summaries (business context brief, cache status)
- Use `rich.table.Table` for the dry-run file plan
- Color conventions:
  - Green (`[green]`) → cached / already done / passing
  - Yellow (`[yellow]`) → warning / medium priority
  - Red (`[red]`) → error / high priority issue
  - Blue (`[blue]`) → info / agent activity

---

## File I/O rules

- `.seo-memory.json` must be written **atomically**:
  ```python
  import tempfile, os, json
  
  def write_cache_atomic(path: str, data: dict):
      dir_ = os.path.dirname(path)
      with tempfile.NamedTemporaryFile("w", dir=dir_, delete=False, suffix=".tmp") as f:
          json.dump(data, f, indent=2, default=list)  # default=list handles sets
          tmp_path = f.name
      os.replace(tmp_path, path)  # atomic on POSIX and Windows
  ```
- Never modify any file inside the analyzed project directory
- `global_registry["json_ld_types"]` is a `set` in memory, but stored as a `list` in JSON
  — always convert on load (`set(data["json_ld_types"])`) and on save (`list(registry["json_ld_types"])`)

---

## Error handling contract

| Failure scenario | Required behavior |
|---|---|
| File agent LLM call fails | Log error with rich, keep previous cached result for that file, continue pipeline |
| Cache file is missing | Treat as first run, do not crash |
| Cache file is corrupt (invalid JSON) | Warn user with rich panel, treat as first run |
| Cache version mismatch | Warn user, invalidate entire cache, treat as first run |
| Business Context scan finds very little | Ask user more specific questions via input() |
| API timeout | Retry once after 5 seconds, then fail gracefully (log + continue) |
| Project has >50 files to analyze | Print cost warning + estimated cost, ask for confirmation via input() |

---

## LangGraph rules

- Define the graph in `graph.py` — keep agent logic in `agents/` modules
- Use `Send()` API for parallel file agent fan-out:
  ```python
  from langgraph.constants import Send
  
  def dispatch_file_agents(state: AgentState):
      return [Send("file_agent", {"file_path": f, **state})
              for f in state["files_to_analyze"]]
  ```
- State updates must always return a dict with only the fields being updated
- Never mutate `state` in-place inside an agent — always return a new dict

---

## Code quality

- Docstrings required for every function and class (Google style)
- Type hints required on all function signatures
- No magic strings — define constants at the top of each module
- Max function length: 50 lines. If longer, extract a helper.
- No commented-out code in final output

---

## --dry-run mode

When `state["dry_run"] is True`:
- Skip ALL LLM calls — Cache Manager, Business Context Agent, File Agents, Orchestrator
- Display a rich Table showing:

  | File | Status | Est. tokens |
  |------|--------|-------------|
  | src/index.html | 🔄 will analyze | ~2,400 |
  | src/about.html | ✅ cached | — |

- Print total estimated token count and approximate cost
- Exit cleanly after displaying the plan — do not write any files

---

## Constants (define in models.py)

```python
CACHE_VERSION = "1.0"
CACHE_FILENAME = ".seo-memory.json"
CACHE_MAX_AGE_DAYS = 30

ORCHESTRATOR_MODEL = "claude-opus-4-6"
FILE_AGENT_MODEL = "claude-sonnet-4-6"
ORCHESTRATOR_MAX_TOKENS = 8000
FILE_AGENT_MAX_TOKENS = 4000

SKIP_DIRS = {"node_modules", ".git", "dist", ".next", "out", "build", ".cache"}
ANALYZE_EXTENSIONS = {".html", ".jsx", ".tsx", ".astro", ".vue"}
JS_EXTENSIONS = {".js", ".ts"}  # only if they contain JSON-LD schema patterns
MAX_FILES_WITHOUT_CONFIRMATION = 50
```
