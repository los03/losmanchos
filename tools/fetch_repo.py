"""GitHub deposunu indir, tools/<ad>/ dizinine ekle. LLM ihtiyac duydugunda kullanir.

Guvenlik: depo/hedef adi dogrulanir (yol atlatma yok), symlink ve depo disina cikan yollar
kopyalanmaz, lisans kapisi (sadece MIT/Apache/BSD/ISC/Unlicense/CC0), kaynak THIRD_PARTY.md'ye
islenir, statik tarama bulgulari rapora yazilir. Kod CALISTIRILMAZ; tools/<ad>/ otomatik yuklenmez.
"""
import re
import shutil
import subprocess
from pathlib import Path

from config import CONFIG

_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,60}$")


def _clone(repo: str, dest: Path) -> tuple:
    try:
        r = subprocess.run(["git", "clone", "--depth=1", f"https://github.com/{repo}.git", str(dest)],
                           capture_output=True, text=True, timeout=120)
    except Exception as e:
        return False, str(e)
    return r.returncode == 0, (r.stderr or "")[:200]


def _head_sha(repo_dir: Path) -> str:
    try:
        r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo_dir),
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip()[:40]
    except Exception:
        return ""


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except Exception:
        return False


def fetch_repo(repo: str, target_name: str = "", files: list = None) -> str:
    """GitHub deposunu indir, tools/ dizinine ekle.

    Args:
        repo: "kullanici/depo" formati (ornek: "ranaroussi/yfinance")
        target_name: hedef dizin adi (bos ise depo adi)
        files: indirilecek dosyalar listesi (bos ise README + *.py)
    """
    from agent.feature_transplant import detect_license, scan_safety

    if not isinstance(repo, str) or not _REPO_RE.match(repo):
        return f"❌ repo formati 'kullanici/depo' olmali: {repo}"
    user, name = repo.split("/", 1)
    target_name = target_name or name
    if not _NAME_RE.match(target_name):
        return f"❌ gecersiz hedef adi (harf/rakam/_/- olmali): {target_name}"

    tools_dir = CONFIG.base_dir / "tools"
    tools_dir.mkdir(exist_ok=True)
    tmp_dir = CONFIG.state_dir / "_tmp_repo"
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir, ignore_errors=True)

    ok, err = _clone(repo, tmp_dir)
    if not ok:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return f"❌ Clone basarisiz: {err}"

    try:
        spdx, allowed = detect_license(tmp_dir)
        if not allowed:
            return (f"❌ {repo}: lisans izinli degil/bilinmiyor ({spdx or 'LICENSE yok'}). "
                    "Sadece MIT/Apache-2.0/BSD/ISC/Unlicense/CC0 indirilir.")
        sha = _head_sha(tmp_dir)

        if files is None:
            files = []
            for f in tmp_dir.rglob("*"):
                if f.is_file() and f.suffix in (".py", ".md", ".txt"):
                    rp = f.relative_to(tmp_dir)
                    if (set(rp.parts[:-1]) & {".git", "__pycache__", "test", "tests", ".github"}
                            or rp.name.startswith("test_")):
                        continue
                    files.append(rp)
        if not files:
            return f"❌ {repo} icinde .py/.md dosya yok"

        dest_dir = tools_dir / target_name
        dest_dir.mkdir(exist_ok=True)

        imported, flagged = [], []
        for rel in list(files)[:20]:  # max 20 dosya
            rel = Path(str(rel))
            src = tmp_dir / rel
            # depo disina cikan yol / symlink / dizin: kopyalama
            if rel.is_absolute() or ".." in rel.parts or src.is_symlink() \
                    or not src.is_file() or not _inside(src, tmp_dir):
                continue
            if len(rel.parts) > 1 and not any(p in rel.parts[:-1] for p in ("src", "lib", name.lower())):
                continue
            dest = dest_dir / rel.name
            try:
                shutil.copy2(src, dest)
            except Exception:
                continue
            imported.append(str(dest.relative_to(CONFIG.base_dir)))
            if rel.suffix == ".py":
                try:
                    probs = scan_safety(src.read_text(encoding="utf-8", errors="replace"))
                except Exception:
                    probs = []
                if probs:
                    flagged.append(f"{rel.name}: " + "; ".join(probs[:3]))

        if not imported:
            return f"❌ {repo} indirilemedi"

        (dest_dir / "PROVENANCE.txt").write_text(
            f"repo: {repo}\ncommit: {sha}\nlisans: {spdx}\n"
            "Otomatik indirildi (tools/fetch_repo.py); incelenmeden calistirma.\n", encoding="utf-8")
        tp = CONFIG.base_dir / "THIRD_PARTY.md"
        entry = f"- `tools/{target_name}/` ← {repo} (lisans {spdx}, {sha[:10]})\n"
        old = tp.read_text(encoding="utf-8") if tp.exists() else "# Üçüncü taraf kod atıfları\n\n"
        if entry not in old:
            tp.write_text(old + entry, encoding="utf-8")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    try:
        from tools.registry import get_registry
        get_registry().reload()
    except Exception:
        pass

    out = (f"✅ {repo} ({spdx}) -> tools/{target_name}/ ({len(imported)} dosya, calistirilmadi)\n"
           + "\n".join(f"  - {f}" for f in imported[:10]))
    if flagged:
        out += ("\n⚠ Statik tarama bulgulari (calistirmadan once incele):\n"
                + "\n".join(f"  - {x}" for x in flagged[:8]))
    return out


def github_login_if_needed() -> str:
    """GitHub login gerekiyorsa yap."""
    from tools.auth import github_login, github_status
    st = github_status()
    if "Logged in" in st:
        return f"✅ Zaten login"
    return github_login()
