import os, time
from pathlib import Path
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel
from . import __version__, policy
from .db import DB
from .audit import AuditLog
from .killswitch import KillSwitch
from .approvals import Approvals
from .queue import TaskQueue
from .orchestrator import Orchestrator
from .agents import registry
from .memory import make_memory
from .selfimprove import SelfImprovement
from .runtime import wire
from .llm import default_provider
from .scheduler import Scheduler
from . import worker

def load_keys():
    """AEGIS_KEYS='anahtar:rol:kullanıcı,...' — sırlar ortam değişkeninden, repoda değil."""
    out = {}
    for item in filter(None, os.environ.get("AEGIS_KEYS", "").split(",")):
        k, role, name = item.split(":"); out[k] = (role, name)
    return out

class TaskIn(BaseModel):
    kind: str; agent_id: str; capability: str; payload: dict = {}; priority: int = 5; depends_on: list[int] = []
class ScopeIn(BaseModel): target: str
class IngestIn(BaseModel): lines: list[str]
class Decision(BaseModel): approve: bool
class ImproveIn(BaseModel): title: str; changes: dict[str, str]

def create_app(db_path=None, keys=None, root=None):
    db = DB(db_path or os.environ.get("AEGIS_DB", ":memory:")); audit = AuditLog(db); kill = KillSwitch(db, audit)
    ap = Approvals(db, audit); q = TaskQueue(db, audit); orch = Orchestrator(db, audit, q, ap, kill)
    if os.environ.get("AEGIS_REDIS_URL"):
        import redis
        from .redissignal import RedisSignal
        q.signal = RedisSignal(redis.Redis.from_url(os.environ["AEGIS_REDIS_URL"]))
    wire(orch, default_provider(), audit)
    keys = keys if keys is not None else load_keys()
    app = FastAPI(title="AEGIS AI", version=__version__)
    si = SelfImprovement(db, audit, ap, root or Path(__file__).resolve().parent.parent)
    app.state.orch, app.state.db, app.state.audit, app.state.si = orch, db, audit, si

    def who(key, perm):
        key = key[7:] if key and key.startswith("Bearer ") else key  # Prometheus: Authorization: Bearer
        u = keys.get(key or "")
        if not u: raise HTTPException(401, "geçersiz anahtar")
        if not policy.user_can(u[0], perm): raise HTTPException(403, f"yetki yok: {perm}")
        return u[1]

    stop = __import__("threading").Event()
    @app.on_event("startup")
    def _start():
        if os.environ.get("AEGIS_WORKER") == "1":  # 7/24 worker (isteğe bağlı)
            __import__("threading").Thread(target=worker.run, kwargs={"orch": orch, "sched": Scheduler(orch), "stop": stop, "signal": q.signal}, daemon=True).start()
    @app.on_event("shutdown")
    def _stop(): stop.set()
    @app.get("/health")
    def health(): return {"status": "ok", "version": __version__, "kill_switch": kill.is_active(), "ts": time.time()}
    @app.get("/agents")
    def agents(x_api_key: str = Header(None)): who(x_api_key, "read"); return registry.all_agents()
    @app.get("/tasks")
    def tasks(x_api_key: str = Header(None)): who(x_api_key, "read"); return q.list()
    @app.post("/tasks")
    def new_task(t: TaskIn, x_api_key: str = Header(None)):
        u = who(x_api_key, "task.create")
        try: return {"id": orch.submit(t.kind, t.agent_id, t.capability, u, t.payload, priority=t.priority, depends_on=t.depends_on)}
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
    @app.get("/", response_class=HTMLResponse)
    @app.get("/dashboard", response_class=HTMLResponse)
    def dash(): return (Path(__file__).parent / "dashboard.html").read_text()  # veri içermez; API anahtarı ister
    @app.post("/ingest")
    def ingest(i: IngestIn, x_api_key: str = Header(None)):
        u = who(x_api_key, "task.create"); ids = []
        for k in range(0, min(len(i.lines), 50000), 10000):
            ids.append(orch.submit("analyze_logs", "soc", "logs.read", u, {"lines": [l[:2000] for l in i.lines[k:k + 10000]]}))
        return {"tasks": ids}
    @app.get("/findings")
    def findings(x_api_key: str = Header(None)): who(x_api_key, "read"); return db.all("SELECT * FROM findings ORDER BY id DESC LIMIT 200")
    @app.get("/memory")
    def mem(q: str, x_api_key: str = Header(None)): who(x_api_key, "read"); return make_memory(db).search(q)
    @app.get("/usage")
    def usage(x_api_key: str = Header(None)):
        who(x_api_key, "read")
        return {"llm_calls": db.one("SELECT COUNT(*) c FROM audit_log WHERE action='llm.call'")["c"],
                "tasks": {r["status"]: r["c"] for r in db.all("SELECT status,COUNT(*) c FROM tasks GROUP BY status")}}
    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics(x_api_key: str = Header(None), authorization: str = Header(None)):
        who(x_api_key or authorization, "read"); ok, _ = audit.verify(); out = [f"aegis_kill_switch {int(kill.is_active())}", f"aegis_audit_chain_ok {int(ok)}"]
        out += [f'aegis_tasks{{status="{r["status"]}"}} {r["c"]}' for r in db.all("SELECT status,COUNT(*) c FROM tasks GROUP BY status")]
        out += [f'aegis_findings{{severity="{r["severity"]}"}} {r["c"]}' for r in db.all("SELECT severity,COUNT(*) c FROM findings GROUP BY severity")]
        n = db.one("SELECT COUNT(*) c FROM audit_log WHERE action='llm.call'")["c"]
        out.append(f'aegis_llm_calls_total {n}'); return "\n".join(out) + "\n"
    @app.post("/improvements")
    def improve(i: ImproveIn, x_api_key: str = Header(None)):
        u = who(x_api_key, "task.create")
        try: iid = si.propose(i.title, i.changes, u); return {"id": iid, "report": si.evaluate(iid)}
        except policy.PolicyError as e: raise HTTPException(403, str(e))
    @app.post("/improvements/{iid}/apply")
    def improve_apply(iid: int, x_api_key: str = Header(None)):
        who(x_api_key, "approve")
        try: si.apply(iid); return {"status": "applied"}
        except policy.PolicyError as e: raise HTTPException(403, str(e))
    @app.post("/improvements/{iid}/rollback")
    def improve_rb(iid: int, x_api_key: str = Header(None)):
        who(x_api_key, "approve")
        try: si.rollback(iid); return {"status": "rolled_back"}
        except ValueError as e: raise HTTPException(404, str(e))
    return app
