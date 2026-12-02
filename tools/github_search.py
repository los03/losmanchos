"""GitHub'da depo ara. Ihtiyac duydugun araci bulmak icin kullan."""
import subprocess
import json


def github_search(query: str, language: str = "", min_stars: int = 50, limit: int = 5) -> str:
    """GitHub'da depo ara.
    
    Args:
        query: arama terimi (ornek: "stock analysis terminal")
        language: dil filtresi (python, bash, "") 
        min_stars: minimum yildiz
        limit: maksimum sonuc
    """
    q = query
    if language:
        q += f" language:{language}"
    q += f" stars:>={min_stars}"
    
    try:
        r = subprocess.run(
            ["gh", "search", "repos", q, "--limit", str(limit),
             "--json", "fullName,description,stargazersCount,language,updatedAt"],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0:
            return f"gh search hata: {r.stderr[:200]}"
        repos = json.loads(r.stdout)
        if not repos:
            return f"'{query}' icin depo bulunamadi"
        
        lines = [f"## GitHub: '{query}' icin {len(repos)} depo"]
        for repo in repos:
            lines.append(
                f"- **{repo.get('fullName', repo.get('nameWithOwner', '?'))}** ⭐{repo.get('stargazersCount', 0)} "
                f"({repo.get('language', '?')})\n"
                f"  {repo.get('description', '')[:150]}"
            )
        return "\n".join(lines)
    except FileNotFoundError:
        return "gh komutu yok. 'pkg install gh' ile kur."
    except Exception as e:
        return f"hata: {e}"


def github_readme(repo: str, max_chars: int = 3000) -> str:
    """Bir deponun README'sini oku.
    
    Args:
        repo: "kullanici/depo" formati (ornek: "cli/cli")
        max_chars: maksimum karakter
    """
    try:
        # gh repo view readme desteklemiyor, body kullan
        r = subprocess.run(
            ["gh", "repo", "view", repo, "--json", "name,description,stargazersCount,licenseInfo,url"],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0:
            return f"gh view hata: {r.stderr[:200]}"
        data = json.loads(r.stdout)
        
        # README'yi ayrica API ile cek
        readme = ""
        try:
            import urllib.request
            _readme_url = f"https://api.github.com/repos/{repo}/readme"
            _req = urllib.request.Request(_readme_url, headers={
                "User-Agent": "losmanchos",
                "Accept": "application/vnd.github.v3.raw",
            })
            # Token varsa ekle
            try:
                from tools.auth import find_github_token
                _tok = find_github_token()
                if _tok:
                    _req.add_header("Authorization", f"Bearer {_tok}")
            except Exception:
                pass
            with urllib.request.urlopen(_req, timeout=15) as resp:
                readme = resp.read().decode("utf-8", errors="replace")[:max_chars]
        except Exception as e:
            readme = f"(README cekilemedi: {e})"
        
        lic = (data.get("licenseInfo") or {}).get("name", "?")
        return (
            f"## {repo} ({data.get('stargazersCount', 0)} yildiz, lisans: {lic})\n"
            f"{data.get('description', '')}\n"
            f"URL: {data.get('url', '')}\n\n"
            f"### README (ilk {max_chars} char)\n{readme}"
        )
    except Exception as e:
        return f"hata: {e}"
