-- PostgreSQL şeması (MVP SQLite'ta aynı mantığı kullanır)
CREATE TABLE agents (id TEXT PRIMARY KEY, role TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'stub', capabilities JSONB NOT NULL);
CREATE TABLE tasks (
  id BIGSERIAL PRIMARY KEY, kind TEXT NOT NULL, payload JSONB NOT NULL DEFAULT '{}',
  requested_by TEXT NOT NULL, agent_id TEXT REFERENCES agents(id), capability TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued', priority INT NOT NULL DEFAULT 5,
  attempts INT NOT NULL DEFAULT 0, max_attempts INT NOT NULL DEFAULT 3,
  not_before TIMESTAMPTZ NOT NULL DEFAULT now(), result JSONB, error TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE approvals (id BIGSERIAL PRIMARY KEY, task_id BIGINT REFERENCES tasks(id), action TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending', decided_by TEXT, decided_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE TABLE audit_log (seq BIGSERIAL PRIMARY KEY, ts TIMESTAMPTZ NOT NULL DEFAULT now(), actor TEXT NOT NULL,
  action TEXT NOT NULL, detail JSONB NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
-- audit_log: UPDATE/DELETE yetkisi uygulama rolünden alınmalı
CREATE TABLE scopes (id BIGSERIAL PRIMARY KEY, target TEXT UNIQUE NOT NULL, authorized_by TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE findings (id BIGSERIAL PRIMARY KEY, target TEXT NOT NULL, severity TEXT NOT NULL, title TEXT NOT NULL, detail JSONB, created_at TIMESTAMPTZ DEFAULT now());
CREATE TABLE memory (id BIGSERIAL PRIMARY KEY, agent_id TEXT, kind TEXT, content TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT now()); -- Faz 3: embedding vector
CREATE TABLE system_flags (key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TIMESTAMPTZ DEFAULT now()); -- kill_switch
-- v0.3: memory.embedding vector(512) (pgvector: CREATE EXTENSION vector; ivfflat/hnsw indeks)
