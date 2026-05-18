# RefactorLens 🔭

AI-powered agent that scans vendor release notes (OpenAI, Anthropic, LangChain, …)
via Tavily, compares signals against your codebase, and outputs actionable
upgrade, addition, deletion, or no-op recommendations.

Built on the **[LangChain Deep Agents SDK](https://docs.langchain.com/oss/python/deepagents/)**
— a single orchestrator deep agent that delegates to three specialist subagents
via the built-in `task` tool, plans with `write_todos`, and passes structured
artifacts between phases through the built-in virtual filesystem.

## Setup

```bash
# Create virtual environment (Python 3.11+ is required by deepagents)
python -m venv .venv
source .venv/bin/activate

# Install in editable mode
pip install -e .

# Configure environment
cp .env.example .env
# Edit .env with your API keys (NEBIUS_API_KEY + TAVILY_API_KEY at minimum)
# Optional: add LangSmith tracing variables too
```

## Usage

```bash
# Full scan — research signals + analyze codebase
refactorlens scan --codebase ./my-project

# Research only (no codebase analysis)
refactorlens research

# Filter by severity
refactorlens scan --codebase ./my-project --severity breaking,deprecation

# Custom output path
refactorlens scan --codebase ./my-project --output output/report.md

# Pick a different Nebius model id
refactorlens scan --codebase ./my-project --model THUDM/GLM-4-9B-Chat
refactorlens scan --codebase ./my-project --model Qwen/Qwen3-14B
```

## Architecture

```
                       ┌────────────────────────────────────────────┐
                       │  Deep Agent Orchestrator (create_deep_agent)│
                       │  • write_todos  → plan the run              │
                       │  • task         → delegate to subagents     │
                       │  • read_file / write_file → virtual FS      │
                       └────────────────────────────────────────────┘
                                  │            │            │
                  task()──────────┘            │            └──────────task()
                  ▼                            ▼                       ▼
        ┌──────────────────┐         ┌──────────────────┐    ┌──────────────────┐
        │ researcher       │         │ analyzer         │    │ advisor          │
        │ (Tavily search   │         │ (ripgrep + file  │    │ (read code +     │
        │  across 4 lanes) │         │  reads on codebase)│   │  unified diff)   │
        └────────┬─────────┘         └────────┬─────────┘    └────────┬─────────┘
                 │ writes                     │ writes                │ writes
                 ▼                            ▼                       ▼
          /signals.json   ───────────►   /analysis.md   ────────►  /suggestions.json
                                                                       │
                                                                       ▼
                                                              ScanReport → Markdown
```

### How the Deep Agent pattern is used here

| Deep Agent capability | How RefactorLens uses it |
|-----------------------|--------------------------|
| `task` tool           | Orchestrator calls `researcher` once per vendor, then `analyzer`, then `advisor` |
| `write_todos`         | Orchestrator plans the per-vendor + analyze + advise steps up front |
| Virtual filesystem    | `/signals.json`, `/analysis.md`, `/suggestions.json` pass typed data between phases |
| Subagent `tools`      | Each subagent gets a *narrow* tool list — Tavily for researcher, ripgrep for analyzer, diff for advisor — so context stays focused |
| Subagent `model`      | Analyzer and advisor can run on Anthropic Claude or Nebius independently; configure via `ANALYZER_MODEL_PROVIDER`, `ADVISOR_MODEL_PROVIDER`, and the corresponding model env vars |
| Smart defaults        | We inherit DA's built-in system-prompt scaffolding (plan-then-act, verify work, manage context) |

After the agent finishes, the Python orchestrator reads `/signals.json` and
`/suggestions.json` directly from the agent's final state — no LLM re-encoding
of the structured output, so data is preserved exactly.

## Configuration

Edit `config/sources.yaml` to add or modify vendor sources to monitor. Each
source becomes one `task('researcher', …)` call.

Each source can define four Tavily Search lanes:
- `official_domains`
- `docs_domains`
- `changelog_domains`
- general web search (implicit, no domain filter)

Optional:
- `docs_index_url` — useful for docs surfaces that publish an `llms.txt` index
- `keywords` — focused search terms for the researcher

### LangSmith tracing

RefactorLens can emit LangSmith traces for the Deep Agent run if you add these
to your `.env`:

```bash
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=lsv2_...
LANGSMITH_PROJECT=refactorlens
# optional
# LANGSMITH_ENDPOINT=https://api.smith.langchain.com
```

Since the CLI loads environment variables with `load_dotenv()`, project-level
tracing config in `.env` is enough for local runs.

### Nebius configuration

RefactorLens uses **`langchain-nebius`** for the main orchestrator by default,
and can run the analyzer/advisor subagents on either Nebius or Anthropic Claude.

Set these in `.env`:

```bash
NEBIUS_API_KEY=nbf-...
NEBIUS_MODEL=THUDM/GLM-4-9B-Chat

ANTHROPIC_API_KEY=sk-ant-...
ANALYZER_MODEL_PROVIDER=anthropic
ADVISOR_MODEL_PROVIDER=anthropic
ANTHROPIC_ANALYZER_MODEL=claude-opus-4-1
ANTHROPIC_ADVISOR_MODEL=claude-opus-4-1
```

If you want analyzer/advisor to stay on Nebius, set the provider vars to
`nebius` and optionally use `NEBIUS_ADVISOR_MODEL` or `NEBIUS_MODEL`.
