import os

from agent import client as cl
from agent.failover import FailoverClient


def _env(monkeypatch, fallback):
    monkeypatch.setattr("shutil.which", lambda n: None)
    monkeypatch.setenv("LOS_FALLBACK_BRIDGE", "0")
    monkeypatch.setenv("LOS_OPENAI_BASE_URL", "http://p.local/v1")
    monkeypatch.setenv("LOS_OPENAI_MODEL", "main-model")
    monkeypatch.delenv("LOS_FALLBACK_BASE_URL", raising=False)
    monkeypatch.delenv("LOS_FALLBACK_MODEL", raising=False)
    if fallback:
        monkeypatch.setenv("LOS_FALLBACK_BASE_URL", "http://f.local/v1")
        monkeypatch.setenv("LOS_FALLBACK_MODEL", "fb-model")
        monkeypatch.setenv("LOS_FALLBACK_API_KEY_HEADER", "X-API-Key")


def test_no_fallback_plain_client(monkeypatch):
    _env(monkeypatch, False)
    c = cl.make_client("openai")
    assert not isinstance(c, FailoverClient) and c.model == "main-model"


def test_fallback_wraps_and_restores_env(monkeypatch):
    _env(monkeypatch, True)
    c = cl.make_client("openai")
    assert isinstance(c, FailoverClient) and c.primary.model == "main-model"
    fb = c._tiers[-1]["factory"]()
    assert fb.model == "fb-model" and fb.base_url == "http://f.local/v1"
    assert fb.auth_header == "X-API-Key"
    assert os.environ["LOS_OPENAI_MODEL"] == "main-model"
    assert "LOS_OPENAI_API_KEY_HEADER" not in os.environ or \
        os.environ["LOS_OPENAI_API_KEY_HEADER"] != "X-API-Key"


def test_chain_claude_then_evren(monkeypatch):
    _env(monkeypatch, True)
    monkeypatch.setattr("shutil.which", lambda n: "/x/claude" if n == "claude" else None)
    monkeypatch.delenv("LOS_FALLBACK_CLAUDE", raising=False)
    c = cl.make_client("openai")
    assert [t["name"] for t in c._tiers] == ["claude", "evren"]


def test_chain_claude_disabled_or_primary_claude(monkeypatch):
    _env(monkeypatch, True)
    monkeypatch.setattr("shutil.which", lambda n: "/x/claude" if n == "claude" else None)
    monkeypatch.setenv("LOS_FALLBACK_CLAUDE", "0")
    assert [t["name"] for t in cl.make_client("openai")._tiers] == ["evren"]
    monkeypatch.delenv("LOS_FALLBACK_CLAUDE")
    monkeypatch.setattr(cl, "_make_client_base", lambda p=None: object())
    assert [t["name"] for t in cl.make_client("claude")._tiers] == ["evren"]


def test_chain_only_claude_without_evren(monkeypatch):
    _env(monkeypatch, False)
    monkeypatch.setattr("shutil.which", lambda n: "/x/claude" if n == "claude" else None)
    c = cl.make_client("openai")
    assert isinstance(c, FailoverClient) and [t["name"] for t in c._tiers] == ["claude"]


def test_bridge_tier_first_by_default(monkeypatch):
    _env(monkeypatch, True)
    monkeypatch.delenv("LOS_FALLBACK_BRIDGE")
    monkeypatch.setattr("shutil.which", lambda n: "/x/claude" if n == "claude" else None)
    monkeypatch.delenv("LOS_FALLBACK_CLAUDE", raising=False)
    c = cl.make_client("openai")
    assert [t["name"] for t in c._tiers] == ["claude-kopru", "claude", "evren"]
