"""Tools for scanning and searching the target codebase."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool


@tool
def scan_dependencies(codebase_path: str) -> str:
    """Scan a codebase for dependency versions.

    Looks for pyproject.toml, requirements.txt, and package.json.

    Args:
        codebase_path: Path to the codebase root.

    Returns:
        JSON string of package name -> version mapping.
    """
    root = Path(codebase_path)
    deps: dict[str, str] = {}

    # pyproject.toml
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        try:
            content = pyproject.read_text()
            # Naive parsing — find [project.dependencies] section
            in_deps = False
            for line in content.splitlines():
                if line.strip() == "[project.dependencies]":
                    in_deps = True
                    continue
                if in_deps and line.startswith("["):
                    break
                if in_deps and ">=" in line:
                    match = re.match(r"(\S+)\s*>=\s*([^\s,]+)", line.strip())
                    if match:
                        deps[match.group(1).lower()] = match.group(2)
                elif in_deps and "==" in line:
                    match = re.match(r"(\S+)\s*==\s*([^\s,]+)", line.strip())
                    if match:
                        deps[match.group(1).lower()] = match.group(2)
        except Exception:
            pass

    # requirements.txt
    req_file = root / "requirements.txt"
    if req_file.exists():
        for line in req_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "==" in line:
                match = re.match(r"(\S+)==([^\s,]+)", line)
                if match:
                    deps[match.group(1).lower()] = match.group(2)

    # package.json
    pkg_json = root / "package.json"
    if pkg_json.exists():
        try:
            data = json.loads(pkg_json.read_text())
            for section in ["dependencies", "devDependencies"]:
                for name, version in data.get(section, {}).items():
                    deps[f"npm:{name}"] = version.lstrip("^~")
        except Exception:
            pass

    return json.dumps(deps, indent=2)


@tool
def scan_file_structure(codebase_path: str, max_depth: int = 4) -> str:
    """Walk the codebase directory tree and return key file paths.

    Skips common noise dirs like .git, node_modules, __pycache__, .venv.

    Args:
        codebase_path: Path to the codebase root.
        max_depth: Maximum directory depth to traverse.

    Returns:
        JSON string list of file paths (relative to codebase root).
    """
    skip_dirs = {
        ".git", "node_modules", "__pycache__", ".venv", "venv",
        "dist", "build", ".next", ".mypy_cache", ".pytest_cache",
    }
    root = Path(codebase_path)
    files: list[str] = []

    for path in root.rglob("*"):
        if any(part in skip_dirs for part in path.parts):
            continue
        if path.is_file() and len(path.relative_to(root).parts) <= max_depth:
            files.append(str(path.relative_to(root)))

    return json.dumps(sorted(files), indent=2)


@tool
def search_code_patterns(codebase_path: str, pattern: str) -> str:
    """Search the codebase for a regex pattern using ripgrep.

    Args:
        codebase_path: Path to the codebase root.
        pattern: Regex pattern to search for (e.g. 'openai\\.ChatCompletion').

    Returns:
        JSON string list of matches with file path, line number, and line content.
    """
    try:
        result = subprocess.run(
            ["rg", "--json", "-n", pattern, codebase_path],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError:
        # Fallback to grep if rg not available
        result = subprocess.run(
            ["grep", "-rn", "-E", pattern, codebase_path],
            capture_output=True,
            text=True,
            timeout=30,
        )

    matches: list[dict] = []
    for line in result.stdout.splitlines():
        if line.startswith("{"):
            try:
                obj = json.loads(line)
                if obj.get("type") == "match":
                    for sub in obj.get("data", {}).get("submatches", []):
                        matches.append({
                            "file": obj["data"].get("path", {}).get("text", ""),
                            "line": obj["data"].get("line_number", 0),
                            "text": obj["data"].get("lines", {}).get("text", "").strip(),
                        })
            except json.JSONDecodeError:
                continue
        elif ":" in line and not line.startswith("{"):
            # grep fallback format: file:line:content
            parts = line.split(":", 2)
            if len(parts) >= 3:
                matches.append({
                    "file": parts[0],
                    "line": int(parts[1]) if parts[1].isdigit() else 0,
                    "text": parts[2].strip(),
                })

    return json.dumps(matches[:50], indent=2)


@tool
def read_codebase_file(file_path: str) -> str:
    """Read and return the contents of a file from the user's codebase on disk.

    NOTE: This reads from the real filesystem (the target codebase), not the
    Deep Agents virtual filesystem. Use the built-in `read_file` tool for
    files written by other subagents (e.g. `/signals.json`).

    Args:
        file_path: Absolute or relative path to the file.

    Returns:
        File contents as a string (truncated to 500 lines).
    """
    path = Path(file_path)
    if not path.exists():
        return f"Error: File not found: {file_path}"
    try:
        lines = path.read_text().splitlines()
        return "\n".join(lines[:500])
    except Exception as e:
        return f"Error reading file: {e}"
