"""Kod evrim hafızası — başarılı patch'ler, desenler."""

import json
import time
import logging
from typing import Optional

from config import CONFIG

log = logging.getLogger("los.code_memory")


class CodeMemory:
    def __init__(self):
        self.file = CONFIG.evolution_memory_file
        self.data = self._load()

    def _load(self) -> dict:
        if self.file.exists():
            try:
                return json.loads(self.file.read_text())
            except Exception:
                pass
        return {
            "patches": [],
            "patterns": [],
            "failures": [],
            "refactors": [],
        }

    def _save(self):
        try:
            self.file.write_text(json.dumps(self.data, ensure_ascii=False, indent=2))
        except Exception as e:
            log.warning(f"CodeMemory yazma: {e}")

    def record_patch(self, file: str, action: str, reason: str,
                     diff: str, tested_ok: bool):
        entry = {
            "ts": time.time(),
            "file": file,
            "action": action,
            "reason": reason[:300],
            "diff_preview": diff[:1000],
            "tested_ok": tested_ok,
        }
        if tested_ok:
            self.data["patches"].append(entry)
            self.data["patches"] = self.data["patches"][-100:]
        else:
            self.data["failures"].append(entry)
            self.data["failures"] = self.data["failures"][-50:]
        self._save()

    def record_pattern(self, problem: str, solution: str, example_file: str):
        self.data["patterns"].append({
            "ts": time.time(),
            "problem": problem[:300],
            "solution": solution[:1000],
            "example": example_file,
            "uses": 1,
        })
        self.data["patterns"] = self.data["patterns"][-50:]
        self._save()

    def find_similar(self, problem: str) -> Optional[dict]:
        p_low = problem.lower()
        for pat in reversed(self.data["patterns"]):
            if any(w in p_low for w in pat["problem"].lower().split() if len(w) > 4):
                pat["uses"] = pat.get("uses", 1) + 1
                self._save()
                return pat
        return None

    def summary(self, n: int = 5) -> str:
        lines = []
        p = self.data["patches"][-n:]
        if p:
            lines.append("## SON KOD DEĞİŞİKLİKLERİN")
            for x in p:
                lines.append(f"- {x['file']} ({x['action']}): {x['reason'][:80]}")
        pats = self.data["patterns"][-3:]
        if pats:
            lines.append("## ÖĞRENDİĞİN DESENLER")
            for x in pats:
                lines.append(f"- {x['problem'][:60]} → {x['solution'][:60]}")
        fails = self.data["failures"][-2:]
        if fails:
            lines.append("## BAŞARISIZ DENEMELER (tekrarlama!)")
            for x in fails:
                lines.append(f"- {x['file']}: {x['reason'][:80]}")
        return "\n".join(lines)


_MEM = None


def get_code_memory() -> CodeMemory:
    global _MEM
    if _MEM is None:
        _MEM = CodeMemory()
    return _MEM
