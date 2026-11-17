"""Internet aramasi — GitHub, PyPI, DuckDuckGo."""

import json
import urllib.request
import urllib.parse
from typing import Optional


def _http_get(url: str, timeout: int = 10) -> Optional[str]:
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "losmanchos-evolution/1.0",
            "Accept": "application/json",
        })
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="replace")
    except Exception:
        return None


def search_github(query: str, language: str = "python", max_results: int = 5) -> str:
    q = urllib.parse.quote(f"{query} language:{language}")
    url = f"https://api.github.com/search/repositories?q={q}&sort=stars&per_page={max_results}"
    raw = _http_get(url)
    if not raw:
        return "(GitHub aramasi basarisiz)"
    try:
        data = json.loads(raw)
        items = data.get("items", [])[:max_results]
        if not items:
            return f"(GitHub'da '{query}' icin sonuc yok)"
        lines = [f"### GitHub: {query}"]
        for it in items:
            lines.append(
                f"- {it['full_name']} (★{it['stargazers_count']}): "
                f"{(it.get('description') or '')[:120]}"
            )
        return "\n".join(lines)
    except Exception as e:
        return f"(GitHub parse hata: {e})"


def search_web(query: str, max_results: int = 3) -> str:
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    raw = _http_get(url)
    if not raw:
        return "(web aramasi basarisiz)"
    import re
    results = re.findall(
        r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>',
        raw,
    )
    if not results:
        return f"(web'de '{query}' icin sonuc yok)"
    lines = [f"### Web: {query}"]
    for href, title in results[:max_results]:
        title = re.sub(r"<[^>]+>", "", title).strip()
        lines.append(f"- {title[:100]}: {href[:150]}")
    return "\n".join(lines)


def full_search(query: str) -> str:
    parts = [
        search_github(query),
        "",
        search_web(query),
    ]
    return "\n".join(parts)


if __name__ == "__main__":
    import sys
    q = sys.argv[1] if len(sys.argv) > 1 else "python terminal agent"
    print(full_search(q)[:2000])
