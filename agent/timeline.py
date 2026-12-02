import json
import time
from typing import Optional

from config import CONFIG


class Timeline:
    def __init__(self):
        self.file = CONFIG.state_dir / "timeline.json"
        self.events = self._load()

    def _load(self) -> list:
        if self.file.exists():
            try:
                return json.loads(self.file.read_text())
            except Exception:
                pass
        return []

    def add(self, kind: str, text: str):
        self.events.append({
            "ts": time.time(),
            "time": time.strftime("%H:%M:%S"),
            "kind": kind,
            "text": text[:300],
        })
        self.events = self.events[-200:]
        try:
            self.file.write_text(json.dumps(self.events, ensure_ascii=False, indent=2))
        except Exception:
            pass

    def show(self, n: int = 20) -> str:
        if not self.events:
            return "(timeline boş)"
        lines = []
        for e in self.events[-n:]:
            icon = {
                "user": "U", "plan": "P", "cmd": "C", "ok": "+",
                "err": "X", "reflect": "?", "done": "*",
            }.get(e["kind"], ".")
            lines.append(f"{e['time']}  [{icon}]  {e['text'][:120]}")
        return "\n".join(lines)

    def clear(self):
        self.events = []
        try:
            self.file.unlink(missing_ok=True)
        except Exception:
            pass


_TIMELINE: Optional[Timeline] = None


def get_timeline() -> Timeline:
    global _TIMELINE
    if _TIMELINE is None:
        _TIMELINE = Timeline()
    return _TIMELINE
