"""RefactorLens Pydantic models for signals, codebase snapshots, and suggestions."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Signal(BaseModel):
    """A detected upstream change from a vendor."""

    source: str = Field(description="Vendor name, e.g. 'OpenAI'")
    title: str = Field(description="Short title, e.g. 'gpt-4o-mini released'")
    summary: str = Field(description="LLM-summarized description of the change")
    severity: Literal["breaking", "deprecation", "feature", "info"] = Field(
        description="How impactful the signal is"
    )
    url: str = Field(description="Link to the original source")
    detected_at: datetime = Field(
        default_factory=datetime.now, description="When this signal was found"
    )


class CodebaseSnapshot(BaseModel):
    """A snapshot of the target codebase's relevant state."""

    dependencies: dict[str, str] = Field(
        description="Package name -> current version"
    )
    file_structure: list[str] = Field(
        description="Key file paths in the project"
    )
    patterns: list[str] = Field(
        description="Detected API usage patterns (e.g. 'openai.ChatCompletion')"
    )


class Suggestion(BaseModel):
    """A concrete upgrade suggestion tied to a detected signal."""

    signal: Signal = Field(description="The upstream signal that triggered this")
    affected_files: list[str] = Field(
        description="Files in the codebase that are impacted"
    )
    current_pattern: str = Field(
        description="The current code pattern that needs updating"
    )
    recommended_change: str = Field(
        description="What the code should be changed to"
    )
    rationale: str = Field(
        description="Why this change is recommended"
    )
    effort: Literal["trivial", "moderate", "significant"] = Field(
        description="Estimated effort to implement"
    )
    priority: Literal["critical", "high", "medium", "low"] = Field(
        description="Upgrade priority"
    )


class ScanReport(BaseModel):
    """The full output of a RefactorLens scan."""

    codebase_path: str
    scanned_at: datetime = Field(default_factory=datetime.now)
    signals: list[Signal] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list)
