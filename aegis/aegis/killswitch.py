class KillSwitch:
    def __init__(self, db, audit): self.db, self.audit = db, audit
    def is_active(self):
        r = self.db.one("SELECT value FROM flags WHERE key='kill_switch'"); return bool(r and r["value"] == "1")
    def set(self, active, actor):
        self.db.exec("INSERT INTO flags(key,value) VALUES('kill_switch',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ("1" if active else "0",))
        self.audit.append(actor, "killswitch.on" if active else "killswitch.off")
