"""Log rotation — 1MB üzeri otomatik yedekle."""

import shutil
from pathlib import Path

from config import CONFIG


MAX_SIZE = 1_048_576  # 1MB
MAX_BACKUPS = 5


def rotate_if_needed(log_file: Path = None) -> bool:
    log_file = log_file or (CONFIG.log_dir / "losmanchos.log")
    if not log_file.exists():
        return False
    try:
        if log_file.stat().st_size < MAX_SIZE:
            return False
    except Exception:
        return False

    for i in range(MAX_BACKUPS - 1, 0, -1):
        old = log_file.with_suffix(f".log.{i}")
        new = log_file.with_suffix(f".log.{i+1}")
        if old.exists():
            try:
                old.rename(new)
            except Exception:
                pass

    try:
        shutil.move(str(log_file), str(log_file.with_suffix(".log.1")))
    except Exception:
        pass
    return True


def cleanup_old_backups(log_file: Path = None):
    log_file = log_file or (CONFIG.log_dir / "losmanchos.log")
    for i in range(MAX_BACKUPS + 1, MAX_BACKUPS + 5):
        old = log_file.with_suffix(f".log.{i}")
        if old.exists():
            try:
                old.unlink()
            except Exception:
                pass
