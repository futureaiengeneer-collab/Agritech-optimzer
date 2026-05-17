"""Optional DuckDuckGo snippets for research mode (same stack as api/index research)."""
from __future__ import annotations

from typing import List


def fetch_snippets(query: str, max_results: int = 6) -> str:
    try:
        from duckduckgo_search import DDGS
    except Exception:
        return ""

    lines: List[str] = []
    try:
        with DDGS() as ddgs:
            for i, result in enumerate(ddgs.text(query, max_results=max_results), start=1):
                title = result.get("title", "")
                body = (result.get("body", "") or "")[:320]
                href = result.get("href", "")
                lines.append(f"[{i}] {title}\n{body}\n{href}")
    except Exception:
        return ""
    return "\n\n".join(lines)
