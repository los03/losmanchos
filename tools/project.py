"""Proje yönetimi — her görev için ayrı klasör."""

import shutil
import time
from pathlib import Path
from typing import Optional

from config import CONFIG


def create_project(name: str) -> dict:
    """Yeni proje klasörü oluştur."""
    # Güvenli isim
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in name)[:50]
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    project_name = f"{safe_name}_{timestamp}"

    project_dir = CONFIG.projects_dir / project_name
    project_dir.mkdir(parents=True, exist_ok=True)

    # Alt klasörler
    (project_dir / "decompiled").mkdir(exist_ok=True)
    (project_dir / "modified").mkdir(exist_ok=True)
    (project_dir / "output").mkdir(exist_ok=True)

    return {
        "name": project_name,
        "path": project_dir,
        "source": None,
    }


def import_file(project: dict, source_path: str) -> Optional[Path]:
    """Dosyayı projeye kopyala."""
    src = Path(source_path)
    if not src.exists():
        return None

    # Projeye kopyala
    dest = project["path"] / f"source{src.suffix}"
    shutil.copy2(src, dest)
    project["source"] = dest

    return dest


def list_projects() -> list:
    """Tüm projeleri listele."""
    if not CONFIG.projects_dir.exists():
        return []
    return sorted(CONFIG.projects_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)


def cleanup_old_projects(days: int = 7):
    """Eski projeleri sil."""
    cutoff = time.time() - (days * 86400)
    for p in CONFIG.projects_dir.iterdir():
        if p.is_dir() and p.stat().st_mtime < cutoff:
            try:
                shutil.rmtree(p)
            except Exception:
                pass
