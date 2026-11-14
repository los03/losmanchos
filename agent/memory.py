import json
import time
import logging

from config import CONFIG

log = logging.getLogger("los.memory")


def _load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def _save(path, data):
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    except Exception as e:
        log.warning(f"Memory yazma: {e}")


class Memory:
    def __init__(self):
        self.data = _load(CONFIG.memory_file, {
            "semantic": [], "episodic": [], "procedural": [],
            "errors": [], "templates": [],
        })
        for k in ("semantic", "episodic", "procedural", "errors", "templates"):
            self.data.setdefault(k, [])

    def add_fact(self, text: str):
        if not text:
            return
        self.data["semantic"].append({"text": text, "ts": time.time()})
        self.data["semantic"] = self.data["semantic"][-100:]
        self._flush()

    def add_episode(self, task: str, result: str):
        self.data["episodic"].append({
            "task": task[:500], "result": result[:100], "ts": time.time(),
        })
        self.data["episodic"] = self.data["episodic"][-50:]
        self._flush()

    def add_procedure(self, pattern: str, solution: str):
        self.data["procedural"].append({
            "pattern": pattern, "solution": solution, "ts": time.time(),
        })
        self.data["procedural"] = self.data["procedural"][-50:]
        self._flush()

    def add_error(self, err: str, solution: str = "", command: str = ""):
        err = err.strip()
        if not err:
            return
        first_line = err.split("\n")[0][:200]
        for e in self.data["errors"]:
            if e.get("error") == first_line:
                e["occurrences"] = e.get("occurrences", 1) + 1
                if solution:
                    e["solution"] = solution
                if command:
                    e["command"] = command[:200]
                e["last_seen"] = time.time()
                self._flush()
                return
        self.data["errors"].append({
            "error": first_line,
            "solution": solution,
            "command": command[:200] if command else "",
            "occurrences": 1,
            "last_seen": time.time(),
        })
        self.data["errors"] = self.data["errors"][-50:]
        self._flush()

    def learn_error_solution(self, err: str, solution: str):
        """Hata çözüldükten sonra çağır — öğren."""
        if not err or not solution:
            return
        first_line = err.split("\n")[0][:200]
        for e in self.data["errors"]:
            if e.get("error") == first_line:
                e["solution"] = solution
                e["ts_solved"] = time.time()
                self._flush()
                # Prosedürel belleğe de ekle
                self.add_procedure(first_line, solution)
                return

    def lookup_solution(self, err: str) -> str:
        if not err:
            return ""
        err_low = err.lower()[:200]
        best = ""
        for e in self.data["errors"]:
            if e.get("solution") and e.get("error", "").lower() in err_low:
                if len(e.get("solution", "")) > len(best):
                    best = e["solution"]
        return best

    def summary(self) -> str:
        parts = []
        s = self.data["semantic"][-5:]
        if s:
            parts.append("## BİLDİKLERİN")
            for f in s:
                parts.append(f"- {f['text']}")
        p = self.data["procedural"][-5:]
        if p:
            parts.append("## ÖĞRENDİĞİN ÇÖZÜMLER")
            for f in p:
                parts.append(f"- {f['pattern'][:80]} → {f['solution'][:80]}")
        return "\n".join(parts)

    def _flush(self):
        _save(CONFIG.memory_file, self.data)
