import difflib
import hashlib
from pathlib import Path
from typing import Optional

from config import CONFIG


SNAP_DIR = CONFIG.state_dir / "snapshots"
SNAP_DIR.mkdir(parents=True, exist_ok=True)


def _snap_path(path: Path) -> Path:
    h = hashlib.md5(str(path.resolve()).encode()).hexdigest()[:12]
    return SNAP_DIR / f"{h}_{path.name}"


def snapshot(path: Path) -> bool:
    try:
        if not path.exists() or not path.is_file():
            return False
        snap = _snap_path(path)
        snap.write_bytes(path.read_bytes())
        return True
    except Exception:
        return False


def diff_since(path: Path, max_lines: int = 50) -> str:
    snap = _snap_path(path)
    if not snap.exists() or not path.exists():
        return ""
    try:
        old = snap.read_text(errors="replace").splitlines()
        new = path.read_text(errors="replace").splitlines()
    except Exception:
        return ""
    diff = list(difflib.unified_diff(old, new, fromfile=f"önce/{path.name}", tofile=f"sonra/{path.name}", lineterm=""))
    if not diff:
        return ""
    return "\n".join(diff[:max_lines])


def cleanup_old(max_age_days: int = 7):
    import time
    cutoff = time.time() - (max_age_days * 86400)
    for f in SNAP_DIR.glob("*"):
        try:
            if f.stat().st_mtime < cutoff:
                f.unlink()
        except Exception:
            pass
