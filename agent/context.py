import json
import time
from pathlib import Path
from typing import Optional

from config import CONFIG


class Context:
    def __init__(self):
        self.state_file = CONFIG.state_dir / "context.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text())
            except Exception:
                pass
        return {
            "current_dir": str(CONFIG.work_dir),
            "last_command": "", "last_block": "", "last_output": "", "last_error": "",
            "recent_files": [], "started_at": time.time(),
        }

    def save(self):
        try:
            self.state_file.write_text(json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception:
            pass

    def update_dir(self, new_dir: str):
        self.data["current_dir"] = new_dir
        self.save()

    def set_block(self, block: str):
        self.data["last_block"] = (block or "")[:5000]
        self.save()

    def set_command(self, cmd: str, output: str, ok: bool):
        self.data["last_command"] = cmd[:500]
        self.data["last_output"] = output[:1000] if ok else ""
        self.data["last_error"] = "" if ok else output[:500]
        try:
            for f in CONFIG.work_dir.iterdir():
                if f.is_file():
                    entry = {"name": f.name, "mtime": f.stat().st_mtime, "size": f.stat().st_size}
                    existing = [x for x in self.data["recent_files"] if x["name"] != f.name]
                    self.data["recent_files"] = (existing + [entry])[-10:]
        except Exception:
            pass
        self.save()

    def summary(self) -> str:
        lines = [f"- Mevcut dizin: {self.data.get('current_dir', CONFIG.work_dir)}"]
        if self.data.get("last_command"):
            lines.append(f"- Son komut: {self.data['last_command'][:100]}")
        if self.data.get("last_error"):
            lines.append(f"- Son hata: {self.data['last_error'][:100]}")
        recent = self.data.get("recent_files", [])[-3:]
        if recent:
            lines.append(f"- Son dosyalar: {', '.join(r['name'] for r in recent)}")
        return "\n".join(lines)


_CONTEXT: Optional[Context] = None


def get_context() -> Context:
    global _CONTEXT
    if _CONTEXT is None:
        _CONTEXT = Context()
    return _CONTEXT
