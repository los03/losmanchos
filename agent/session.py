import json
import time
from typing import Optional

from config import CONFIG


class SessionState:
    def __init__(self):
        self.file = CONFIG.state_dir / "session_state.json"
        self.data = self._load()

    def _ensure_dir(self):
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass

    def _load(self) -> dict:
        try:
            if self.file.exists():
                raw = self.file.read_text(encoding="utf-8")
                data = json.loads(raw)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def save(self, **kwargs):
        self.data.update(kwargs)
        self.data["updated_at"] = time.time()
        self._ensure_dir()
        try:
            self.file.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def get(self, key: str, default=None):
        return self.data.get(key, default)

    def clear(self):
        self.data = {}
        try:
            if self.file.exists():
                self.file.unlink()
        except Exception:
            pass

    def reset(self):
        """Testler için: belleği ve dosyayı tamamen sıfırla."""
        self.data = {}
        try:
            if self.file.exists():
                self.file.unlink()
        except Exception:
            pass

    def is_recoverable(self, max_age_seconds: int = 3600) -> bool:
        task = self.data.get("current_task")
        if not task:
            return False
        try:
            step = int(self.data.get("current_step", 0) or 0)
        except (TypeError, ValueError):
            step = 0
        if step <= 0:
            return False
        updated = self.data.get("updated_at", 0)
        try:
            age = time.time() - float(updated)
        except (TypeError, ValueError):
            return False
        return age < max_age_seconds

    def resume_info(self) -> str:
        task = self.data.get("current_task", "")
        step = self.data.get("current_step", 0)
        plan = self.data.get("plan", []) or []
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


def reset_session() -> SessionState:
    """Singleton'ı sıfırlar; testlerde izolasyon için kullanılır."""
    global _SESSION
    if _SESSION is not None:
        _SESSION.reset()
    _SESSION = None
    return get_session()
