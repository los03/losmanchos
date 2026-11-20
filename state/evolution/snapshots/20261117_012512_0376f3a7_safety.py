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
    # find . artik serbest (cwd = work_dir)
    (r">\s*/dev/(block|sd|mmc)", "/dev yazma yasak"),
    (r":\(\)\s*\{.*:\|:&", "fork bomb"),
    (r"\bchmod\s+-R\s+000\s+/", "chmod 000 / yasak"),
    (r"\bchown\s+-R\s+.*\s+/(\s|$)", "chown / yasak"),
    (r"(?:^|[|;&]\s*)adb\s", "adb yasak (Termux'ta çalışmaz)"),
    (r">\s*/tmp/", "Termux'ta /tmp yazilamaz, $TMPDIR veya ~/.cache kullan"),
    (r">>\s*/tmp/", "Termux'ta /tmp yazilamaz, $TMPDIR veya ~/.cache kullan"),
    (r"\bcurl\s+[^|]*\s-o\s+/tmp/", "Termux'ta /tmp yazilamaz, $TMPDIR kullan"),
    (r"\bwget\s+[^|]*\s-O\s+/tmp/", "Termux'ta /tmp yazilamaz, $TMPDIR kullan"),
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


def _writes_outside(command: str) -> bool:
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


