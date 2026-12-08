import time
class Approvals:
    def __init__(self, db, audit): self.db, self.audit = db, audit
    def request(self, task_id, action):
        cur = self.db.exec("INSERT INTO approvals(task_id,action,created_at) VALUES(?,?,?)", (task_id, action, time.time()))
        self.audit.append("system", "approval.requested", {"id": cur.lastrowid, "task": task_id, "action": action}); return cur.lastrowid
    def decide(self, aid, approve, by):
        a = self.db.one("SELECT * FROM approvals WHERE id=?", (aid,))
        if not a or a["status"] != "pending": raise ValueError("onay bulunamadı veya karara bağlanmış")
        st = "approved" if approve else "rejected"
        self.db.exec("UPDATE approvals SET status=?,decided_by=?,decided_at=? WHERE id=?", (st, by, time.time(), aid))
        self.audit.append(by, f"approval.{st}", {"id": aid}); return st
    def is_approved(self, task_id):
        return bool(self.db.one("SELECT 1 FROM approvals WHERE task_id=? AND status='approved'", (task_id,)))
    def pending(self): return self.db.all("SELECT * FROM approvals WHERE status='pending'")
