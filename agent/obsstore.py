# -*- coding: utf-8 -*-
"""Aranabilir gözlem deposu (claude-mem/PaiCLI esinli): SQLite + FTS5.

JSON belleğin (200 not, düz liste) ölçeklenemeyen yerine aranabilir, kademeli
bir katman. KADEMELİ ERİŞİM (token-dostu):
  - record(...)  : bir gözlem kaydet (bulgu, karar, hata...).
  - search(q, k) : sadece id + kısa özet döndür (düşük token) — index gibi.
  - get(ids)     : seçilen id'lerin TAM detayını döndür (talep üzerine).
FTS5 yoksa (bazı derlemeler) otomatik LIKE aramasına düşer. Sadece stdlib (sqlite3).
state/observations.db — cihaza özel, git'e girmez.
"""
import logging
import sqlite3
import time

from config import CONFIG

log = logging.getLogger("los.obsstore")


def _db_path():
    CONFIG.state_dir.mkdir(parents=True, exist_ok=True)
    return str(CONFIG.state_dir / "observations.db")


def _has_fts5(con) -> bool:
    try:
        con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS _fts_probe USING fts5(x)")
        con.execute("DROP TABLE IF EXISTS _fts_probe")
        return True
    except Exception:
        return False


class ObsStore:
    def __init__(self, path=None):
        self.path = path or _db_path()
        self.con = sqlite3.connect(self.path)
        self.fts = _has_fts5(self.con)
        self._init()

    def _init(self):
        self.con.execute(
            "CREATE TABLE IF NOT EXISTS obs("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, session TEXT, "
            "kind TEXT, target TEXT, summary TEXT, detail TEXT)")
        if self.fts:
            self.con.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS obs_fts USING "
                "fts5(summary, detail, target, content='obs', content_rowid='id')")
        self.con.commit()

    def record(self, kind: str, summary: str, detail: str = "",
               target: str = "", session: str = "") -> int:
        summary = (summary or "").strip()
        if not summary:
            return 0
        cur = self.con.execute(
            "INSERT INTO obs(ts, session, kind, target, summary, detail) VALUES(?,?,?,?,?,?)",
            (time.time(), session, kind, target, summary[:500], (detail or "")[:4000]))
        rid = cur.lastrowid
        if self.fts:
            self.con.execute(
                "INSERT INTO obs_fts(rowid, summary, detail, target) VALUES(?,?,?,?)",
                (rid, summary[:500], (detail or "")[:4000], target))
        self.con.commit()
        return rid

    def search(self, query: str, k: int = 8) -> list:
        """İlgili gözlemlerin id + kısa özetini döndür (düşük token)."""
        query = (query or "").strip()
        if not query:
            return []
        rows = []
        if self.fts:
            try:
                # FTS5 MATCH; özel karakterleri temizle
                import re
                q = " OR ".join(re.findall(r"\w{3,}", query.lower())[:8]) or query
                rows = self.con.execute(
                    "SELECT o.id, o.kind, o.target, o.summary FROM obs_fts f "
                    "JOIN obs o ON o.id = f.rowid WHERE obs_fts MATCH ? "
                    "ORDER BY rank LIMIT ?", (q, k)).fetchall()
            except Exception:
                rows = []
        if not rows:   # FTS yok/boş -> LIKE
            like = f"%{query[:50]}%"
            rows = self.con.execute(
                "SELECT id, kind, target, summary FROM obs "
                "WHERE summary LIKE ? OR detail LIKE ? OR target LIKE ? "
                "ORDER BY ts DESC LIMIT ?", (like, like, like, k)).fetchall()
        return [{"id": r[0], "kind": r[1], "target": r[2], "summary": r[3]} for r in rows]

    def get(self, ids: list) -> list:
        """Seçilen id'lerin TAM detayını döndür (talep üzerine)."""
        if not ids:
            return []
        ids = [int(i) for i in ids if str(i).strip().lstrip("-").isdigit()][:20]
        if not ids:
            return []
        q = ",".join("?" * len(ids))
        rows = self.con.execute(
            f"SELECT id, ts, kind, target, summary, detail FROM obs WHERE id IN ({q})",
            ids).fetchall()
        return [{"id": r[0], "ts": r[1], "kind": r[2], "target": r[3],
                 "summary": r[4], "detail": r[5]} for r in rows]

    def count(self) -> int:
        return self.con.execute("SELECT COUNT(*) FROM obs").fetchone()[0]

    def close(self):
        try:
            self.con.close()
        except Exception:
            pass


_STORE = None


def get_store() -> ObsStore:
    global _STORE
    if _STORE is None:
        _STORE = ObsStore()
    return _STORE
