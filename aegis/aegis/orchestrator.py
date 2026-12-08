"""CEO çekirdeği: görev al -> kill switch -> yetki -> kapsam -> onay -> çalıştır. Hepsi audit'lenir."""
from . import policy
from .agents import registry
class Orchestrator:
    def __init__(self, db, audit, queue, approvals, kill, handlers=None):
        self.db, self.audit, self.q, self.ap, self.kill = db, audit, queue, approvals, kill
        self.audit_log = audit
        self.handlers = handlers or {}  # kind -> callable(task)->dict
    def submit(self, kind, agent_id, capability, requested_by, payload=None, **kw):
        if agent_id not in registry.AGENTS: raise policy.PolicyError(f"bilinmeyen ajan: {agent_id}")
        policy.check_capability(registry.caps(agent_id), capability)  # erken ret
        tid = self.q.enqueue(kind, capability, agent_id, requested_by, payload, **kw)
        if policy.needs_approval(capability):
            self.q.set_status(tid, "awaiting_approval"); self.ap.request(tid, capability)
        return tid
    def run_once(self):
        if self.kill.is_active(): return None
        for t in self.db.all("SELECT id FROM tasks WHERE status='awaiting_approval'"):
            if self.ap.is_approved(t["id"]): self.q.set_status(t["id"], "queued")
        t = self.q.claim()
        if not t: return None
        import json
        try:
            payload = json.loads(t["payload"])
            policy.check_capability(registry.caps(t["agent_id"]), t["capability"])
            if t["capability"].startswith("scan."):
                policy.check_target(payload.get("target", ""), [s["target"] for s in self.db.all("SELECT target FROM scopes")])
            h = self.handlers.get(t["kind"])
            if not h: raise NotImplementedError(f"işleyici yok (stub): {t['kind']}")
            res = h(t); self.q.complete(t["id"], res)
            self.audit.append(t["agent_id"], "task.done", {"id": t["id"]})
        except policy.PolicyError as e:  # politika ihlali tekrar denenmez
            self.q.db.exec("UPDATE tasks SET status='denied',error=? WHERE id=?", (str(e), t["id"]))
            self.audit.append(t["agent_id"], "task.denied", {"id": t["id"], "why": str(e)})
        except Exception as e:
            self.q.fail(t["id"], f"{type(e).__name__}: {e}")
            self.audit.append(t["agent_id"], "task.error", {"id": t["id"], "err": str(e)})
        return t["id"]
