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
    (r"\bfind\s+\.\s", "find . yasak (yanlış dizin)"),
    (r">\s*/dev/(block|sd|mmc)", "/dev yazma yasak"),
    (r":\(\)\s*\{.*:\|:&", "fork bomb"),
    (r"\bchmod\s+-R\s+000\s+/", "chmod 000 / yasak"),
    (r"\bchown\s+-R\s+.*\s+/(\s|$)", "chown / yasak"),
    (r"\badb\s", "adb yasak (Termux'ta çalışmaz)"),
]

# Onay gerektiren tehlikeli komutlar
APPROVAL_REQUIRED = [
    (r"\brm\s", "Dosya silme"),
    (r"\bmv\s", "Dosya taşıma"),
    (r"\bapt\s+install\b", "Paket kurulumu"),
    (r"\bpkg\s+install\b", "Paket kurulumu"),
    (r"\bpip\s+install\b", "Python paket kurulumu"),
    (r">\s*\S+", "Dosyaya yazma"),
]


def check(command: str) -> tuple[bool, str]:
    """Komut güvenli mi? (Yasaklıları kontrol et)"""
    for pattern, reason in FORBIDDEN:
        if re.search(pattern, command):
            return False, f"Yasak: {reason}"
    if _writes_outside(command):
        return False, "Yasak: work_dir dışına yazma"
    return True, ""


def needs_approval(command: str) -> tuple[bool, str]:
    """Komut onay gerektiriyor mu?"""
    for pattern, reason in APPROVAL_REQUIRED:
        if re.search(pattern, command):
            return True, reason
    return False, ""


def _writes_outside(command: str) -> bool:
    work = str(CONFIG.work_dir.resolve())
    backup = str(CONFIG.backup_dir.resolve())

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
                if not (ps.startswith(work) or ps.startswith(backup)):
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
            if not (ps.startswith(work) or ps.startswith(backup)):
                if t.startswith("/") or ".." in t:
                    return True
        except Exception:
            pass
    return False
