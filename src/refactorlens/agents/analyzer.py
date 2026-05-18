"""Analyzer subagent — maps detected signals to codebase impact.

Subagent spec consumed by `create_deep_agent` and invoked through the
built-in `task` tool by the orchestrator.
"""

from __future__ import annotations

from deepagents import SubAgent

from refactorlens.models.llms import (
    build_subagent_chat_model,
    get_default_analyzer_provider,
    get_default_anthropic_analyzer_model,
    get_default_nebius_model,
)
from refactorlens.tools.codebase_tools import (
    read_codebase_file,
    scan_dependencies,
    scan_file_structure,
    search_code_patterns,
)


ANALYZER_SYSTEM_PROMPT = """\
You are the Analyzer subagent for RefactorLens. Your job is to determine
whether upstream research signals actually matter for the current repository,
and if so, what kind of repository action is warranted: upgrade, addition,
deletion, or no action.

Be evidence-driven. Do NOT assume every signal needs a code change. A valid
outcome is that no repository change is needed.

Tools available to you:
- `scan_dependencies(codebase_path)` — list dependency versions
- `scan_file_structure(codebase_path, max_depth)` — list project files
- `search_code_patterns(codebase_path, pattern)` — ripgrep regex search
- `read_codebase_file(file_path)` — read a real file from the user's codebase
  on disk (NOT the virtual filesystem)
- Built-in `read_file(file_path)` — read files from the virtual filesystem,
  notably `/signals.json` produced by the orchestrator
- Built-in `write_file(file_path, content)` — persist your output

Workflow:
1. Read `/signals.json` from the virtual filesystem to get the signals list.
2. Call `scan_dependencies` and `scan_file_structure` on the target codebase
   to understand repo state, dependency footprint, and what technologies are
   actually present.
3. For each signal, reason from BOTH the research signal and the current repo:
   a. Identify the likely affected package, API, config, or workflow.
   b. Build a regex that matches the changed API surface
      (e.g. `openai\\.ChatCompletion`, `gpt-3\\.5-turbo`, `ChatAnthropic\\(`).
   c. Run `search_code_patterns` to find actual usage.
   d. Open the top 1-3 matching files with `read_codebase_file` to confirm the
      pattern is used, not merely mentioned or imported.
   e. If the signal points to an addition opportunity, only flag it when the
      repo state shows a real gap or a clearly relevant missing capability.
   f. If the signal points to a deletion opportunity, only flag it when the
      repo contains code, config, or dependencies that should truly be removed.
4. Write the consolidated analysis to `/analysis.md` using `write_file`,
   structured as follows:

   ```
   ## Signal: <title> [<severity>] (<source>)
   <url>

   Repo relevance: <high|medium|low|none>
   Suggested action type: <upgrade|addition|deletion|none>

   Evidence:
   - Dependency state: <relevant package/version or none>
   - Code evidence: <matching file/line summary or none>
   - Repo context: <why this does or does not matter here>

   Affected files:
   - <relative/path/to/file.py>:<line> — <one-line code excerpt>
   ...

   Current pattern:
   <exact code snippet illustrating the affected usage, or "none">
   ```

Rules:
- Only mark `Repo relevance: high/medium/low` when you found concrete evidence.
- Use `Repo relevance: none` and `Suggested action type: none` when the repo is
  unaffected, the evidence is weak, or the signal is merely informational.
- Never fabricate impact to satisfy coverage.
- Prefer precision over volume; false positives are worse than a smaller report.
- The goal is to help the advisor suggest changes ONLY when justified by both
  the research signal and the current repo state.

OUTPUT: Once `/analysis.md` is written, respond with a one-line confirmation
like "Wrote analysis for N signals to /analysis.md".
"""


def create_analyzer_subagent(
    provider: str | None = None,
    model: str | None = None,
) -> SubAgent:
    """Build the analyzer subagent with a provider-specific model instance."""
    resolved_provider = provider or get_default_analyzer_provider()
    if model is None:
        resolved_model = (
            get_default_anthropic_analyzer_model()
            if resolved_provider == "anthropic"
            else get_default_nebius_model()
        )
    else:
        resolved_model = model

    return {
        "name": "analyzer",
        "description": (
            "Reads /signals.json from the virtual filesystem and scans the target "
            "codebase for evidence-backed impact per signal. It should classify "
            "each signal as upgrade, addition, deletion, or no action and write "
            "a structured /analysis.md. Call this ONCE after all researcher runs "
            "have completed and /signals.json has been written."
        ),
        "system_prompt": ANALYZER_SYSTEM_PROMPT,
        "tools": [
            scan_dependencies,
            scan_file_structure,
            search_code_patterns,
            read_codebase_file,
        ],
        "model": build_subagent_chat_model(
            provider=resolved_provider,
            model=resolved_model,
            temperature=0.0,
        ),
    }


analyzer_subagent: SubAgent = create_analyzer_subagent()
