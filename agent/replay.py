import json
import time
from typing import Optional, List

from config import CONFIG


class Replay:
    def __init__(self):
        self.file = CONFIG.state_dir / "replay.json"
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

    def save(self, task: str, plan: List[str], commands: List[str]):
        if not task:
            return
        self.data.append({
            "id": len(self.data) + 1,
            "task": task[:200],
            "plan": plan,
            "commands": commands[:50],
            "ts": time.time(),
            "date": time.strftime("%Y-%m-%d %H:%M"),
        })
        self.data = self.data[-50:]
        self._save()

    def list(self) -> list:
        return self.data

    def get(self, idx: int) -> Optional[dict]:
        if 1 <= idx <= len(self.data):
            return self.data[idx - 1]
        return None

    def clear(self):
        self.data = []
        self._save()


_REPLAY: Optional[Replay] = None


def get_replay() -> Replay:
    global _REPLAY
    if _REPLAY is None:
        _REPLAY = Replay()
    return _REPLAY
