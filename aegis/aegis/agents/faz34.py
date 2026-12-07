"""Faz 3-4 ajanları: Memory, SOC (log analizi), Threat Intel (IOC), Report. Hepsi yalnız kendi yetkisiyle."""
import json, re, time
from collections import Counter
from .base import Agent
from ..memory import Memory
MAX_LINES = 10000
FAILED = re.compile(r"Failed password .* from (\d{1,3}(?:\.\d{1,3}){3})")
WEB = re.compile(r"(union\s+select|or\s+1=1|\.\./\.\./|<script)", re.I)
IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
def add_finding(db, target, severity, title, detail=None):
    db.exec("INSERT INTO findings(target,severity,title,detail,created_at) VALUES(?,?,?,?,?)", (target, severity, title, json.dumps(detail or {}), time.time()))
class MemoryAgent(Agent):
    id = "memory"
    def __init__(self, llm, audit, db): super().__init__(llm, audit); self.m = Memory(db)
    def run(self, task):
        pl = json.loads(task["payload"])
        if task["kind"] == "remember":
            self.require("memory.write"); return {"id": self.m.add(pl.get("agent_id", "system"), pl.get("kind", "note"), pl["content"])}
        self.require("memory.read"); return {"results": self.m.search(pl.get("query", ""), pl.get("kind"))}
class ThreatIntelAgent(Agent):
    id = "threat_intel"
    def __init__(self, llm, audit, db): super().__init__(llm, audit); self.db = db
    def run(self, task):
        self.require("feeds.read"); n = 0
        for ioc in json.loads(task["payload"]).get("iocs", [])[:1000]:
            if IP.fullmatch(ioc) or re.fullmatch(r"[\w.-]{3,100}", ioc): Memory(self.db).add("threat_intel", "ioc", ioc); n += 1
        return {"loaded": n}
class SOCAgent(Agent):
    id = "soc"
    def __init__(self, llm, audit, db): super().__init__(llm, audit); self.db = db
    def run(self, task):
        self.require("logs.read")
        lines = json.loads(task["payload"]).get("lines", [])[:MAX_LINES]
        found = []
        fails = Counter(m.group(1) for l in lines if (m := FAILED.search(l)))
        for ip, n in fails.items():
            if n >= 5: found.append((ip, "high", "Olası kaba kuvvet (SSH)", {"failures": n}))
        for l in lines:
            if WEB.search(l): found.append(((IP.search(l) or [None])[0] if IP.search(l) else "web", "medium", "Şüpheli web isteği", {"line": l[:200]}))
        iocs = [r["content"] for r in self.db.all("SELECT content FROM memory WHERE kind='ioc'")]
        for l in lines:
            hit = next((i for i in iocs if i in l), None)
            if hit: found.append((hit, "critical", "Bilinen IOC eşleşmesi", {"line": l[:200]}))
        for t, sev, title, d in found[:200]: add_finding(self.db, t, sev, title, d)
        if found: self.audit.append("soc", "alert", {"count": len(found)})
        return {"lines": len(lines), "findings": len(found)}
class ReportAgent(Agent):
    id = "ceo"
    def __init__(self, llm, audit, db, audit_log): super().__init__(llm, audit); self.db, self.al = db, audit_log
    def run(self, task):
        self.require("report")
        ok, bad = self.al.verify()
        if task["kind"] == "health_check":
            return {"db": bool(self.db.one("SELECT 1 x")), "audit_chain_ok": ok, "queue": self.db.one("SELECT COUNT(*) c FROM tasks WHERE status='queued'")["c"]}
        return {"tasks": {r["status"]: r["c"] for r in self.db.all("SELECT status,COUNT(*) c FROM tasks GROUP BY status")},
                "findings": {r["severity"]: r["c"] for r in self.db.all("SELECT severity,COUNT(*) c FROM findings GROUP BY severity")},
                "llm_calls": self.db.one("SELECT COUNT(*) c FROM audit_log WHERE action='llm.call'")["c"], "audit_chain_ok": ok}
