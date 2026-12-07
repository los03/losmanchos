"""Görev kuyruğu: öncelik, üstel bekleme ile yeniden deneme, azami deneme, kuyruk sınırı."""
import json, time
MAX_QUEUE = 1000
class TaskQueue:
    def __init__(self, db, audit): self.db, self.audit = db, audit
    def enqueue(self, kind, capability, agent_id, requested_by, payload=None, priority=5, max_attempts=3):
        n = self.db.one("SELECT COUNT(*) c FROM tasks WHERE status IN ('queued','awaiting_approval')")["c"]
        if n >= MAX_QUEUE: raise OverflowError("kuyruk dolu")
        now = time.time()
        cur = self.db.exec("INSERT INTO tasks(kind,payload,requested_by,agent_id,capability,priority,max_attempts,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                           (kind, json.dumps(payload or {}), requested_by, agent_id, capability, priority, min(max_attempts, 5), now, now))
        self.audit.append(requested_by, "task.enqueued", {"id": cur.lastrowid, "kind": kind, "agent": agent_id}); return cur.lastrowid
    def claim(self):
        with self.db.lock:
            t = self.db.one("SELECT * FROM tasks WHERE status='queued' AND not_before<=? ORDER BY priority,id LIMIT 1", (time.time(),))
            if t: self.db.exec("UPDATE tasks SET status='running',attempts=attempts+1,updated_at=? WHERE id=?", (time.time(), t["id"])); t["attempts"] += 1
            return t
    def complete(self, tid, result):
        self.db.exec("UPDATE tasks SET status='done',result=?,updated_at=? WHERE id=?", (json.dumps(result), time.time(), tid))
    def fail(self, tid, err, backoff=2.0):
        t = self.db.one("SELECT attempts,max_attempts FROM tasks WHERE id=?", (tid,))
        if t["attempts"] >= t["max_attempts"]:
            self.db.exec("UPDATE tasks SET status='failed',error=?,updated_at=? WHERE id=?", (err, time.time(), tid))
        else:
            self.db.exec("UPDATE tasks SET status='queued',error=?,not_before=?,updated_at=? WHERE id=?", (err, time.time() + backoff ** t["attempts"], time.time(), tid))
    def set_status(self, tid, status):
        self.db.exec("UPDATE tasks SET status=?,updated_at=? WHERE id=?", (status, time.time(), tid))
    def list(self, limit=100): return self.db.all("SELECT * FROM tasks ORDER BY id DESC LIMIT ?", (limit,))
