import json
import time
from typing import Optional

from config import CONFIG


class SessionState:
    def __init__(self):
        self.file = CONFIG.state_dir / "session_state.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.file.exists():
            try:
                return json.loads(self.file.read_text())
            except Exception:
                pass
        return {}

    def save(self, **kwargs):
        self.data.update(kwargs)
        self.data["updated_at"] = time.time()
        try:
            self.file.write_text(json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception:
            pass

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def clear(self):
        self.data = {}
        try:
            self.file.unlink(missing_ok=True)
        except Exception:
            pass

    def is_recoverable(self, max_age_seconds: int = 3600) -> bool:
        if not self.data.get("current_task"):
            return False
        age = time.time() - self.data.get("updated_at", 0)
        return age < max_age_seconds and self.data.get("current_step", 0) > 0

    def resume_info(self) -> str:
        task = self.data.get("current_task", "")
        step = self.data.get("current_step", 0)
        plan = self.data.get("plan", [])
        if not task:
            return ""
        plan_txt = "\n".join(f"  {i}. {s}" for i, s in enumerate(plan, 1))
        return f"Yarım kalmış görev: {task[:100]}\nAdım: {step}/{len(plan)}\nPlan:\n{plan_txt}"


_SESSION: Optional[SessionState] = None


def get_session() -> SessionState:
    global _SESSION
    if _SESSION is None:
        _SESSION = SessionState()
    return _SESSION
