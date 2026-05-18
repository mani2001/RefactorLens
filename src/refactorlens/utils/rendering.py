"""Report rendering — converts ScanReport to markdown."""

from __future__ import annotations

from refactorlens.models.schemas import ScanReport, Suggestion

PRIORITY_EMOJI = {
    "critical": "🔴",
    "high": "🟠",
    "high": "🟡",
    "medium": "🟡",
    "low": "🟢",
}

SEVERITY_EMOJI = {
    "breaking": "💥",
    "deprecation": "⚠️",
    "feature": "✨",
    "info": "ℹ️",
}

EFFORT_EMOJI = {
    "trivial": "🟢",
    "moderate": "🟡",
    "significant": "🔴",
}


def render_suggestion(suggestion: Suggestion) -> str:
    """Render a single suggestion to markdown."""
    priority_icon = PRIORITY_EMOJI.get(suggestion.priority, "⚪")
    severity_icon = SEVERITY_EMOJI.get(suggestion.signal.severity, "⚪")
    effort_icon = EFFORT_EMOJI.get(suggestion.effort, "⚪")

    lines = [
        f"### {priority_icon} [{suggestion.signal.source}] {suggestion.signal.title}",
        f"{severity_icon} **Severity:** {suggestion.signal.severity}  ",
        f"{effort_icon} **Effort:** {suggestion.effort}  ",
        f"**Priority:** {suggestion.priority}  ",
        "",
        f"**Affected files:** {', '.join(f'`{f}`' for f in suggestion.affected_files)}",
        "",
        f"**Current pattern:**",
        f"```python",
        f"{suggestion.current_pattern}",
        f"```",
        "",
        f"**Recommended change:**",
        f"```python",
        f"{suggestion.recommended_change}",
        f"```",
        "",
        f"**Rationale:** {suggestion.rationale}",
        "",
        f"[Source]({suggestion.signal.url})",
        "",
        "---",
        "",
    ]
    return "\n".join(lines)


def render_report(report: ScanReport) -> str:
    """Render a full ScanReport to markdown."""
    now = report.scanned_at.strftime("%Y-%m-%d %H:%M")

    # Group suggestions by priority
    grouped: dict[str, list[Suggestion]] = {
        "critical": [],
        "high": [],
        "medium": [],
        "low": [],
    }
    for s in report.suggestions:
        grouped.get(s.priority, grouped["low"]).append(s)

    sections = [
        f"# 🔭 RefactorLens Report",
        f"",
        f"**Codebase:** `{report.codebase_path}`  ",
        f"**Scanned:** {now}  ",
        f"**Signals found:** {len(report.signals)}  ",
        f"**Suggestions generated:** {len(report.suggestions)}  ",
        f"",
    ]

    # Summary table
    if report.suggestions:
        sections.append("## Summary")
        sections.append("")
        sections.append("| Priority | Count |")
        sections.append("|----------|-------|")
        for priority in ["critical", "high", "medium", "low"]:
            count = len(grouped[priority])
            if count:
                emoji = PRIORITY_EMOJI.get(priority, "⚪")
                sections.append(f"| {emoji} {priority.title()} | {count} |")
        sections.append("")

    # Detailed suggestions by priority
    for priority in ["critical", "high", "medium", "low"]:
        suggestions = grouped[priority]
        if not suggestions:
            continue
        emoji = PRIORITY_EMOJI.get(priority, "⚪")
        sections.append(f"## {emoji} {priority.title()} Priority")
        sections.append("")
        for s in suggestions:
            sections.append(render_suggestion(s))

    # Signals that didn't produce suggestions
    suggested_signal_ids = {id(s.signal) for s in report.suggestions}
    orphan_signals = [s for s in report.signals if id(s) not in suggested_signal_ids]
    if orphan_signals:
        sections.append("## ℹ️ Additional Signals (No Codebase Impact Detected)")
        sections.append("")
        for signal in orphan_signals:
            severity_icon = SEVERITY_EMOJI.get(signal.severity, "⚪")
            sections.append(
                f"- {severity_icon} **[{signal.source}]** {signal.title} — {signal.summary} "
                f"[link]({signal.url})"
            )
        sections.append("")

    return "\n".join(sections)
