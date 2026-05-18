"""Tavily-powered tools for searching vendor update signals."""

from __future__ import annotations

import json
from typing import Optional

from langchain_core.tools import tool
from tavily import TavilyClient


@tool
def search_vendor_updates(
    query: str,
    include_domains: Optional[list[str]] = None,
    time_range: Optional[str] = "month",
    max_results: int = 5,
    search_depth: str = "advanced",
    chunks_per_source: int = 3,
    include_raw_content: str = "markdown",
    exact_match: bool = False,
) -> str:
    """Search for recent vendor updates using Tavily Search.

    This tool is designed for multi-lane vendor monitoring: official website,
    docs, changelog/release notes, and general web discovery.

    Args:
        query: Short Tavily search query (keep under ~400 chars).
        include_domains: Optional domain filter for official/docs/changelog lanes.
        time_range: Relative date filter such as "day", "week", "month", "year".
        max_results: Maximum number of results to return.
        search_depth: Tavily search depth. Prefer "advanced" for precision.
        chunks_per_source: Relevant when search_depth is "advanced".
        include_raw_content: Whether to include full parsed page content.
        exact_match: Restrict quoted phrases in the query to exact matches.

    Returns:
        JSON string of simplified Tavily results with title, url, score,
        snippet content, and optional raw page content.
    """
    client = TavilyClient()
    kwargs: dict[str, object] = {
        "query": query[:400],
        "max_results": max_results,
        "search_depth": search_depth,
        "topic": "general",
        "include_raw_content": include_raw_content,
        "include_answer": False,
        "auto_parameters": False,
        "exact_match": exact_match,
    }
    if include_domains:
        kwargs["include_domains"] = include_domains
    if time_range:
        kwargs["time_range"] = time_range
    if search_depth == "advanced":
        kwargs["chunks_per_source"] = chunks_per_source

    results = client.search(**kwargs)
    simplified = [
        {
            "title": r.get("title"),
            "url": r.get("url"),
            "content": r.get("content"),
            "score": r.get("score"),
            "raw_content": r.get("raw_content"),
            "favicon": r.get("favicon"),
        }
        for r in results.get("results", [])
    ]
    return json.dumps(simplified, indent=2)
