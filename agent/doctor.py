# -*- coding: utf-8 -*-
"""Kurulum/sağlık tanısı (Hermes 'doctor' esinli): `python -m agent.doctor [--net]` veya sohbette /doktor.

Varsayılan ÇEVRİMDIŞI ve yan etkisiz (bellek/gözlem DB'sine yazmaz; yalnız state/ yazılabilirliğini sınar).
--net: LLM sunucusunun DNS çözümlemesini de dener. Token içeriği ASLA yazdırılmaz.
Seviyeler: ok | uyari | hata | atlandi. Herhangi bir 'hata' varsa çıkış kodu 1.
"""
from __future__ import annotations

import importlib
import socket
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

from config import CONFIG

ICON = {"ok": "✓", "uyari": "⚠", "hata": "✗", "atlandi": "–"}
REQUIRED_TOOLS = ("memory_manage", "session_search", "cron_manage")


def _git(*args, timeout=10):
    try:
        r = subprocess.run(["git", *args], cwd=str(CONFIG.base_dir), capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "").strip()
    except (OSError, subprocess.TimeoutExpired):
        return None, ""


def _in_git() -> bool:
    rc, out = _git("rev-parse", "--is-inside-work-tree")
    return rc == 0 and out == "true"


def check_python():
    v = sys.version_info
    if v < (3, 10):
        return "hata", f"Python {v.major}.{v.minor} < 3.10"
    return "ok", f"Python {v.major}.{v.minor}.{v.micro}"


def check_deps():
    missing, soft = [], []
    for mod in ("httpx", "requests", "yaml", "pytest"):
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    try:
        importlib.import_module("rich")
    except ImportError:
        soft.append("rich")
    if missing:
        return "hata", "eksik: " + ", ".join(missing) + " (pip install -r requirements.txt)"
    if soft:
        return "uyari", "isteğe bağlı eksik: " + ", ".join(soft)
    return "ok", "bağımlılıklar yüklü"


def check_state_dir():
    d = CONFIG.state_dir
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".doctor_probe"
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
    except OSError as e:
        return "hata", f"{d} yazılamıyor: {e}"
    return "ok", f"{d} yazılabilir"


def check_token():
    p = CONFIG.state_dir / "token"
    if not p.exists():
        return "uyari", "state/token yok (LOS_PROVIDER=local ise gerekmez)"
    try:
        if not p.read_text(encoding="utf-8").strip():
            return "hata", "state/token boş"
        mode = p.stat().st_mode & 0o777
    except OSError as e:
        return "hata", f"state/token okunamadı: {e}"
    if mode & 0o077:
        return "uyari", f"state/token izni {oct(mode)} — chmod 600 önerilir"
    return "ok", "state/token var (izin 600)"


def check_git_remote_secret():
    if not _in_git():
        return "atlandi", "git deposu değil"
    from agent.curated_memory import SECRET_RX
    rc, out = _git("config", "--get-regexp", r"^remote\..*\.url$")
    if rc is None:
        return "atlandi", "git çalıştırılamadı"
    for line in out.splitlines():
        url = line.split(None, 1)[-1]
        u = urlparse(url)
        if SECRET_RX.search(url) or (u.password is not None) or (u.username and u.scheme in ("http", "https") and "@" in u.netloc and ":" in u.netloc.split("@")[0]):
            return "hata", "remote URL'sinde gömülü kimlik bilgisi var → git remote set-url origin <token'sız-url>"
    return "ok", "remote URL'lerinde gömülü kimlik bilgisi yok"


def check_gitignore():
    if not _in_git():
        return "atlandi", "git deposu değil"
    rc, _ = _git("check-ignore", "-q", "state/token")
    if rc is None:
        return "atlandi", "git çalıştırılamadı"
    return ("ok", "state/token .gitignore'da") if rc == 0 else ("hata", "state/token .gitignore'da DEĞİL (sızıntı riski)")


def check_memory():
    from agent import curated_memory as cm
    bits = []
    for t in ("memory", "user"):
        items = cm.entries(t)
        used = len(cm.ENTRY_SEP.join(items))
        bits.append(f"{t} {used}/{cm.LIMITS[t]}")
        if used > cm.LIMITS[t]:
            return "uyari", f"{t} belleği sınırı aşmış ({used}/{cm.LIMITS[t]})"
    return "ok", "bellek " + ", ".join(bits)


def check_context_files():
    from agent import context_files
    blk = context_files.prompt_block()
    if "ENGELLENDİ" in blk:
        return "uyari", blk.splitlines()[-1][:120]
    name, text = context_files.load()
    return "ok", (f"{name} yüklü ({len(text)} kr)" if name and text else "bağlam dosyası yok (isteğe bağlı)")


def check_cron():
    from agent import cron
    jobs = cron.load_jobs()
    bad, pending = [], 0
    for j in jobs:
        try:
            cron.parse(j.get("spec", ""))
        except ValueError as e:
            bad.append(f"{j.get('id')}: {e}")
        if not j.get("enabled"):
            pending += 1
    if bad:
        return "hata", "geçersiz zamanlama: " + "; ".join(bad)[:150]
    if pending:
        return "uyari", f"{pending} iş kapalı/onay bekliyor (python -m agent.cron list)"
    return "ok", f"{len(jobs)} zamanlanmış iş"


def check_tools():
    import tools.registry as tr
    names = {t["name"] for t in tr.ToolRegistry().list_tools(respect_toolsets=False)}
    miss = [t for t in REQUIRED_TOOLS if t not in names]
    if not names:
        return "hata", "araç kaydı boş"
    if miss:
        return "hata", "eksik araç: " + ", ".join(miss)
    return "ok", f"{len(names)} araç yüklü"


def check_toolsets():
    import os
    from agent import toolsets
    raw = os.environ.get(toolsets.ENV_VAR, "")
    try:
        active = toolsets.resolve(raw)
    except toolsets.ToolsetError as e:
        return "hata", f"{toolsets.ENV_VAR} geçersiz (hiç araç görünmez!): {e}"[:200]
    if active is None:
        return "ok", f"kısıtsız ({len(toolsets.TOOLSETS)} küme tanımlı)"
    return "uyari", f"{toolsets.ENV_VAR}={raw}: {len(active)} araç açık, gerisi kapalı"


def check_skills():
    from agent import skillbook
    idx = skillbook.index()
    n = max(0, len(idx.splitlines()) - 1) if idx else 0
    return ("ok", f"{n} skill") if n else ("uyari", "kullanılabilir skill yok")


def check_codemap():
    return ("ok", "CODEMAP.md var") if (CONFIG.base_dir / "CODEMAP.md").exists() else \
        ("uyari", "CODEMAP.md yok (python -m agent.codegraph build)")


def check_context_pack():
    from agent import context_pack
    context_pack.reset_stats()
    context_pack.for_task("doktor denetimi")
    fails = {k: v for k, v in context_pack.stats().items() if v}
    return ("hata", f"bağlam paketi parçaları sessizce düşüyor: {fails}") if fails else ("ok", "bağlam paketi sağlam")


def check_net():
    host = urlparse(CONFIG.api_base).hostname or ""
    try:
        socket.getaddrinfo(host, 443)
    except OSError as e:
        return "hata", f"{host} çözümlenemedi: {e}"
    return "ok", f"{host} çözümlendi"


CHECKS = (
    ("python", check_python), ("bağımlılıklar", check_deps), ("state dizini", check_state_dir),
    ("token", check_token), ("git remote", check_git_remote_secret), ("gitignore", check_gitignore),
    ("kalıcı bellek", check_memory), ("bağlam dosyası", check_context_files), ("cron", check_cron),
    ("araçlar", check_tools), ("toolset", check_toolsets), ("skill'ler", check_skills), ("kod grafı", check_codemap),
    ("bağlam paketi", check_context_pack),
)


def run_checks(net: bool = False) -> list[tuple[str, str, str]]:
    checks = list(CHECKS) + ([("ağ", check_net)] if net else [])
    out = []
    for name, fn in checks:
        try:
            level, detail = fn()
        except Exception as e:                      # bir denetim patlarsa diğerleri sürsün
            level, detail = "hata", f"denetim istisnası: {type(e).__name__}: {e}"
        out.append((name, level, detail))
    return out


def format_report(results) -> str:
    lines = [f"{ICON[lv]} {name}: {detail}" for name, lv, detail in results]
    cnt = {k: sum(1 for _, lv, _ in results if lv == k) for k in ICON}
    lines.append(f"\nÖzet: {cnt['ok']} ok, {cnt['uyari']} uyarı, {cnt['hata']} hata, {cnt['atlandi']} atlandı")
    return "\n".join(lines)


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else list(argv)
    res = run_checks(net="--net" in a)
    print(format_report(res))
    return 1 if any(lv == "hata" for _, lv, _ in res) else 0


if __name__ == "__main__":
    sys.exit(main())
