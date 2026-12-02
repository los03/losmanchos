import shutil
import time
import re
from pathlib import Path
from typing import List

from config import CONFIG


def should_backup(path: Path) -> bool:
    try:
        p = path.resolve()
    except Exception:
        return False
    if not p.exists():
        return False

    in_work = str(p).startswith(str(CONFIG.work_dir.resolve()))
    in_backup = str(p).startswith(str(CONFIG.backup_dir.resolve()))

    if not (in_work or in_backup):
        return True

    if p.is_dir():
        return False

    try:
        if p.stat().st_size > 1_048_576:
            return True
    except Exception:
        pass
    return False


def backup_path(path: Path) -> Path:
    ts = time.strftime("%Y%m%d_%H%M%S")
    dest = CONFIG.backup_dir / f"{ts}_{path.name}"
    n = 1
    while dest.exists():
        dest = CONFIG.backup_dir / f"{ts}_{n}_{path.name}"
        n += 1
    try:
        if path.is_file():
            shutil.copy2(path, dest)
        elif path.is_dir():
            shutil.copytree(path, dest)
    except Exception:
        pass
    return dest


DESTRUCTIVE_PATTERNS = [
    re.compile(r'\brm\s+(-[rf]+\s+)?(.+)'),
    re.compile(r'\bmv\s+(\S+)\s+(\S+)'),
    re.compile(r'>\s*(\S+)'),
]


def extract_targets(command: str) -> List[Path]:
    """Yıkıcı komuttan etkilenen dosya yollarını çıkar."""
    targets = []
    for pat in DESTRUCTIVE_PATTERNS:
        for m in pat.finditer(command):
            for g in m.groups():
                if not g or g.startswith("-"):
                    continue
                for t in g.split():
                    t = t.strip("'\"")
                    if not t or t.startswith("-"):
                        continue
                    try:
                        p = Path(t) if t.startswith("/") else (CONFIG.work_dir / t)
                        targets.append(p)
                    except Exception:
                        pass
    return targets


def auto_backup(command: str) -> List[str]:
    """Yıkıcı komut öncesi hedefleri yedekle. Yedeklenen yolları döner."""
    saved = []
    for target in extract_targets(command):
        if should_backup(target):
            dest = backup_path(target)
            if dest.exists():
                saved.append(str(dest))
    return saved


def list_backups() -> List[Path]:
    if not CONFIG.backup_dir.exists():
        return []
    return sorted(CONFIG.backup_dir.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)


def restore_latest(count: int = 1) -> str:
    backups = list_backups()[:count]
    if not backups:
        return "Yedek yok"
    restored = []
    for b in backups:
        name = b.name
        parts = name.split("_", 2)
        if len(parts) < 3:
            continue
        original_name = parts[-1]
        target = CONFIG.work_dir / original_name
        try:
            if b.is_file():
                shutil.copy2(b, target)
            elif b.is_dir():
                shutil.copytree(b, target, dirs_exist_ok=True)
            restored.append(str(target))
        except Exception as e:
            restored.append(f"HATA: {target} ({e})")
    return "Geri yüklendi:\n" + "\n".join(restored) if restored else "Hiçbir şey geri yüklenemedi"
