"""Hata traceback — son N komutu göster."""

import json
import time
from typing import Optional

from config import CONFIG


class Traceback:
    def __init__(self):
        self.file = CONFIG.state_dir / "traceback.json"
        self.data = self._load()

    def _load(self) -> list:
        if self.file.exists():
            try:
                return json.loads(self.file.read_text())
            except Exception:
                pass
        return []

    def _save(self):
        try:
            self.file.write_text(json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception:
            pass

    def add(self, command: str, output: str, ok: bool):
        self.data.append({
            "ts": time.time(),
            "time": time.strftime("%H:%M:%S"),
            "command": command[:200],
            "output": output[:500],
            "ok": ok,
        })
        self.data = self.data[-10:]
        self._save()

    def show(self, n: int = 10) -> str:
        if not self.data:
            return "(traceback boş)"
        lines = []
        for e in self.data[-n:]:
            icon = "✅" if e["ok"] else "❌"
            lines.append(f"{e['time']}  {icon}  {e['command'][:80]}")
            if not e["ok"]:
                lines.append(f"     → {e['output'][:100]}")
        return "\n".join(lines)


_TRACE: Optional[Traceback] = None


def get_trace() -> Traceback:
    global _TRACE
    if _TRACE is None:
        _TRACE = Traceback()
    return _TRACE
