"""Merkezi hafıza (Faz 3). Basit kelime örtüşme skoru; pgvector Faz 8+ (embedding sağlayıcı gerekir)."""
import re, time
_tok = lambda s: set(re.findall(r"\w{3,}", s.lower()))
class Memory:
    def __init__(self, db): self.db = db
    def add(self, agent_id, kind, content):
        if not content or len(content) > 4000: raise ValueError("içerik boş veya 4000 karakterden uzun")
        return self.db.exec("INSERT INTO memory(agent_id,kind,content,created_at) VALUES(?,?,?,?)", (agent_id, kind, content, time.time())).lastrowid
    def search(self, query, kind=None, limit=5):
        q = _tok(query); rows = self.db.all("SELECT * FROM memory" + (" WHERE kind=?" if kind else "") + " ORDER BY id DESC LIMIT 2000", (kind,) if kind else ())
        scored = sorted(((len(q & _tok(r["content"])), r["id"], r) for r in rows), key=lambda x: (-x[0], -x[1]))
        return [r for s, _, r in scored if s > 0][:limit]
