"""Periyodik işler. Aynı türden bekleyen görev varsa yenisini eklemez (birikme/sınırsız kaynak engeli)."""
import os, time
DEFAULT_JOBS = [  # ad, aralık(sn), kind, agent, capability
    ("health", 300, "health_check", "ceo", "report"), ("daily_report", 86400, "daily_report", "ceo", "report")]
def jobs_from_env():
    j = list(DEFAULT_JOBS)
    if os.environ.get("AEGIS_NETMON") == "1": j.append(("netmon", 300, "netmon", "soc", "alert"))
    if os.environ.get("AEGIS_LOG_FILES"): j.append(("ingest", 60, "ingest_files", "soc", "logs.read"))
    if os.environ.get("AEGIS_EVE_FILES"): j.append(("ids", 60, "ingest_ids", "soc", "logs.read"))
    if os.environ.get("AEGIS_SIEM_URL"): j.append(("forward", 60, "forward_findings", "soc", "alert"))
    if os.environ.get("AEGIS_TRIAGE") == "1": j.append(("triage", 3600, "triage", "cybersecurity", "report"))
    return j
class Scheduler:
    def __init__(self, orch, jobs=None, now=time.time):
        self.orch, self.jobs, self.now, self.last = orch, jobs or jobs_from_env(), now, {}
    def tick(self):
        added = []
        for name, every, kind, agent, cap in self.jobs:
            t = self.now()
            if t - self.last.get(name, 0) < every: continue
            pend = self.orch.db.one("SELECT 1 x FROM tasks WHERE kind=? AND status IN ('queued','running','awaiting_approval')", (kind,))
            self.last[name] = t
            if not pend: added.append(self.orch.submit(kind, agent, cap, "scheduler"))
        return added
