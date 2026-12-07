"""PostgreSQL + pgvector hafıza arka ucu (AEGIS_PG_DSN). Aynı arayüz: add/search/list_kind.
HNSW kosinüs indeksi; en yakın 50 aday, SQLite ile aynı kelime-bonusu puanıyla yeniden sıralanır."""
import re
from .embeddings import HashEmbedder
from .memory import combine, _tok
class PgVectorMemory:
    MIN_SCORE = 0.2
    def __init__(self, dsn, embedder=None):
        import psycopg
        self.psycopg, self.dsn, self.emb = psycopg, dsn, embedder or HashEmbedder()
        self.t = f"aegis_memory_{int(self.emb.dim)}"  # tablo adı yalnız tamsayıdan türer
        with self._c() as c:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")
            c.execute(f"CREATE TABLE IF NOT EXISTS {self.t}(id BIGSERIAL PRIMARY KEY, agent_id TEXT, kind TEXT NOT NULL, content TEXT NOT NULL, "
                      f"created_at TIMESTAMPTZ NOT NULL DEFAULT now(), embedding vector({int(self.emb.dim)}) NOT NULL)")
            c.execute(f"CREATE INDEX IF NOT EXISTS {self.t}_hnsw ON {self.t} USING hnsw (embedding vector_cosine_ops)")
            c.execute(f"CREATE INDEX IF NOT EXISTS {self.t}_kind ON {self.t}(kind)")
    def _c(self): return self.psycopg.connect(self.dsn, autocommit=True)
    @staticmethod
    def _lit(v): return "[" + ",".join(f"{x:.6f}" for x in v) + "]"
    def add(self, agent_id, kind, content):
        if not content or len(content) > 4000: raise ValueError("içerik boş veya 4000 karakterden uzun")
        with self._c() as c:
            return c.execute(f"INSERT INTO {self.t}(agent_id,kind,content,embedding) VALUES(%s,%s,%s,%s::vector) RETURNING id",
                             (agent_id, kind, content, self._lit(self.emb.embed(content)))).fetchone()[0]
    def search(self, query, kind=None, limit=5):
        qv, qt = self._lit(self.emb.embed(query)), _tok(query)
        with self._c() as c:
            rows = c.execute(f"SELECT id,agent_id,kind,content,1-(embedding <=> %s::vector) FROM {self.t} "
                             f"WHERE (%s::text IS NULL OR kind=%s) ORDER BY embedding <=> %s::vector LIMIT 50", (qv, kind, kind, qv)).fetchall()
        out = sorted(((combine(r[4], qt, r[3]), r) for r in rows), key=lambda x: (-x[0], -x[1][0]))
        return [{"id": r[0], "agent_id": r[1], "kind": r[2], "content": r[3]} for s, r in out if s >= self.MIN_SCORE][:limit]
    def list_kind(self, kind, limit=1000):
        with self._c() as c:
            return [r[0] for r in c.execute(f"SELECT content FROM {self.t} WHERE kind=%s ORDER BY id DESC LIMIT %s", (kind, limit)).fetchall()]
