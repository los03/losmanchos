"""GitHub deposunu indir, tools/ dizinine ekle. LLM ihtiyac duydugunda kullanir."""
import os
import subprocess
from pathlib import Path

from config import CONFIG


def fetch_repo(repo: str, target_name: str = "", files: list = None) -> str:
    """GitHub deposunu indir, tools/ dizinine ekle.
    
    Args:
        repo: "kullanici/depo" formati (ornek: "ranaroussi/yfinance")
        target_name: hedef dosya adi (bos ise depo adi)
        files: indirilecek dosyalar listesi (bos ise README + *.py)
    """
    if "/" not in repo:
        return f"❌ repo formati 'kullanici/depo' olmali: {repo}"

    user, name = repo.split("/", 1)
    if not target_name:
        target_name = name
    
    tools_dir = CONFIG.base_dir / "tools"
    tools_dir.mkdir(exist_ok=True)
    
    # Oncelikle depoyu gecici bir yere klonla
    tmp_dir = CONFIG.state_dir / "_tmp_repo"
    if tmp_dir.exists():
        import shutil
        shutil.rmtree(tmp_dir)
    
    try:
        r = subprocess.run(
            ["git", "clone", "--depth=1", f"https://github.com/{repo}.git", str(tmp_dir)],
            capture_output=True, text=True, timeout=120,
        )
        if r.returncode != 0:
            return f"❌ Clone basarisiz: {r.stderr[:200]}"
    except Exception as e:
        return f"❌ Clone hata: {e}"
    
    # README ve .py dosyalarini bul
    if files is None:
        files = []
        for f in tmp_dir.rglob("*"):
            if f.is_file() and f.suffix in (".py", ".md", ".txt"):
                if any(p in str(f) for p in (".git/", "__pycache__", "test", "tests", ".github")):
                    continue
                files.append(f.relative_to(tmp_dir))
    
    if not files:
        return f"❌ {repo} icinde .py/.md dosya yok"
    
    # Hedef dizin
    dest_dir = tools_dir / target_name
    dest_dir.mkdir(exist_ok=True)
    
    imported = []
    for rel in files[:20]:  # max 20 dosya
        src = tmp_dir / rel
        if not src.exists():
            continue
        # Sadece ilk seviye .py dosyalari veya README
        if "/" in str(rel) and "src/" not in str(rel):
            # alt klasor icindeyse ama src/ degilse atla
            parts = str(rel).split("/")
            if len(parts) > 1 and not any(p in parts[:-1] for p in ("src", "lib", name.lower())):
                continue
        dest = dest_dir / rel.name
        try:
            import shutil
            shutil.copy2(src, dest)
            imported.append(str(dest.relative_to(CONFIG.base_dir)))
        except Exception:
            pass
    
    # Temizle
    import shutil
    shutil.rmtree(tmp_dir, ignore_errors=True)
    
    if not imported:
        return f"❌ {repo} indirilemedi"
    
    # Registry'yi yenile
    try:
        from tools.registry import get_registry
        get_registry().reload()
    except Exception:
        pass
    
    return (
        f"✅ {repo} -> tools/{target_name}/ ({len(imported)} dosya)\n"
        + "\n".join(f"  - {f}" for f in imported[:10])
    )


def github_login_if_needed() -> str:
    """GitHub login gerekiyorsa yap."""
    from tools.auth import github_login, github_status
    st = github_status()
    if "Logged in" in st:
        return f"✅ Zaten login"
    return github_login()
