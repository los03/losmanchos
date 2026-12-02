import json
import time
from typing import Optional

from config import CONFIG


class Stats:
    def __init__(self):
        self.file = CONFIG.state_dir / "stats.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.file.exists():
            try:
                return json.loads(self.file.read_text())
            except Exception:
                pass
        return {
            "messages": 0, "tasks": 0, "completed": 0, "failed": 0,
            "tokens": 0, "commands": 0, "errors": 0,
            "commands_count": {}, "started_at": time.time(),
        }

    def _save(self):
        try:
            self.file.write_text(json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception:
            pass

    def inc(self, key: str, n: int = 1):
        self.data[key] = self.data.get(key, 0) + n
        self._save()

    def record_command(self, cmd: str):
        self.data["commands"] = self.data.get("commands", 0) + 1
        first = cmd.strip().split()[0] if cmd.strip() else "?"
        counts = self.data.setdefault("commands_count", {})
        counts[first] = counts.get(first, 0) + 1
        self._save()

    def summary(self) -> dict:
        d = self.data
        total = d.get("tasks", 0)
        done = d.get("completed", 0)
        rate = (done / total * 100) if total else 0
        top = sorted(d.get("commands_count", {}).items(), key=lambda x: -x[1])[:5]
        uptime = int(time.time() - d.get("started_at", time.time()))
        return {
            "messages": d.get("messages", 0),
            "tasks": total,
            "completed": done,
            "failed": d.get("failed", 0),
            "tokens": d.get("tokens", 0),
            "commands": d.get("commands", 0),
            "errors": d.get("errors", 0),
            "success_rate": round(rate, 1),
            "top_commands": top,
            "uptime_sec": uptime,
        }


_STATS: Optional[Stats] = None


def get_stats() -> Stats:
    global _STATS
    if _STATS is None:
        _STATS = Stats()
    return _STATS
