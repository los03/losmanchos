import os, uuid
import pytest
from aegis.memory import Memory, make_memory
from aegis.db import DB
DSN = os.environ.get("AEGIS_PG_TEST_DSN")
pytestmark = pytest.mark.skipif(not DSN, reason="AEGIS_PG_TEST_DSN yok (gerçek PostgreSQL+pgvector gerekir)")
@pytest.fixture
def pg(monkeypatch):
    psycopg = pytest.importorskip("psycopg")
    from aegis.pgmemory import PgVectorMemory
    m = PgVectorMemory(DSN)
    with psycopg.connect(DSN, autocommit=True) as c: c.execute(f"TRUNCATE {m.t}")
    return m
def test_pg_parity_with_sqlite(pg):
    s = Memory(DB())
    for m in (pg, s):
        m.add("x", "note", "nginx yapılandırma hatası düzeltildi"); m.add("x", "note", "kahve makinesi bozuldu"); m.add("x", "ioc", "6.6.6.6")
    for q in ("yapılandırması hata", "nginx", "tamamen alakasız ksjdhf"):
        assert [r["content"] for r in pg.search(q)] == [r["content"] for r in s.search(q)]
    assert pg.list_kind("ioc") == ["6.6.6.6"] and pg.search("nginx", kind="ioc") == []
def test_pg_rejects_bad_content(pg):
    with pytest.raises(ValueError): pg.add("x", "n", "")
def test_make_memory_uses_pg(monkeypatch, pg):
    monkeypatch.setenv("AEGIS_PG_DSN", DSN); assert type(make_memory(DB())).__name__ == "PgVectorMemory"
def test_pg_injection_safe(pg):
    pg.add("x", "note", "güvenli'; DROP TABLE x; --"); assert pg.search("güvenli")[0]["content"].startswith("güvenli")
