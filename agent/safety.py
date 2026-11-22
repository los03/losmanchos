import re
from pathlib import Path

from config import CONFIG


FORBIDDEN = [
    (r"\bsudo\b", "sudo yasak"),
    (r"\bsu\b", "su yasak"),
    (r"\bmount\b", "mount yasak"),
    (r"\bumount\b", "umount yasak"),
    (r"\breboot\b", "reboot yasak"),
    (r"\bshutdown\b", "shutdown yasak"),
    (r"\bpm\s+(uninstall|disable|clear)\b", "pm yasak"),
    (r"\brm\s+(-[rf]+\s+)?(/|/\*|~|~/\*|\$HOME|/sdcard|/system|/data)(\s|$)", "kritik silme"),
    (r"\bdd\s+.*of=/dev/(block|sd|mmc)", "dd cihaz yasak"),
    (r"\bmkfs\.", "mkfs yasak"),
    (r"\bfind\s+/\s", "find / yasak (çok yavaş)"),
    # (r"\bfind\s+\.\s", "find . yasak (yanlış dizin)"),  # kaldirildi: evrim icin gerekli
    (r">\s*/dev/(block|sd|mmc)", "/dev yazma yasak"),
    (r":\(\)\s*\{.*:\|:&", "fork bomb"),
    (r"\bchmod\s+-R\s+000\s+/", "chmod 000 / yasak"),
    (r"\bchown\s+-R\s+.*\s+/(\s|$)", "chown / yasak"),
    (r"(?:^|[|;&]\s*)adb\s", "adb yasak (Termux'ta çalışmaz)"),
]

APPROVAL_REQUIRED = [
    (r"\brm\s", "Dosya silme"),
    (r"\bmv\s", "Dosya taşıma"),
    (r"\bapt\s+install\b", "Paket kurulumu"),
    (r"\bpkg\s+install\b", "Paket kurulumu"),
    (r"\bpip\s+install\b", "Python paket kurulumu"),
    # Sadece gerçek dosya yazma (2> / 2>&1 hariç)
    (r"(?<![0-9&])>\s*(?!/dev/)\S+", "Dosyaya yazma"),
]


_EVOLUTION_MODE = {"active": False}


def set_evolution_mode(active: bool):
    """Ajan kendi kodunu düzenlerken çağrılır."""
    _EVOLUTION_MODE["active"] = active


def is_evolution_mode() -> bool:
    return _EVOLUTION_MODE["active"]


def check(command: str) -> tuple:
    """Komut güvenli mi?"""
    for pattern, reason in FORBIDDEN:
        if re.search(pattern, command):
            return False, f"Yasak: {reason}"

    # Evrim modu: base_dir'e yazma serbest
    if not is_evolution_mode() and _writes_outside(command):
        return False, "Yasak: work_dir dışına yazma"

    # Evrim modunda bile: kendi kodunu rm -rf ile silme
    if is_evolution_mode():
        base_str = str(CONFIG.base_dir)
        if re.search(r"\brm\s+-rf?\s+" + re.escape(base_str), command):
            return False, "Yasak: kendi kodunu silme"
        if re.search(r"\brm\s+-rf?\s+\.(\s|$)", command):
            return False, "Yasak: cwd silme"

    return True, ""


def needs_approval(command: str) -> tuple:
    """Komut onay gerektiriyor mu?"""
    for pattern, reason in APPROVAL_REQUIRED:
        if re.search(pattern, command):
            return True, reason
    return False, ""


_HEREDOC_RE = re.compile(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")
# Gövdesi çalıştırılan heredoc'lar (sh/python/node'a beslenen) KORUNUR: gövde kod, veri değil.
_HEREDOC_EXEC = re.compile(r"\|\s*(sh|bash|zsh|python\S*|node|perl|ruby|eval|xargs)\b|"
                           r"\b(sh|bash|zsh|python\S*|node|perl|ruby)\s+(-\s*)?<<")


def _strip_heredoc_bodies(command: str) -> str:
    """cat/tee ile DOSYAYA YAZILAN heredoc gövdesini (düz veri: HTML/JS/CSS) çıkar.
    Gövdedeki '> //yorum' gibi metinler yönlendirme sanılmasın. Başlık satırı
    (cat > hedef << EOF) olduğu gibi kalır -> hedef yine denetlenir."""
    if "<<" not in command:
        return command
    out, skip_tag = [], None
    for line in command.split("\n"):
        if skip_tag is not None:
            if line.strip() == skip_tag:
                skip_tag = None
                out.append(line)
            continue
        out.append(line)
        m = _HEREDOC_RE.search(line)
        if m and re.search(r"\b(cat|tee)\b", line) and not _HEREDOC_EXEC.search(line):
            skip_tag = m.group(2)
    return "\n".join(out)


def _writes_outside(command: str) -> bool:
    command = _strip_heredoc_bodies(command)
    work = str(CONFIG.work_dir.resolve())
    backup = str(CONFIG.backup_dir.resolve())
    base = str(CONFIG.base_dir.resolve())

    for op in ("rm", "mv", "cp"):
        m = re.search(rf"\b{op}\s+((?:-[rf]+\s+)?)(\S+(?:\s+\S+)*)", command)
        if not m:
            continue
        args = m.group(2).split()
        targets = args if op == "rm" else args[-1:]
        for t in targets:
            t = t.strip("'\"")
            if t.startswith("-"):
                continue
            try:
                p = Path(t).resolve() if t.startswith("/") else (CONFIG.work_dir / t).resolve()
                ps = str(p)
                if not (ps.startswith(work) or ps.startswith(backup) or ps.startswith(base)):
                    if t.startswith("/") or ".." in t:
                        return True
            except Exception:
                pass

    for m in re.finditer(r">\s*(\S+)", command):
        t = m.group(1).strip("'\"")
        if t.startswith("/dev/"):
            continue
        try:
            p = Path(t).resolve() if t.startswith("/") else (CONFIG.work_dir / t).resolve()
            ps = str(p)
            if not (ps.startswith(work) or ps.startswith(backup) or ps.startswith(base)):
                if t.startswith("/") or ".." in t:
                    return True
        except Exception:
            pass
    return False
