"""Tools for generating diffs and code change suggestions."""

from __future__ import annotations

from langchain_core.tools import tool


@tool
def generate_diff(current_code: str, suggested_code: str, file_path: str) -> str:
    """Generate a unified diff between current and suggested code.

    Args:
        current_code: The current code content.
        suggested_code: The suggested replacement code.
        file_path: File path for the diff header.

    Returns:
        Unified diff string.
    """
    import difflib

    current_lines = current_code.splitlines(keepends=True)
    suggested_lines = suggested_code.splitlines(keepends=True)

    diff = difflib.unified_diff(
        current_lines,
        suggested_lines,
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
    )
    return "".join(diff)
