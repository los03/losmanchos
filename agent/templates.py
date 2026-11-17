import json
import re
import time
from typing import Optional, List

from config import CONFIG


class TemplateStore:
    def __init__(self):
        self.file = CONFIG.state_dir / "templates.json"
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

    def find_match(self, task: str) -> Optional[dict]:
        task_low = task.lower()
        best, best_score = None, 0
        for t in self.data:
            trigger = t.get("trigger", "").lower()
            if not trigger:
                continue
            try:
                if re.search(trigger, task_low):
                    score = len(trigger)
                    if score > best_score:
                        best_score = score
                        best = t
            except re.error:
                continue
        return best

    def save_template(self, task: str, plan: List[str]):
        if not task or not plan:
            return
        # Gecersiz planlari kaydetme (a, b gibi tek harfli cop)
        valid = [s for s in plan if len(s.strip()) >= 8 and not s.strip() in ("a", "b", "c", "d")]
        if len(valid) < 2:
            return
        plan = valid
        # Anlamsiz tetikleyicileri engelle
        bad_triggers = {"ciktisindaki", "çıktısındaki", "dosyalari", "dosyaları",
                        "listele", "goster", "göster", "yorumla", "bulunan"}
        key_words = " ".join(w for w in task.lower().split()[:3]
                             if len(w) > 3 and w not in bad_triggers)
        if not key_words or len(key_words) < 8:
            return
        trigger = "|".join(key_words.split()[:2])
        if trigger in bad_triggers:
            return

        for t in self.data:
            if t.get("trigger") == trigger:
                t["uses"] = t.get("uses", 0) + 1
                t["last_used"] = time.time()
                self._save()
                return

        self.data.append({
            "name": key_words.replace(" ", "_")[:30],
            "trigger": trigger,
            "plan": plan,
            "uses": 1,
            "created_at": time.time(),
            "last_used": time.time(),
        })
        self.data = self.data[-30:]
        self._save()

    def apply(self, template: dict) -> List[str]:
        return template.get("plan", [])


_TEMPLATES: Optional[TemplateStore] = None


def get_templates() -> TemplateStore:
    global _TEMPLATES
    if _TEMPLATES is None:
        _TEMPLATES = TemplateStore()
    return _TEMPLATES
