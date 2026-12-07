import os, time
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel
from . import __version__, policy
from .db import DB
from .audit import AuditLog
from .killswitch import KillSwitch
from .approvals import Approvals
from .queue import TaskQueue
from .orchestrator import Orchestrator
from .agents import registry

def load_keys():
    """AEGIS_KEYS='anahtar:rol:kullanıcı,...' — sırlar ortam değişkeninden, repoda değil."""
    out = {}
    for item in filter(None, os.environ.get("AEGIS_KEYS", "").split(",")):
        k, role, name = item.split(":"); out[k] = (role, name)
    return out

class TaskIn(BaseModel):
    kind: str; agent_id: str; capability: str; payload: dict = {}; priority: int = 5
class ScopeIn(BaseModel): target: str
class Decision(BaseModel): approve: bool

def create_app(db_path=":memory:", keys=None):
    db = DB(db_path); audit = AuditLog(db); kill = KillSwitch(db, audit)
    ap = Approvals(db, audit); q = TaskQueue(db, audit); orch = Orchestrator(db, audit, q, ap, kill)
    keys = keys if keys is not None else load_keys()
    app = FastAPI(title="AEGIS AI", version=__version__)
    app.state.orch, app.state.db, app.state.audit = orch, db, audit

    def who(key, perm):
        u = keys.get(key or "")
        if not u: raise HTTPException(401, "geçersiz anahtar")
        if not policy.user_can(u[0], perm): raise HTTPException(403, f"yetki yok: {perm}")
        return u[1]

    @app.get("/health")
    def health(): return {"status": "ok", "version": __version__, "kill_switch": kill.is_active(), "ts": time.time()}
    @app.get("/agents")
    def agents(x_api_key: str = Header(None)): who(x_api_key, "read"); return registry.all_agents()
    @app.get("/tasks")
    def tasks(x_api_key: str = Header(None)): who(x_api_key, "read"); return q.list()
    @app.post("/tasks")
    def new_task(t: TaskIn, x_api_key: str = Header(None)):
        u = who(x_api_key, "task.create")
        try: return {"id": orch.submit(t.kind, t.agent_id, t.capability, u, t.payload, priority=t.priority)}
        except policy.PolicyError as e: raise HTTPException(403, str(e))
        except OverflowError as e: raise HTTPException(429, str(e))
    @app.get("/approvals")
    def approvals(x_api_key: str = Header(None)): who(x_api_key, "read"); return ap.pending()
    @app.post("/approvals/{aid}")
    def decide(aid: int, d: Decision, x_api_key: str = Header(None)):
        u = who(x_api_key, "approve")
        try: return {"status": ap.decide(aid, d.approve, u)}
        except ValueError as e: raise HTTPException(404, str(e))
    @app.post("/scopes")
    def add_scope(s: ScopeIn, x_api_key: str = Header(None)):
        u = who(x_api_key, "scope.manage")
        db.exec("INSERT OR IGNORE INTO scopes(target,authorized_by,created_at) VALUES(?,?,?)", (s.target.lower(), u, time.time()))
        audit.append(u, "scope.added", {"target": s.target}); return {"ok": True}
    @app.post("/killswitch/{state}")
    def ks(state: str, x_api_key: str = Header(None)):
        u = who(x_api_key, "killswitch")
        if state not in ("on", "off"): raise HTTPException(400, "on|off")
        kill.set(state == "on", u); return {"kill_switch": state == "on"}
    @app.get("/audit")
    def audit_view(x_api_key: str = Header(None)):
        who(x_api_key, "read"); ok, bad = audit.verify(); return {"chain_ok": ok, "broken_at": bad, "entries": audit.entries(50)}
    return app
