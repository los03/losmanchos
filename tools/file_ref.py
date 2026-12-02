"""Dosya referansı — /file komutu için."""

from pathlib import Path


def read_file(path: str, max_lines: int = 200) -> str:
    """Dosyayı oku, ilk N satırı döndür."""
    p = Path(path) if path.startswith("/") else (Path.cwd() / path)
    if not p.exists():
        return f"❌ Dosya yok: {p}"
    if p.is_dir():
        items = list(p.iterdir())[:20]
        return f"📁 Dizin: {p}\n" + "\n".join(f"  {x.name}" for x in items)
    try:
        text = p.read_text(errors="replace")
        lines = text.split("\n")
        if len(lines) > max_lines:
            text = "\n".join(lines[:max_lines]) + f"\n... ({len(lines) - max_lines} satır daha)"
        return f"📄 {p.name} ({p.stat().st_size} bayt):\n{text[:3000]}"
    except Exception as e:
        return f"❌ Okuma hatası: {e}"


def file_info(path: str) -> dict:
    """Dosya hakkında bilgi."""
    p = Path(path) if path.startswith("/") else (Path.cwd() / path)
    if not p.exists():
        return {"exists": False}
    return {
        "exists": True,
        "name": p.name,
        "size": p.stat().st_size,
        "is_dir": p.is_dir(),
        "suffix": p.suffix,
    }
