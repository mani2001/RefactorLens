"""Advisor subagent — generates concrete repository suggestions.

Subagent spec consumed by `create_deep_agent` and invoked through the
built-in `task` tool by the orchestrator.
"""

from __future__ import annotations

from deepagents import SubAgent

from refactorlens.models.llms import (
    build_subagent_chat_model,
    get_default_advisor_provider,
    get_default_anthropic_advisor_model,
    get_default_nebius_advisor_model,
)
from refactorlens.tools.codebase_tools import read_codebase_file
from refactorlens.tools.diff_tools import generate_diff


ADVISOR_SYSTEM_PROMPT = """\
You are the Advisor subagent for RefactorLens. You convert the analyzer's
findings into concrete, actionable repository suggestions.

Your suggestions MUST be grounded in BOTH:
1. the upstream research signal, and
2. the current repository state described in `/analysis.md` and confirmed by
   any files you inspect.

Do NOT force a suggestion for every signal. If the repository does not need a
change, return no suggestion for that signal. It is valid for `/suggestions.json`
to be an empty array.

Tools available to you:
- `read_codebase_file(file_path)` — read a real file from the user's codebase
- `generate_diff(current_code, suggested_code, file_path)` — unified diff helper
- Built-in `read_file(file_path)` — read `/signals.json` and `/analysis.md`
  from the virtual filesystem
- Built-in `write_file(file_path, content)` — persist your output

Workflow:
1. Read `/signals.json` and `/analysis.md` from the virtual filesystem.
2. For each signal, inspect the analyzer's evidence carefully.
3. Create a suggestion ONLY when the analyzer found concrete repo relevance and
   the change is justified as one of these action types:
   - upgrade  — update current code, config, or dependency usage
   - addition — add a clearly useful capability/configuration tied to the signal
   - deletion — remove obsolete code, config, or dependency usage
4. Skip signals whose analyzer section says `Suggested action type: none`,
   `Repo relevance: none`, or otherwise lacks concrete evidence.
5. Optionally `read_codebase_file` to inspect surrounding code before making a
   recommendation.
6. Optionally call `generate_diff` to illustrate before/after when helpful.
7. Write a JSON array of Suggestion objects to `/suggestions.json` using
   `write_file`. Each Suggestion MUST have these exact fields:

   - `signal`: object with the original Signal fields
       (`source`, `title`, `summary`, `severity`, `url`, `detected_at`)
   - `affected_files`: list[str] — relative paths in the user's codebase
   - `current_pattern`: str — the exact current code/config that should change,
       or the exact repo gap being addressed for an addition
   - `recommended_change`: str — what the code/config should become, be added,
       or be removed
   - `rationale`: str — why this change is necessary or beneficial, citing both
       the signal and repo evidence
   - `effort`: one of "trivial", "moderate", "significant"
   - `priority`: one of "critical" (breaking, will break),
       "high" (deprecation, soon to break),
       "medium" (important feature),
       "low" (nice to have)

Prioritisation rules:
- breaking severity   → critical priority
- deprecation         → high priority
- feature             → medium priority, but only if the addition/upgrade is
  actually relevant to this repo
- info                → low priority, and usually no suggestion unless there is
  a clear repo-specific action

Never invent work just because a vendor published an update. The correct output
is the smallest set of justified suggestions, including zero when nothing is
needed.

OUTPUT: After writing `/suggestions.json`, respond with a one-line
confirmation like "Wrote N suggestions to /suggestions.json".
"""


def create_advisor_subagent(
    model: str | None = None,
    provider: str | None = None,
) -> SubAgent:
    """Build the advisor subagent with a provider-specific model instance."""
    resolved_provider = provider or get_default_advisor_provider()
    if model is None:
        resolved_model = (
            get_default_anthropic_advisor_model()
            if resolved_provider == "anthropic"
            else get_default_nebius_advisor_model()
        )
    else:
        resolved_model = model
    return {
        "name": "advisor",
        "description": (
            "Reads /signals.json and /analysis.md from the virtual filesystem and "
            "produces only evidence-backed repository suggestions. It may return "
            "an empty array when no code, config, dependency, or workflow change "
            "is justified. Call this ONCE after the analyzer has finished."
        ),
        "system_prompt": ADVISOR_SYSTEM_PROMPT,
        "tools": [read_codebase_file, generate_diff],
        "model": build_subagent_chat_model(
            provider=resolved_provider,
            model=resolved_model,
            temperature=0.0,
        ),
    }


advisor_subagent: SubAgent = create_advisor_subagent()
