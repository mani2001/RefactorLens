"""Orchestrator — a single Deep Agent that coordinates the Researcher,
Analyzer, and Advisor subagents.

This module replaces the previous three-AgentExecutor pipeline with one
`create_deep_agent` call. The orchestrator uses the built-in `task` tool
to delegate to specialist subagents, the built-in `write_todos` tool to
plan the run, and the built-in virtual filesystem to pass structured
artifacts (`/signals.json`, `/analysis.md`, `/suggestions.json`) between
phases.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import yaml
from deepagents import create_deep_agent

from refactorlens.agents.advisor import create_advisor_subagent
from refactorlens.agents.analyzer import create_analyzer_subagent
from refactorlens.agents.researcher import researcher_subagent
from refactorlens.models.llms import build_nebius_chat_model, get_default_nebius_model
from refactorlens.models.schemas import ScanReport, Signal, Suggestion
from refactorlens.tools.codebase_tools import (
    read_codebase_file,
    scan_dependencies,
    scan_file_structure,
    search_code_patterns,
)
from refactorlens.tools.diff_tools import generate_diff
from refactorlens.tools.tavily_tools import search_vendor_updates
from refactorlens.utils.rendering import render_report


ORCHESTRATOR_SYSTEM_PROMPT = """\
You are the orchestrator for RefactorLens — an upgrade-advisor agent
that detects upstream library changes and suggests codebase upgrades.

You coordinate three specialist subagents via the `task` tool:
- `researcher` — searches one vendor at a time across official site, docs,
  changelog/releases, and general web, then returns a JSON array of Signals
- `analyzer`  — maps signals to files in the user's codebase
- `advisor`   — produces concrete, evidence-backed upgrade/addition/deletion suggestions

You also have these built-in capabilities you SHOULD use:
- `write_todos` — plan the run as a checklist before starting
- `write_file` / `read_file` — the virtual filesystem for passing artifacts
- `ls` — inspect the virtual filesystem

REQUIRED WORKFLOW — follow it exactly:

1. Call `write_todos` with one todo per vendor source plus
   "consolidate signals", "run analyzer", "run advisor", "finalize".

2. For EACH vendor in the sources list, call the `task` tool with
   `subagent_type='researcher'` and a description containing the vendor's
   name, keywords, official_domains, docs_domains, changelog_domains,
   docs_index_url, and any fallback domains. Collect the returned JSON arrays.

3. Merge the per-vendor Signal arrays into one combined JSON array and
   write it to `/signals.json` using `write_file`. The JSON must be a
   plain array of objects (no wrapping object).

4. Call `task` with `subagent_type='analyzer'`, passing the codebase path.
   The analyzer reads `/signals.json` and writes `/analysis.md`.

5. Call `task` with `subagent_type='advisor'`. The advisor reads
   `/signals.json` and `/analysis.md` and writes `/suggestions.json`.
   Zero suggestions is a valid outcome when the repo does not need changes.

6. Verify both `/signals.json` and `/suggestions.json` exist (use `ls`),
   then reply with a short summary like:
   "Done. N signals, M suggestions. Artifacts in /signals.json, /analysis.md, /suggestions.json."

DO NOT try to do the research, analysis, or advice yourself — always
delegate. Keep your own context lean; the subagents do the heavy lifting.
"""


class Orchestrator:
    """Coordinates the three-subagent pipeline via a single Deep Agent.

    Parameters
    ----------
    sources_path:
        Path to the YAML file listing vendor sources to monitor.
    model:
        Nebius model id for the orchestrator, e.g. ``THUDM/GLM-4-9B-Chat``.
        Analyzer and advisor subagents can override this with their own
        provider/model configuration via environment variables or constructor
        arguments.
    recursion_limit:
        LangGraph recursion limit for the underlying graph. Each tool call
        consumes one step, so a multi-vendor scan needs a generous budget.
    """

    def __init__(
        self,
        sources_path: str = "config/sources.yaml",
        model: str | None = None,
        analyzer_model: str | None = None,
        advisor_model: str | None = None,
        recursion_limit: int = 200,
    ):
        self.sources_path = Path(sources_path)
        self.model = model or get_default_nebius_model()
        self.analyzer_model = analyzer_model
        self.advisor_model = advisor_model
        self.recursion_limit = recursion_limit
        self._agent = self._build_agent()

    # ------------------------------------------------------------------ #
    # Agent construction                                                  #
    # ------------------------------------------------------------------ #
    def _build_agent(self):
        """Compile the underlying Deep Agent graph once and reuse it."""
        # NOTE: tools listed here are visible to the orchestrator. Each
        # subagent also declares its own narrower tool list, but the
        # orchestrator can call them too if it ever needs to (e.g. to
        # double-check a result). We deliberately include the full
        # toolkit so the agent can fall back if a subagent misbehaves.
        all_tools = [
            search_vendor_updates,
            scan_dependencies,
            scan_file_structure,
            search_code_patterns,
            read_codebase_file,
            generate_diff,
        ]
        return create_deep_agent(
            model=build_nebius_chat_model(model=self.model, temperature=0.0),
            tools=all_tools,
            system_prompt=ORCHESTRATOR_SYSTEM_PROMPT,
            subagents=[
                researcher_subagent,
                create_analyzer_subagent(model=self.analyzer_model),
                create_advisor_subagent(model=self.advisor_model),
            ],
        )

    # ------------------------------------------------------------------ #
    # Public API                                                          #
    # ------------------------------------------------------------------ #
    def _load_sources(self) -> dict:
        if not self.sources_path.exists():
            raise FileNotFoundError(f"Sources config not found: {self.sources_path}")
        with open(self.sources_path) as f:
            return yaml.safe_load(f)

    def research(self) -> list[Signal]:
        """Run only the research phase — useful for the ``refactorlens research`` CLI."""
        sources = self._load_sources()
        user_msg = (
            "Run ONLY the research phase (no analyzer, no advisor).\n\n"
            f"Sources:\n```json\n{json.dumps(sources, indent=2)}\n```\n\n"
            "Steps:\n"
            "1. Plan with write_todos.\n"
            "2. For each vendor, delegate to the `researcher` subagent.\n"
            "3. Write the merged JSON array of Signals to `/signals.json`.\n"
            "4. Reply with a one-line summary.\n"
        )
        state = self._invoke(user_msg)
        return self._signals_from_state(state)

    def run(
        self,
        codebase_path: str,
        severity_filter: Optional[list[str]] = None,
        output_path: Optional[str] = None,
    ) -> ScanReport:
        """Run the full pipeline: Research → Analyze → Advise."""
        sources = self._load_sources()
        user_msg = (
            "Run a FULL RefactorLens scan against the following codebase:\n\n"
            f"Codebase path: `{codebase_path}`\n\n"
            f"Vendor sources to research:\n```json\n{json.dumps(sources, indent=2)}\n```\n\n"
            "Follow the REQUIRED WORKFLOW from your system prompt exactly.\n"
            "At the end, the virtual filesystem MUST contain `/signals.json`, "
            "`/analysis.md`, and `/suggestions.json`."
        )
        state = self._invoke(user_msg)

        signals = self._signals_from_state(state)
        suggestions = self._suggestions_from_state(state)

        if severity_filter:
            allowed = set(severity_filter)
            signals = [s for s in signals if s.severity in allowed]
            suggestions = [s for s in suggestions if s.signal.severity in allowed]

        report = ScanReport(
            codebase_path=codebase_path,
            signals=signals,
            suggestions=suggestions,
        )

        out = output_path or "output/report.md"
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(render_report(report))
        print(f"📄 Report written to {out}")

        return report

    # ------------------------------------------------------------------ #
    # Internals                                                           #
    # ------------------------------------------------------------------ #
    def _invoke(self, user_message: str) -> dict[str, Any]:
        """Invoke the compiled Deep Agent graph and return its final state."""
        return self._agent.invoke(
            {"messages": [{"role": "user", "content": user_message}]},
            config={"recursion_limit": self.recursion_limit},
        )

    @staticmethod
    def _read_virtual_file(state: dict[str, Any], path: str) -> Optional[str]:
        """Read a file written by a subagent from the Deep Agent's virtual FS."""
        files = state.get("files") or {}
        entry = files.get(path)
        if entry is None:
            return None
        # FileData TypedDict: {"content": str, "encoding": str, ...}
        if isinstance(entry, dict):
            return entry.get("content")
        # Legacy backends store the raw string.
        return entry if isinstance(entry, str) else None

    @classmethod
    def _signals_from_state(cls, state: dict[str, Any]) -> list[Signal]:
        raw = cls._read_virtual_file(state, "/signals.json")
        if not raw:
            print("⚠️  No /signals.json produced by the agent.")
            return []
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            print(f"⚠️  /signals.json was not valid JSON: {exc}")
            return []
        return [cls._coerce_signal(s) for s in data if isinstance(s, dict)]

    @classmethod
    def _suggestions_from_state(cls, state: dict[str, Any]) -> list[Suggestion]:
        raw = cls._read_virtual_file(state, "/suggestions.json")
        if not raw:
            print("⚠️  No /suggestions.json produced by the agent.")
            return []
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            print(f"⚠️  /suggestions.json was not valid JSON: {exc}")
            return []
        out: list[Suggestion] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            try:
                signal = cls._coerce_signal(item.get("signal", {}))
                out.append(
                    Suggestion(
                        signal=signal,
                        affected_files=list(item.get("affected_files", [])),
                        current_pattern=str(item.get("current_pattern", "")),
                        recommended_change=str(item.get("recommended_change", "")),
                        rationale=str(item.get("rationale", "")),
                        effort=item.get("effort", "moderate"),
                        priority=item.get("priority", "medium"),
                    )
                )
            except Exception as exc:  # pragma: no cover — defensive
                print(f"⚠️  Skipping malformed suggestion: {exc}")
        return out

    @staticmethod
    def _coerce_signal(raw: dict[str, Any]) -> Signal:
        """Build a Signal from possibly-loose LLM JSON."""
        detected_at = raw.get("detected_at")
        if not detected_at or detected_at == "now":
            detected_at = datetime.now().isoformat()
        return Signal(
            source=str(raw.get("source", "unknown")),
            title=str(raw.get("title", "(no title)")),
            summary=str(raw.get("summary", "")),
            severity=raw.get("severity", "info"),
            url=str(raw.get("url", "")),
            detected_at=detected_at,
        )
