"""Hash zincirli, yalnız-ekleme denetim kaydı. Self-improvement değiştiremez (korumalı yol)."""
import hashlib, json, time
GENESIS = "0" * 64
def _h(prev, ts, actor, action, detail):
    return hashlib.sha256(f"{prev}|{ts!r}|{actor}|{action}|{detail}".encode()).hexdigest()
class AuditLog:
    def __init__(self, db): self.db = db
    def append(self, actor, action, detail=None):
        with self.db.lock:
            last = self.db.one("SELECT hash FROM audit_log ORDER BY seq DESC LIMIT 1")
            prev = last["hash"] if last else GENESIS
            ts = time.time(); d = json.dumps(detail or {}, sort_keys=True)
            self.db.exec("INSERT INTO audit_log(ts,actor,action,detail,prev_hash,hash) VALUES(?,?,?,?,?,?)",
                         (ts, actor, action, d, prev, _h(prev, ts, actor, action, d)))
    def entries(self, limit=100):
        return self.db.all("SELECT * FROM audit_log ORDER BY seq DESC LIMIT ?", (limit,))
    def verify(self):
        prev = GENESIS
        for r in self.db.all("SELECT * FROM audit_log ORDER BY seq"):
            if r["prev_hash"] != prev or r["hash"] != _h(prev, r["ts"], r["actor"], r["action"], r["detail"]):
                return False, r["seq"]
            prev = r["hash"]
        return True, None
