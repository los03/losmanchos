"""Periyodik işler. Aynı türden bekleyen görev varsa yenisini eklemez (birikme/sınırsız kaynak engeli)."""
import time
DEFAULT_JOBS = [  # ad, aralık(sn), kind, agent, capability
    ("health", 300, "health_check", "ceo", "report"), ("daily_report", 86400, "daily_report", "ceo", "report")]
class Scheduler:
    def __init__(self, orch, jobs=None, now=time.time):
        self.orch, self.jobs, self.now, self.last = orch, jobs or DEFAULT_JOBS, now, {}
    def tick(self):
        added = []
        for name, every, kind, agent, cap in self.jobs:
            t = self.now()
            if t - self.last.get(name, 0) < every: continue
            pend = self.orch.db.one("SELECT 1 x FROM tasks WHERE kind=? AND status IN ('queued','running','awaiting_approval')", (kind,))
            self.last[name] = t
            if not pend: added.append(self.orch.submit(kind, agent, cap, "scheduler"))
        return added
