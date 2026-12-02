"""Strateji ogrenme — basarili stratejileri kaydet, sonraki gorevde kullan."""
import json
import time
import logging
from pathlib import Path

from config import CONFIG

log = logging.getLogger("los.strategy")


class StrategyMemory:
    """Basarili stratejileri kaydet. Bir sonraki benzer gorevde LLM'e goster."""

    def __init__(self):
        self.file = CONFIG.state_dir / "strategies.json"
        self.data = self._load()

    def _load(self) -> dict:
        if self.file.exists():
            try:
                return json.loads(self.file.read_text())
            except Exception:
                pass
        return {"strategies": []}

    def _save(self):
        try:
            self.file.write_text(json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception as e:
            log.warning(f"Strategy yazma: {e}")

    def record(self, task: str, plan: list, commands: list, success: bool):
        """Bir gorevin stratejisini kaydet (sadece basariliysa)."""
        if not success or not task:
            return
        # Ilk 3 komut strateji olarak
        strategy = {
            "ts": time.time(),
            "task": task[:200],
            "plan": plan[:5],
            "commands": commands[:5],
            "uses": 1,
        }
        # Ayni gorev varsa uses++
        for s in self.data["strategies"]:
            if s.get("task") == strategy["task"]:
                s["uses"] = s.get("uses", 1) + 1
                s["ts"] = time.time()
                self._save()
                return
        self.data["strategies"].append(strategy)
        self.data["strategies"] = self.data["strategies"][-50:]
        self._save()

    def find_similar(self, task: str) -> list:
        """Benzer gorevlerin stratejilerini dondur."""
        if not task:
            return []
        from agent.skillbook import _stems   # Türkçe ek/İ-I uyumlu kök eşleme ('dosyaları' ~ 'dosya')
        task_words = {w for w in _stems(task) if len(w) > 3}
        hits = []
        for s in self.data["strategies"]:
            s_words = {w for w in _stems(s.get("task", "")) if len(w) > 3}
            if not s_words:
                continue
            inter = len(task_words & s_words)
            if inter >= 2:  # en az 2 ortak kelime
                hits.append((inter, s))
        hits.sort(key=lambda x: -x[0])
        return [h[1] for h in hits[:2]]

    def format_for_prompt(self, task: str) -> str:
        """LLM prompt'u icin formatla."""
        similar = self.find_similar(task)
        if not similar:
            return ""
        lines = ["\n## BENZER GOREVLERDE KULLANDIGIN STRATEJILER"]
        for s in similar:
            lines.append(f"- Gorev: {s.get('task', '')[:100]} (kullanim: {s.get('uses', 1)}x)")
            for c in s.get("commands", [])[:3]:
                lines.append(f"  * {c[:80]}")
        return "\n".join(lines) + "\n"


_STRATEGY = None


def get_strategy() -> StrategyMemory:
    global _STRATEGY
    if _STRATEGY is None:
        _STRATEGY = StrategyMemory()
    return _STRATEGY
