import re
import urllib.parse
from typing import List

import httpx


def search(query: str, max_results: int = 5) -> List[dict]:
    """DuckDuckGo HTML'den basit arama."""
    if not query:
        return []
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    headers = {"User-Agent": "Mozilla/5.0 (Android 14; Termux)"}
    try:
        r = httpx.get(url, headers=headers, timeout=15, follow_redirects=True)
        r.raise_for_status()
    except Exception:
        return []

    results = []
    pattern = re.compile(
        r'<a[^>]+class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?'
        r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
        re.DOTALL
    )
    for m in pattern.finditer(r.text):
        href, title, snippet = m.groups()
        title = re.sub(r"<[^>]+>", "", title).strip()
        snippet = re.sub(r"<[^>]+>", "", snippet).strip()
        results.append({"title": title, "url": href, "snippet": snippet})
        if len(results) >= max_results:
            break
    return results


def format_results(results: List[dict]) -> str:
    if not results:
        return "(sonuç yok)"
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. {r['title']}\n   {r['url']}\n   {r['snippet'][:150]}")
    return "\n\n".join(lines)
