"""Merkezi hafıza: gömme benzerliği + kelime örtüşmesi. Gömme modeli değişirse eski kayıtlar boyut uyuşmazlığında yok sayılır (yeniden hesaplanır)."""
import json, os, re, time
from .embeddings import HashEmbedder, cosine
_tok = lambda s: set(re.findall(r"\w{3,}", s.lower()))
def combine(cos, qt, content):
    return cos + 0.3 * (len(qt & _tok(content)) / (len(qt) or 1))
def make_memory(db, embedder=None):
    """AEGIS_PG_DSN varsa PostgreSQL+pgvector, yoksa SQLite."""
    dsn = os.environ.get("AEGIS_PG_DSN")
    if dsn:
        from .pgmemory import PgVectorMemory
        return PgVectorMemory(dsn, embedder)
    return Memory(db, embedder)
class Memory:
    MIN_SCORE = 0.2
    def __init__(self, db, embedder=None): self.db, self.emb = db, embedder or HashEmbedder()
    def add(self, agent_id, kind, content):
        if not content or len(content) > 4000: raise ValueError("içerik boş veya 4000 karakterden uzun")
        return self.db.exec("INSERT INTO memory(agent_id,kind,content,created_at,embedding) VALUES(?,?,?,?,?)",
                            (agent_id, kind, content, time.time(), json.dumps(self.emb.embed(content)))).lastrowid
    def search(self, query, kind=None, limit=5):
        qv, qt = self.emb.embed(query), _tok(query)
        rows = self.db.all("SELECT * FROM memory" + (" WHERE kind=?" if kind else "") + " ORDER BY id DESC LIMIT 2000", (kind,) if kind else ())
        out = []
        for r in rows:
            v = json.loads(r["embedding"]) if r.get("embedding") else self.emb.embed(r["content"])
            if len(v) != len(qv): v = self.emb.embed(r["content"])
            s = combine(cosine(qv, v), qt, r["content"])
            if s >= self.MIN_SCORE: out.append((s, r["id"], r))
        out.sort(key=lambda x: (-x[0], -x[1]))
        return [{k: v for k, v in r.items() if k != "embedding"} for _, _, r in out[:limit]]
    def list_kind(self, kind, limit=1000):
        return [r["content"] for r in self.db.all("SELECT content FROM memory WHERE kind=? ORDER BY id DESC LIMIT ?", (kind, limit))]
