"""Tests for Pydantic schemas."""

from datetime import datetime

from refactorlens.models.schemas import (
    CodebaseSnapshot,
    ScanReport,
    Signal,
    Suggestion,
)


def test_signal_creation():
    signal = Signal(
        source="OpenAI",
        title="gpt-4o-mini released",
        summary="OpenAI released gpt-4o-mini as a replacement for gpt-3.5-turbo.",
        severity="feature",
        url="https://platform.openai.com/docs/changelog",
    )
    assert signal.source == "OpenAI"
    assert signal.severity == "feature"
    assert isinstance(signal.detected_at, datetime)


def test_codebase_snapshot():
    snapshot = CodebaseSnapshot(
        dependencies={"openai": "1.30.0", "langchain": "0.2.0"},
        file_structure=["app/llm.py", "services/chat.py"],
        patterns=["openai.ChatCompletion", "ChatAnthropic"],
    )
    assert len(snapshot.dependencies) == 2
    assert "openai" in snapshot.dependencies


def test_suggestion_creation():
    signal = Signal(
        source="OpenAI",
        title="gpt-3.5-turbo deprecation",
        summary="gpt-3.5-turbo will be shut down.",
        severity="deprecation",
        url="https://platform.openai.com/docs/changelog",
    )
    suggestion = Suggestion(
        signal=signal,
        affected_files=["app/llm.py"],
        current_pattern='openai.ChatCompletion.create(model="gpt-3.5-turbo")',
        recommended_change='openai.chat.completions.create(model="gpt-4o-mini")',
        rationale="gpt-3.5-turbo is deprecated; gpt-4o-mini is cheaper and better.",
        effort="trivial",
        priority="high",
    )
    assert suggestion.priority == "high"
    assert len(suggestion.affected_files) == 1


def test_scan_report():
    report = ScanReport(codebase_path="/tmp/test-project")
    assert len(report.signals) == 0
    assert len(report.suggestions) == 0
    assert isinstance(report.scanned_at, datetime)
