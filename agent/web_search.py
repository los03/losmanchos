"""Internet aramasi — GitHub, Wikipedia, DuckDuckGo."""

import json
import time
import urllib.request
import urllib.parse
import re
from typing import Optional


def _http_get(url: str, timeout: int = 10, retries: int = 2) -> Optional[str]:
    """GET. Gecici ag/proxy hatasinda kisa beklemeyle retries kez yeniden dener.
    (Tek seferlik hata search_web'i bos donduruyordu; Wikipedia'da kesin sonuc olan
    sorgular bile 'sonuc yok' veriyordu — retry bunu cozer.)"""
    for i in range(max(1, retries + 1)):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "losmanchos-evolution/1.0",
                "Accept": "application/json",
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception:
            if i < retries:
                time.sleep(0.6 * (i + 1))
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
    """Wikipedia API + DuckDuckGo Lite fallback."""
    # 1) Wikipedia API
    try:
        wiki_url = (
            "https://tr.wikipedia.org/w/api.php?"
            "action=query&list=search&srsearch=" + urllib.parse.quote(query) +
            "&format=json&srlimit=" + str(max_results)
        )
        raw = _http_get(wiki_url, timeout=10)
        if raw:
            data = json.loads(raw)
            items = data.get("query", {}).get("search", [])
            if items:
                lines = [f"### Wikipedia: {query}"]
                for it in items[:max_results]:
                    title = it.get("title", "")
                    snippet = re.sub(r"<[^>]+>", "", it.get("snippet", ""))[:200]
                    lines.append(f"- {title}: {snippet}")
                return "\n".join(lines)
    except Exception:
        pass

    # 2) DuckDuckGo Lite
    raw = _http_get(
        "https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(query),
        timeout=10,
    )
    if raw:
        # DDG lite HTML'i degisebilir: once result-link sinifi, sonra genel http baglanti yedegi.
        results = re.findall(
            r'<a[^>]*class="result-link"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            raw, re.S,
        ) or re.findall(
            r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', raw, re.S,
        )
        results = [(h, re.sub(r"<[^>]+>", "", t).strip()) for h, t in results
                   if re.sub(r"<[^>]+>", "", t).strip()]
        if results:
            lines = [f"### Web: {query}"]
            for href, title in results[:max_results]:
                lines.append(f"- {title[:100]}: {href[:150]}")
            return "\n".join(lines)

    return f"(web'de '{query}' icin sonuc yok)"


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
